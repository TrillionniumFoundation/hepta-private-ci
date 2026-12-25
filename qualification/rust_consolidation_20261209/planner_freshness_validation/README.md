# Planner owner freshness validation

The active source rechecks each owner's observation age when preparing, finalizing and requesting execution grants. A collection-time freshness result no longer authorizes use after that owner's age limit, even when the explicit expiry is still in the future. The existing inclusive maximum-age boundary and earlier error ordering are preserved.

The three new regressions actually failed at `41043d99828cc3c57d07ee443ac259ca0da9c9a3` and passed after `f9e6668c91f12b4ce6be7d808a932dc524724652`. The first complete library run exposed ten older fixtures whose later normal/tamper operations exceeded the unchanged age limit. Correcting normal phase timestamps, without changing maximum ages, expiry, deadlines or stale/expired negatives, yielded **204/204 passed, 0 skipped** at `bb79809b213b36991dfb3288675c3484296604e6` on native Linux/Rust 1.96.0.

The published eight source blobs match `379d8cd3a9594110eb6aef4782ab37d17beed6c3`: that adds parameter comments, rustfmt, equivalent Clippy let-chains and removal of a last-use test clone. Scoped `just fix -p codex-hepta-control-plane` passed on native macOS, and `just fmt --base 9f59e0e4c8f5c122941a1bfcbca45eb2bf713dca` covered all changed committed files. These post-test changes were reviewed; the earlier 204-test result is not represented as a new test run of the final commit. Native Windows and repository-required CI are separate gates.

## Evidence

`VALIDATION.json` records actual source heads, commands, exits, job identities and all four original log hashes, including both failed stages. `FINAL_SOURCE.json` and `FINAL_LINT.patch` record the final source identities and post-test changes.

`history.pack.b64` decodes to a 38,824-byte Git pack, SHA256 `080e2cb652574c134dcdd1aa2bb27ca6fb136c58837cba9caa4d8769fb36d740`, containing the complete red/fix/fixture/style chain above base `9f59e0e4c8f5c122941a1bfcbca45eb2bf713dca`. Import with `git index-pack --stdin --strict` in a repository containing that base.

`complete-evidence.tar.gz.b64` decodes to the exact 31,673-byte deterministic archive, SHA256 `6b36219530ed2233c040cc9f05f4eba4c732ae56bec7b6bdaad8fa2725f88668`. Its manifest covers 12 original files plus the manifest itself, including complete failed and passing logs. Every member's size and SHA256 was independently verified before publication. Base64 is only the transport encoding.
