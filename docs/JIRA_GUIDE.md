# Jira & GitHub Integration Guide (Checklist compliance)

## Prerequisites
- Jira account with project template: Software development → Scrum → Company-managed
- Kubernetes cluster (minikube/k3s) for Ocean Jira integration (self-hosted)
- Port account and API token

## Deploy Ocean Jira Integration (self-hosted)
1. Create secrets for Jira credentials and Port token.
2. Deploy Ocean Jira integration Helm chart (see Ocean docs). Ensure NOT "Hosted by Port".
3. Configure ingestion to create `Issue` entities in Port.

## Map Jira Issue → GitHub Repository
Option A: By component name matching repository names
- In Jira, create components named exactly like your GitHub repo names (e.g., `service-api`, `web-frontend`).
- In Port, define relation resolver mapping `Issue.components[].name` to `Repository.properties.name`.

Option B: By label convention
- Use a label like `repo:service-api` on Jira issues and map to repository name by stripping `repo:`.

## Verify (evidence)
- Ingest GitHub (this repo) and Jira (Ocean Jira integration) data.
- Open Port catalog and confirm that Jira Issues link to at least two different Repositories.
- Capture screenshots for submission.
