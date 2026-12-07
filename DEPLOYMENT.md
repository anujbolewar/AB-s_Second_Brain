# Deploying the Second Brain to AWS

This deploys the retrieval system as a private remote MCP server so you can
query your vault from any machine, not just the laptop holding the index.

## Read this first

The original design is local-first on purpose: notes are embedded by a local
Ollama and stored in a local ChromaDB, and nothing leaves the machine.

**This deployment changes that.** Your markdown is uploaded to an S3 bucket in
your account, embedded on a Fargate task in your account, and the resulting
vectors are stored on an EFS volume in your account. Everything stays inside
infrastructure you own and control — no third-party vector database, no
embeddings sent to a model provider — but your notes are no longer confined to
your own hardware.

If that trade is not one you want, the local setup in `scripts/setup.sh`
remains fully supported and is unchanged.

## Architecture

```
  your laptop                     AWS account
  ───────────                     ───────────
  Obsidian vault                  S3 (private, versioned)
       │                               │
       │ scripts/push_vault.sh         │ pull every 15 min
       └──────────────────────────────▶│
                                       ▼
                            ┌──────────────────────┐
                            │  Fargate task        │
                            │  ┌────────────────┐  │
                            │  │ ollama         │  │  mxbai-embed-large,
                            │  │ :11434         │  │  baked into the image
                            │  └────────┬───────┘  │
                            │           │localhost │
                            │  ┌────────▼───────┐  │
                            │  │ mcp server     │  │  Streamable HTTP
                            │  │ :8080          │  │  + bearer token
                            │  └────────┬───────┘  │
                            └───────────┼──────────┘
                                        │
                                   EFS (Chroma index)
                                        
  Claude Desktop ──── HTTPS ───▶ ALB ──▶ task
```

Two containers share one task's network namespace, so the MCP server reaches
Ollama on `127.0.0.1`. The index lives on EFS so that replacing the task does
not mean re-embedding the whole vault.

## Prerequisites

- An AWS account and `aws` CLI configured.
- Terraform >= 1.6.
- A domain you control, plus an **ACM certificate in the same region** as the
  deployment. The server is HTTPS-only.
- Docker, to build the images.

## Deploy

**1. Configure.**

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`: set `acm_certificate_arn`, a globally unique
`vault_bucket_name`, and your `aws_region`. Narrow `allowed_cidrs` to the
networks you actually use if you can — the bearer token is the real control,
but there is no reason to leave the endpoint reachable from everywhere.

**2. Create the infrastructure.**

```bash
terraform init && terraform apply
```

**3. Point DNS at the load balancer.**

Create a CNAME for your hostname pointing at the `alb_dns_name` output. The
hostname must match the ACM certificate.

**4. Build and push the images.**

The GitHub Actions workflow does this on every push to `main`, but the first
build has to happen before the service can start. Either run the workflow
manually from the Actions tab, or build locally:

```bash
AWS_REGION=$(terraform -chdir=infra output -raw -json 2>/dev/null >/dev/null; echo ap-south-1)
REGISTRY=$(terraform -chdir=infra output -raw ecr_mcp_repository | cut -d/ -f1)
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$REGISTRY"
```

```bash
docker build -f docker/Dockerfile.ollama -t "$(terraform -chdir=infra output -raw ecr_ollama_repository):latest" .
docker push "$(terraform -chdir=infra output -raw ecr_ollama_repository):latest"
```

```bash
docker build -f docker/Dockerfile.mcp -t "$(terraform -chdir=infra output -raw ecr_mcp_repository):latest" .
docker push "$(terraform -chdir=infra output -raw ecr_mcp_repository):latest"
```

**5. Upload your vault.**

```bash
SECOND_BRAIN_S3_BUCKET=$(terraform -chdir=infra output -raw vault_bucket) \
  bash scripts/push_vault.sh --dry-run
```

Check what it lists, then run it again without `--dry-run`. Only `.md` files
are uploaded.

**6. Wire up GitHub Actions** (optional but recommended).

Set repository secret `AWS_DEPLOY_ROLE_ARN` to the `deploy_role_arn` output,
and repository variable `AWS_REGION` to your region. This requires the GitHub
OIDC provider to already exist in the account; if it does not:

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

## Connect Claude Desktop

Get the bearer token:

```bash
aws secretsmanager get-secret-value \
  --secret-id "$(terraform -chdir=infra output -raw token_secret_name)" \
  --query SecretString --output text
```

Add this to `claude_desktop_config.json`, replacing the hostname and token:

```json
{
  "mcpServers": {
    "second-brain-remote": {
      "command": "npx",
      "args": [
        "-y", "mcp-remote",
        "https://brain.example.com/mcp",
        "--header", "Authorization: Bearer YOUR_TOKEN_HERE"
      ]
    }
  }
}
```

Then restart Claude Desktop fully — quit it, don't just close the window.

You can keep the local `second-brain-chroma` entry alongside this one; they
are independent. Running both means Claude sees two sets of search tools, so
remove whichever you are not using to avoid ambiguity.

## Tools exposed

| Tool | What it does |
|---|---|
| `search_notes` | Semantic search; returns chunks with source path and similarity |
| `list_sources` | Every indexed note and its chunk count |
| `index_stats` | Index size, embedding model, configured paths |
| `reindex` | Pull from S3 and reindex immediately, without waiting for the schedule |

## Operating it

**Pushing new notes.** Run `scripts/push_vault.sh`. The server picks changes
up within `sync_interval_seconds` (default 900). To make a note searchable
immediately, ask Claude to run the `reindex` tool.

**Deletes.** `push_vault.sh` syncs with `--delete`, and the indexer garbage
collects chunks whose source file is gone, so deleting a note locally removes
it from the index on the next pass. Bucket versioning keeps a 90-day safety
net against a bad sync.

**Logs.** CloudWatch, log group `/ecs/second-brain`, streams prefixed `mcp`
and `ollama`.

**Health.** `GET /healthz` is unauthenticated and returns `{"status":"ok"}`.
Everything else requires the bearer token.

## Cost

Rough monthly estimate for an always-on single task:

| Item | Approx. |
|---|---|
| Fargate, 1 vCPU / 4 GB, always on | $40–45 |
| Application Load Balancer | $17+ |
| EFS, S3, ECR, Secrets Manager, logs | $2–4 |
| **Total** | **~$60–65/month** |

This is higher than a naive estimate suggests, and the ALB is a large fixed
share of it. The biggest levers:

- **Scale to zero when asleep.** Set `desired_count` to 0 overnight on a
  schedule. Cold start is roughly a minute.
- **Drop to a smaller task.** `task_cpu = 512` works for a small vault but
  makes a full reindex noticeably slower.
- **Replace the ALB.** A single task with a static public IP and a lightweight
  TLS proxy removes the $17, at the cost of doing TLS yourself.

There is no NAT gateway in this design, deliberately — that alone would have
added about $32/month.

## Security notes

- The endpoint is HTTPS-only, TLS 1.2+, and fails closed: if the bearer token
  environment variable is unset the server refuses to start rather than
  serving your vault unauthenticated.
- The token is generated by Terraform and injected by ECS from Secrets
  Manager. It is never written to the repository.
- The task role has read-only access to the vault bucket. The server cannot
  modify your notes.
- The task's security group accepts traffic only from the load balancer.
- Rotate the token by updating the secret and forcing a new deployment:

```bash
aws secretsmanager put-secret-value --secret-id second-brain/mcp-token --secret-string "$(openssl rand -hex 24)"
```

```bash
aws ecs update-service --cluster second-brain --service second-brain --force-new-deployment
```

## Teardown

```bash
cd infra && terraform destroy
```

The vault bucket is versioned, so empty it first if Terraform refuses to
delete it. The secret is retained for 7 days before permanent deletion.
