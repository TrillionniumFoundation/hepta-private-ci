# Current Cell owner evidence: source-stage qualification index

This source stage adds the owner-bound current Cell witness export and five behavioral tests.
The five Rust files remain exactly the bytes published at `fa54076c9cafffd1901b067ba73dec9c41cc7590`: 444 added lines.
The export retains the shared journal frame identity separately from the numerical partition checkpoint.
It grants neither Neuron V2 identity nor training, FinalUse, or reward authority.

## Native qualification

The tested candidate was `8abbc6f3fce9344ca75770bbfa2d896ada61bcee` on Rust 1.96.0.
The focused gate passed 5/5 and the complete neuron package passed 287/287, with no skipped tests.
The 169 captured inputs stayed identical during both test runs.
The final scoped fix and formatting left production bytes unchanged and formatted two test files.
No tests were rerun after fix or formatting. Packaging this evidence does not add a new native result.

## Preserved evidence

[The separate reviewable evidence stage](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/audit/cell-owner-current-evidence-20261202-84ee/qualification/cell_owner_current_evidence_20261202_84ee) contains the original validation scripts in plain text and an exact, individually hashed archive of all 42 original qualification files.
[The immutable original evidence](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa54076c9cafffd1901b067ba73dec9c41cc7590/qualification/cell_owner_current_export_20261202_84ee/README.zh.md) remains in Git history, including setup and packaging failures.
Source PR: [#7965](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7965). Its body links the evidence PR.
