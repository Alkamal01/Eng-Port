# JQ Patterns

Input examples assume a JSON object keyed by entity type, e.g. `{ "Repository": [...], "PullRequest": [...] }`.

## Extract repository names
```jq
.Repository[] | .properties.name
```

Explanation: Iterate repositories and select the `properties.name` field.
Try it: https://jqplay.org (paste the input below and the expression above).
Share link (paste after you click Share in jqplay): <https://play.jqlang.org/s/vA1lMtm3ysnGPTY>

Example input:
```json
{ "Repository": [ { "properties": { "name": "repo-a" } }, { "properties": { "name": "repo-b" } } ] }
```
Output:
"repo-a"
"repo-b"

## Count open PRs
```jq
.PullRequest | map(select(.properties.status == "open")) | length
```

Explanation: Filter PRs where `status` is `open`, then count.
Try it: https://jqplay.org
Share link (paste after you click Share in jqplay): <https://play.jqlang.org/s/_W-EVWGyJAjom9F>

Example input:
```json
{ "PullRequest": [ { "properties": { "status": "open" } }, { "properties": { "status": "closed" } } ] }
```
Output:
1

## Filter issues by label
```jq
.Issue | map(select(any(.labels[]?; .name == "bug")))
```

Explanation: For each issue, check if any label has name `bug`, keep matching issues.
Try it: https://jqplay.org
Share link (paste after you click Share in jqplay): <https://play.jqlang.org/s/ihoUYggnZdTRjTr>

Example input:
```json
{ "Issue": [ { "labels": [ { "name": "bug" } ] }, { "labels": [ { "name": "enhancement" } ] } ] }
```
Output:
[ { "labels": [ { "name": "bug" } ] } ]
