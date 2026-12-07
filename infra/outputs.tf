output "mcp_endpoint" {
  description = "Point your DNS record at the ALB, then use this URL in Claude Desktop."
  value       = "https://<your-hostname>/mcp"
}

output "alb_dns_name" {
  description = "Create a CNAME (or Route 53 alias) for your hostname pointing here."
  value       = aws_lb.main.dns_name
}

output "vault_bucket" {
  description = "Push your markdown vault here."
  value       = aws_s3_bucket.vault.id
}

output "token_secret_name" {
  description = "Read the bearer token with: aws secretsmanager get-secret-value --secret-id <this> --query SecretString --output text"
  value       = aws_secretsmanager_secret.mcp_token.name
}

output "ecr_mcp_repository" {
  value = aws_ecr_repository.mcp.repository_url
}

output "ecr_ollama_repository" {
  value = aws_ecr_repository.ollama.repository_url
}

output "deploy_role_arn" {
  description = "Set as the AWS_DEPLOY_ROLE_ARN secret in GitHub Actions."
  value       = var.github_repository == "" ? "" : aws_iam_role.deploy[0].arn
}

output "ecs_cluster" {
  value = aws_ecs_cluster.main.name
}

output "ecs_service" {
  value = aws_ecs_service.main.name
}
