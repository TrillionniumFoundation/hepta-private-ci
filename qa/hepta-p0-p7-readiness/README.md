# P0–P7 CI observation

This read-only utility checks the PR, commit, workflow file, and job requirements
in an explicitly reviewed plan. Its report covers those declared requirements.
It does not derive the repository's complete current required-check policy, and
it does not authorize a merge, model promotion, product activation, or release.

## Current entry points

Blocking CI runs only the offline mechanism tests:

```sh
python3 -m unittest discover -s qa/hepta-p0-p7-readiness -p 'test_*.py' -v
```

These tests use synthetic GitHub records. They make no GitHub requests and do not
run scientific workloads. Their success is evidence about the observer's status
logic, not evidence that the historical source plans passed CI.

A deliberate live observation requires a newly reviewed plan and explicit output:

```sh
python3 qa/hepta-p0-p7-readiness/audit.py \
  --plan /path/to/reviewed-current-plan.json \
  --output /path/to/ci-observation.json
```

Review pinned PR heads, supported workflow identities, and all intended job
requirements first. The optional `--require-ci-ready` flag makes incomplete
declared CI preflights return failure. Every report still leaves scientific and
production authorization false.

The observer rejects incomplete listings. It reads each PR before and after
observation; a changed head or a closed PR prevents a current preflight result.
JSON plans are bounded to 256,000 bytes, API replies to 4,000,000 bytes, and
complete listings to 100 records. It does not automatically paginate or modify
remote state.

## Historical source material

The original [October 23 README](history/README_20261023.md),
[pinned plan](history/candidate_plan_20261023.json), and
[workflow](history/hepta-p0-p7-readiness-20261023.workflow.yml) are historical
inputs. That workflow is outside `.github/workflows` and is not active. No current
CI command observes its pinned PRs.

[BLOCKERS_20261023.md](BLOCKERS_20261023.md) records original dated findings. Those
are not current verification of the branches, scientific outcomes, native
isolation, target hardware, or FinalUse acceptance.
