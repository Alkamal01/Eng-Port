# Port Ocean GitHub Integration

Async GitHub integration for Port Ocean: ingests repositories, pull requests, issues, and selected files; supports webhooks for PR and Issue events; maps data into Port entities as defined in `.port/spec.yaml`.

## Features
- Async `aiohttp` GitHub client with retries, backoff, and rate-limit handling
- Ingestion of Repositories, PRs, Issues, and files (.yaml/.yml/.json/.md/.py)
- Webhook handling with signature verification
- Mappers to Port entities
- Tests with `pytest` and `pytest-asyncio`

## Setup
Export required environment variables:

```bash
export GITHUB_TOKEN=ghp_xxx            # Personal Access Token (repo scope if private repos)
export GITHUB_WEBHOOK_SECRET=secret    # For webhook signature verification
```

## Usage
Entrypoint example is in `src/main.py` (to be extended per deployment). Typical ingestion flow:

```python
import asyncio
from src.client import GitHubClient
from src.ingestor import Ingestor, IngestionFilters

async def run():
    async with GitHubClient() as client:
        ingestor = Ingestor(client)
        data = await ingestor.ingest_all(user_or_org="your-org")
        print(data)

asyncio.run(run())
```

### Config-driven filters
Environment variables to customize ingestion:
- `PR_STATE` (open|closed|merged)
- `PR_SINCE_DAYS` (e.g., 30|60|90)
- `ISSUE_STATE` (open|closed)
- `ISSUE_SINCE_DAYS` (e.g., 30|60|90)
- `FILE_EXTENSIONS` (comma-separated, e.g., `.yaml,.yml,.json,.md,.py`)

## Testing

```bash
pip install -r requirements.txt  # if you add one
pip install pytest pytest-asyncio aresponses
pytest -q
```

## Environment variables (summary)
- Required:
  - `GITHUB_TOKEN` (PAT; include `repo` scope for private)
  - `GITHUB_ORG` (org or username)
  - `PORT_API_TOKEN` (Port JWT; can be prefixed with `Bearer `)
  - `PORT_ORG_ID` (your Port organization ID)
- Optional:
  - `PORT_API_URL` (default: `https://api.getport.io`)
  - `GITHUB_WEBHOOK_SECRET` (for webhook validation)
  - `LOG_LEVEL` (`INFO`/`DEBUG`)
  - Filters: `PR_STATE`, `PR_SINCE_DAYS`, `ISSUE_STATE`, `ISSUE_SINCE_DAYS`, `FILE_EXTENSIONS`
  - Blueprint overrides (to match existing Port blueprints):
    - `PORT_BP_REPOSITORY` (e.g., `githubRepository`)
    - `PORT_BP_PULLREQUEST` (e.g., `githubPullRequest`)
    - `PORT_BP_ISSUE` (e.g., `githubIssue`)
    - `PORT_BP_FILE` (e.g., `githubFile`)

## Deployment
Configure within Port Ocean. Helm or container deployment should inject env vars shown above. Ensure webhook endpoint exposes `X-Hub-Signature-256` verification.

### Helm values (example)
```yaml
image:
  repository: yourrepo/port-github-integration
  tag: latest

env:
  - name: GITHUB_TOKEN
    valueFrom:
      secretKeyRef:
        name: github-creds
        key: token
  - name: GITHUB_ORG
    value: your-org
  - name: GITHUB_WEBHOOK_SECRET
    valueFrom:
      secretKeyRef:
        name: github-creds
        key: webhook_secret
  - name: PORT_API_URL
    value: https://api.getport.io
  - name: PORT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: port-creds
        key: token

service:
  type: ClusterIP
  port: 8000

ingress:
  enabled: true
  className: nginx
  hosts:
    - host: your-webhook.example.com
      paths:
        - path: /
          pathType: Prefix
```

Start webhook server:
```bash
uvicorn src.webhook_server:app --host 0.0.0.0 --port 8000
```

Create GitHub webhook pointing to `https://your-webhook.example.com/webhook` with content type `application/json` and the same secret as `GITHUB_WEBHOOK_SECRET`.

## Webhook setup (GitHub)
- URL: `https://<your-host>/webhook`
- Content type: `application/json`
- Secret: value of `GITHUB_WEBHOOK_SECRET`
- Events: Pull requests, Issues (start with these)

## Scorecard (Port)
- Create calculated property on `Repository` to count open PRs:
  - Source: `PullRequest` where relation `repository` points to the repo and `status == "open"`.
- Create scorecard thresholds:
  - Gold: open PRs <= 2
  - Silver: open PRs <= 5
  - Bronze: otherwise

## Jira relation (high-level)
- Create Jira software project (scrum, company-managed).
- Deploy Ocean Jira integration (self-hosted, not Hosted by Port).
- Map Jira Issue → Repository by component name matching repo names, or use a custom relation via labels.
- Verify in Port catalog that issues link to at least two repositories.

## Screenshots / Evidence (for submission)
- Catalog: repositories list, a repository details page
- PRs/Issues (if present): list and details page
- Webhook deliveries (optional): show a recent delivery
- Scorecard: property and scorecard result view
- Jira relation: Issue details showing linked GitHub repository

## Security note
- Do not commit secrets or `.env` files. Add `.env` to `.gitignore`.
- Verify tokens are set only in your runtime environment.

## Troubleshooting
See `docs/TROUBLESHOOTING.md` for common issues (auth, rate limits, webhooks, Port errors).


