# Preserve the complete original retention execution archive

The required blob-size check on the native integration candidate failed because
one intentionally committed original Actions ZIP is 602,017 bytes. The existing
policy permits reviewed, exact repository-relative paths for intentional large
assets. This change adds only
`qualification/dense-retention-20261130/EXECUTION_RUN_46531793726.zip`
to that existing list.

## Identity and completeness

The source parent is
`343cbf11238db2a320bbbe7f34df92bd3614bf98`. The archive already exists there as
Git blob `49129c2ec496f4b800d63b7f61794ce6f36c42ed`; its SHA-256 is
`f7e3b4c315494d1b601f3be1421254055df4550f9430198d9f8ffc82d5bc6c39`.
Both its size and SHA-256 match
[original Actions artifact 15433360674](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/actions/artifacts/15433360674)
from [run 46531793726](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46531793726).
All 317 original manifest entries match the archive bytes; its 318 members
contain exactly those entries plus the original manifest. No archive entry is
rewritten, omitted or recompressed.

The original archived run is retained with its recorded limitations: native
tests passed, the workflow still had a package-format failure, neither research
path produced an eligible candidate, and it did not score a new final panel or
authorize adoption or reward. Adding a size exception does not change any of
those observations.

## Actual validation

The original hosted failure is
[job 142354566665, run 46558536113](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46558536113/job/142354566665).
Its complete decoded log is preserved losslessly as
`original-job-142354566665.log.gz`.

The unchanged original checker was executed locally against the exact original
108-file range, from `b738c187016371a60165fdf82ca2a57112f5082a` to
`343cbf11238db2a320bbbe7f34df92bd3614bf98`, with the original 512,000-byte
threshold. The original allowlist returned exit 1 and this ZIP was the only
violation. The candidate allowlist returned exit 0 on that same full range.
Full command arguments, exit codes and output are in `before.json`,
`before.log`, `after.json` and `after.log`.

These are actual executions of the original checker with the candidate
working-tree allowlist. They are not a hosted check of a new published commit.
All newly prepared evidence files are below 512,000 bytes. No native package,
model inference, training or final-panel evaluation was run for this policy
repair.

## Policy boundary

The existing checker strips `#` comments and compares exact paths. The SHA-256
and Git blob comments are review metadata, not hash enforcement by that
checker. The independently executable `verify_archive.py` records and verifies
the original bytes. The default limit, comparison range, checker, policy
workflow and every other allowlist path remain unchanged.

A fresh read of PR #7751 found the same `343cbf` head with no discussion
comments. Searches for the exact archive/run plus allowlist, and complete
pagination of matching `blob` and `allowlist` branch names, found no existing
repair for this path. Preparation uses the separate local branch
`fix/native-cell-retention-archive-allowlist-20261201-fadf`; publication and
integration remain with the root owner.

## Original workflow formatting follow-up

The exact `42c66f44af4d4eaa910faf513de04cd18f8e1382` publication passed its
hosted blob-size check, but the repository build check failed on five inherited
workflow files in [job 142426965750](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46584461739/job/142426965750).
The full decoded job log and an actual local reproduction are preserved in
`workflow-format/`. Locked Prettier 3.5.3 changed 21 string-quoting lines; all
five parsed YAML structures are equal before and after. The workflow triggers,
jobs, source bindings, test commands and deadlines retain their original values.

This mechanical follow-up does not close the separate original macOS test
failures in [job 142426966290](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46584461739/job/142426966290):
three code-mode host endpoint waits timed out, and the positive supervisor drain
fixture returned false. Those native outcomes remain failures until a separately
qualified repair addresses them. No native or scientific execution is claimed
by this local formatting verification.
