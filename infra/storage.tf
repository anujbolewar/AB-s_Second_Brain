# ── Vault bucket ────────────────────────────────────────────────────────────
# Your notes in transit to the server. Private, versioned and encrypted:
# this is the copy that leaves your laptop, so it gets the strictest settings
# in the stack.

resource "aws_s3_bucket" "vault" {
  bucket = var.vault_bucket_name
}

resource "aws_s3_bucket_public_access_block" "vault" {
  bucket = aws_s3_bucket.vault.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "vault" {
  bucket = aws_s3_bucket.vault.id

  versioning_configuration {
    # A bad sync should not be able to destroy notes.
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "vault" {
  bucket = aws_s3_bucket.vault.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "vault" {
  bucket = aws_s3_bucket.vault.id

  rule {
    id     = "expire-old-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

# ── Index storage ───────────────────────────────────────────────────────────
# EFS rather than a container volume so the Chroma index survives task
# replacement. Rebuilding it from scratch means re-embedding every chunk.

resource "aws_efs_file_system" "index" {
  creation_token = "${local.name}-index"
  encrypted      = true

  lifecycle_policy {
    transition_to_ia = "AFTER_30_DAYS"
  }

  tags = { Name = "${local.name}-index" }
}

resource "aws_efs_mount_target" "index" {
  count = length(aws_subnet.public)

  file_system_id  = aws_efs_file_system.index.id
  subnet_id       = aws_subnet.public[count.index].id
  security_groups = [aws_security_group.efs.id]
}

resource "aws_efs_access_point" "index" {
  file_system_id = aws_efs_file_system.index.id

  posix_user {
    uid = 1000
    gid = 1000
  }

  root_directory {
    path = "/second-brain"

    creation_info {
      owner_uid   = 1000
      owner_gid   = 1000
      permissions = "0755"
    }
  }

  tags = { Name = "${local.name}-index" }
}

# ── Bearer token ────────────────────────────────────────────────────────────
# Generated here and injected into the container by ECS, so it never has to
# be pasted into a chat, a shell history or the repo.

resource "random_password" "mcp_token" {
  length  = 48
  special = false
}

resource "aws_secretsmanager_secret" "mcp_token" {
  name                    = "${local.name}/mcp-token"
  description             = "Bearer token for the Second Brain MCP endpoint"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "mcp_token" {
  secret_id     = aws_secretsmanager_secret.mcp_token.id
  secret_string = random_password.mcp_token.result
}

# ── Container registries ────────────────────────────────────────────────────

resource "aws_ecr_repository" "mcp" {
  name                 = "${local.name}/mcp"
  image_tag_mutability = "MUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_repository" "ollama" {
  name                 = "${local.name}/ollama"
  image_tag_mutability = "MUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "mcp" {
  repository = aws_ecr_repository.mcp.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the 10 most recent images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_ecr_lifecycle_policy" "ollama" {
  repository = aws_ecr_repository.ollama.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the 3 most recent images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 3 }
      action       = { type = "expire" }
    }]
  })
}
