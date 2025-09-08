# Scorecard Setup Guide

## Open PRs property (Repository)
- Create a calculated property on `Repository`:
  - Source blueprint: `PullRequest`
  - Relation: `repository` → this repository
  - Filter: `.properties.status == "open"`
  - Aggregation: `count`

## Scorecard thresholds
- Gold: open PRs <= 2
- Silver: open PRs <= 5
- Bronze: otherwise

## Verification
- Ensure your org has repositories with a mix of open/closed PRs.
- Recalculate and capture a screenshot showing score distribution.
