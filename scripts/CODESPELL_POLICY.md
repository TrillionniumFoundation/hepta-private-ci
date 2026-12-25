# Spelling checks for retained research evidence

The gate keeps the repository spelling configuration and the three existing exact CI exclusions.
It uses Codespell 2.4.3, the version recorded in the failing CI job, with the reviewed wheel hash.
The repository configuration and ordinary ignore-word file remain unchanged.

## Input rules

- Every tracked file and every non-ignored untracked file is considered. Existing directory, hidden-file and filename rules are retained.
- The artifact register lists exact paths, byte lengths and SHA-256 values. Missing, renamed, changed or symbolic-link entries fail before the scan.
- Original generated output, compiler logs, captured tool records and binary artifacts are retained as observed. Their spelling is data, not an editorial correction.
- Registered Python capsules are parsed without importing or executing them. Only long base64 string literals are masked in temporary input copies; adjacent code, comments and documentation are still checked.
- Original files are never rewritten. Temporary filenames in scanner diagnostics are mapped back to their repository paths.
- The vocabulary has explanations and explicit file scopes. It is not a repository-wide ignore-word list. A valid term in one listed file is still reported in an unrelated file.
- New files are scanned by default. Neither research directory is excluded.
- Artifact and policy identities are checked again after all scanner batches. Scanner errors, timeouts and identity changes fail the job.

The initial register covers 31 whole artifacts and 10 Python capsules.
The initial vocabulary contains 28 terms in 111 exact scopes, including its own definition file.
The original 876 findings are accounted for separately: 169 already existed in unchanged live-base subtrees and 707 belonged to added branch subtrees.
Those 169 baseline findings are retained in the audit table, rather than presented as fixes introduced by this branch.

## Validation boundary

The isolated original scan reproduced the same 876 findings, including duplicate occurrences.
Ten regression tests cover positive use, an equal-length evidence mutation, unrelated prose, vocabulary scope, text next to a capsule, missing files, links, malformed paths, existing directory skips and evidence changed during scanning.
The complete post-change scan and its fixed source identities are reported with the CI repair evidence.
A local successful spelling scan does not replace the remote Actions result, architecture qualification or dependency checks.

When updating retained evidence, add a reviewed new path or revise the exact register with its provenance.
Do not update a recorded checksum just to suppress an unexamined spelling finding.
When adding a technical term, document its meaning and the exact files that need it.
The legacy configuration can still skip files under its original rules; this change does not claim those legacy exclusions are newly byte-bound.
