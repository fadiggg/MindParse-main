# Branch Protection Setup (main)

Configure these rules in GitHub Settings -> Branches -> Add branch protection rule.

## Rule target
- Branch name pattern: `main`

## Recommended options
- [x] Require a pull request before merging
- [x] Require approvals: `1`
- [x] Dismiss stale pull request approvals when new commits are pushed
- [x] Require review from Code Owners
- [x] Require status checks to pass before merging
- [x] Require branches to be up to date before merging
- [x] Require conversation resolution before merging
- [x] Include administrators
- [x] Restrict who can push to matching branches (optional for stricter control)

## Required status checks
After the first CI run, select the check below as required:
- `Lint & Test`

## Optional: Rulesets (recommended)
Use Repository Settings -> Rules -> Rulesets for organization-wide consistency.
