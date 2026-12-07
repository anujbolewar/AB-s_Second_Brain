variable "aws_region" {
  description = "Region to deploy into."
  type        = string
  default     = "ap-south-1"
}

variable "project" {
  description = "Name prefix for all resources."
  type        = string
  default     = "second-brain"
}

variable "acm_certificate_arn" {
  description = <<-DESC
    ARN of an ACM certificate in aws_region for the hostname you will point
    at the load balancer. Required: the vault is not served over plain HTTP.
  DESC
  type        = string
}

variable "allowed_cidrs" {
  description = <<-DESC
    CIDR blocks allowed to reach the load balancer. The bearer token is the
    real control, but narrowing this to your home and office ranges removes
    the server from the open internet entirely. Leave as 0.0.0.0/0 only if
    you need access from arbitrary networks (e.g. mobile data).
  DESC
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "vault_bucket_name" {
  description = "Globally unique S3 bucket name for the markdown vault."
  type        = string
}

variable "task_cpu" {
  description = <<-DESC
    Fargate CPU units (1024 = 1 vCPU). 1024 is enough to embed a personal
    vault; 2048 roughly halves reindex time for about $30/month more.
  DESC
  type        = number
  default     = 1024
}

variable "task_memory" {
  description = "Fargate memory (MiB). Ollama needs headroom for the model."
  type        = number
  default     = 4096
}

variable "sync_interval_seconds" {
  description = "How often the server pulls the vault from S3 and reindexes."
  type        = number
  default     = 900
}

variable "log_retention_days" {
  description = "CloudWatch log retention."
  type        = number
  default     = 30
}

variable "github_repository" {
  description = "owner/repo allowed to deploy via GitHub OIDC. Empty disables the deploy role."
  type        = string
  default     = ""
}

variable "tags" {
  description = "Tags applied to every resource."
  type        = map(string)
  default     = {}
}
