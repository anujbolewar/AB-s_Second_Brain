resource "aws_cloudwatch_log_group" "main" {
  name              = "/ecs/${local.name}"
  retention_in_days = var.log_retention_days
}

resource "aws_ecs_cluster" "main" {
  name = local.name

  setting {
    name  = "containerInsights"
    value = "disabled"
  }
}

locals {
  # Both containers share the task's network namespace under awsvpc, so the
  # MCP server reaches Ollama on localhost.
  ollama_endpoint = "http://127.0.0.1:11434"
}

resource "aws_ecs_task_definition" "main" {
  family                   = local.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.task_cpu
  memory                   = var.task_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  volume {
    name = "index"

    efs_volume_configuration {
      file_system_id     = aws_efs_file_system.index.id
      transit_encryption = "ENABLED"

      authorization_config {
        access_point_id = aws_efs_access_point.index.id
        iam             = "DISABLED"
      }
    }
  }

  container_definitions = jsonencode([
    {
      name      = "ollama"
      image     = "${aws_ecr_repository.ollama.repository_url}:latest"
      essential = true

      portMappings = [{ containerPort = 11434, protocol = "tcp" }]

      environment = [
        { name = "OLLAMA_HOST", value = "0.0.0.0:11434" },
        # Embedding only: no need to hold a generation model resident.
        { name = "OLLAMA_KEEP_ALIVE", value = "24h" },
      ]

      healthCheck = {
        command     = ["CMD-SHELL", "ollama list >/dev/null 2>&1 || exit 1"]
        interval    = 30
        timeout     = 5
        retries     = 3
        startPeriod = 60
      }

      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.main.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "ollama"
        }
      }
    },
    {
      name      = "mcp"
      image     = "${aws_ecr_repository.mcp.repository_url}:latest"
      essential = true

      portMappings = [{ containerPort = 8080, protocol = "tcp" }]

      dependsOn = [{ containerName = "ollama", condition = "HEALTHY" }]

      environment = [
        { name = "OLLAMA_HOST", value = local.ollama_endpoint },
        { name = "SECOND_BRAIN_DIR", value = "/data/vault" },
        { name = "SECOND_BRAIN_CHROMA_DIR", value = "/data/chroma" },
        { name = "SECOND_BRAIN_S3_BUCKET", value = aws_s3_bucket.vault.id },
        { name = "SECOND_BRAIN_S3_PREFIX", value = "vault/" },
        { name = "SECOND_BRAIN_SYNC_INTERVAL", value = tostring(var.sync_interval_seconds) },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "PORT", value = "8080" },
      ]

      secrets = [
        { name = "SECOND_BRAIN_TOKEN", valueFrom = aws_secretsmanager_secret.mcp_token.arn },
      ]

      mountPoints = [{ sourceVolume = "index", containerPath = "/data", readOnly = false }]

      healthCheck = {
        command     = ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/healthz || exit 1"]
        interval    = 30
        timeout     = 5
        retries     = 3
        startPeriod = 30
      }

      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.main.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "mcp"
        }
      }
    },
  ])
}

resource "aws_ecs_service" "main" {
  name            = local.name
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.main.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  # A single task owns the EFS index. Rolling two tasks over the same Chroma
  # directory would risk concurrent writes, so replace rather than overlap.
  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.task.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.mcp.arn
    container_name   = "mcp"
    container_port   = 8080
  }

  health_check_grace_period_seconds = 180

  depends_on = [aws_lb_listener.https]

  lifecycle {
    # The deploy workflow updates the image tag; don't fight it.
    ignore_changes = [task_definition]
  }
}
