# Troubleshooting

## Invalid GitHub token
- **Symptom**: 401 Unauthorized from GitHub API.
- **Fix**: Ensure `GITHUB_TOKEN` is exported and has sufficient scopes (e.g., `repo` for private repos). Verify by calling `curl -H "Authorization: Bearer $GITHUB_TOKEN" https://api.github.com/user`.

## Rate limit exceeded
- **Symptom**: 403 with `X-RateLimit-Remaining: 0` or 429 Too Many Requests.
- **Fix**: The client backs off automatically. For faster recovery, increase token privileges or reduce concurrency. Consider GitHub App tokens for higher limits.

## Webhook not firing
- **Symptom**: No events received; GitHub delivery shows failures.
- **Fix**: Verify webhook URL and that server is reachable. Ensure `X-Hub-Signature-256` header is forwarded. Match `GITHUB_WEBHOOK_SECRET` between GitHub and server. Check server logs.

## Port ingestion failure
- **Symptom**: Entities not appearing in Port.
- **Fix**: Validate payload structure matches `.port/spec.yaml`. Ensure identifiers are unique and relations reference existing identifiers. Check logs for mapping errors.
