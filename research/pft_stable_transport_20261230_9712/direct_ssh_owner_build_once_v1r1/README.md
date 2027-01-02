# One-shot owner observation build

This prepared package is not authorized to run by itself. Root renders the independent workflow and writes a positive ADMISSION.json with a fresh expected_before and the exact SOURCE_FREEZE.json SHA. The workflow uses only that new admission path as its push trigger. Do not replace prior admissions, dispatch manually, rerun, deploy, or update a Runtime ref.

Runtime baseline is 837d0b1b78c1230b6953dcc6a35a738799961df7. All five reviewed overlays remain exact original candidate bytes. See SOURCE_BINDINGS.json, TEST_ROSTER.json, RESOURCE_CONTRACT.json and PROTOCOL_V1_ZH.md.

The workflow lives in hepta-private-ci and checks out the complete Runtime source as a read-only baseline before applying the five local files. Only the isolated checkout is modified. Rust 1.95.0 and nextest 0.9.137 are required, never substituted with stable/latest.

Acceptance requires the full all-target/all-feature locked test-harness build, an exact observed 7-test metadata list and 23-test original direct list, 30 matching successful JUnit cases, retries=0, full phase terminal/stream checks, and complete source/lock/package post identity. Failed prefixes are uploaded before the job reports failure. Original test binaries remain isolated processes.

Supply is not preclaimed available; the actual job must preserve exact version, manifests, crate hashes and errors. Compiler AS is 12 GiB; the 256 MiB metadata cap applies only to the harness runner. RLIMIT CPU limits are per process, not aggregate tree CPU. The 130 minute hosted deadline and launcher 7200+20 second deadline are separate.

The original full-operator catalog gate, no-default-feature CI, all original tests, Clippy/release/prospective-merge and real host/provider deployment remain pending. No reset/replacement of the stopped direct SSH owner is performed.

Artifacts preserve raw whole-phase stdout/stderr, result/exit/JUnit/source manifests and failures; they do not include the multi-GiB target cache. No temporary download URL, credential, private host/account identifier or previous unknown-job payload belongs in this public execution package.
