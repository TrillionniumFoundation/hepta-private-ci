# Current revalidation of opaque learning evidence

## Scope and invariant

An already verified Ed25519 payload is a historical authentication fact. Reusing it later must still check the host's current signer registry and the original validity interval. This stage adds `VerifiedLearningEvidenceV1::revalidate_current(&LearningEvidenceVerifierV1, now)` without accepting raw substitute evidence, signing, renewing, persisting, changing sequence numbers, minting roles, or granting model/effect authority.

The check reads the principal from the supplied current verifier, requires the original trust/objective/scope/authority epoch and the full credential/key/controller identity, validates that current principal at the supplied time, checks its current role and scheduled revocation, and preserves the original evidence issue/expiry bounds. Missing principals and rotated snapshots fail closed. A caller must obtain the verifier and clock from its real owner; this API cannot establish that an arbitrary supplied snapshot or clock is current. It does not authenticate external observations or scientific utility.

This is a small prerequisite for an independent cross-owner read-only reuse adapter. The adapter and its not-yet-passing fixture work are excluded from this commit.

## Source identity

Canonical parent: f01e71275f83d212a88b37a416850e1d41435db0 (#7519), tree 4e0d06551f7e2b77712ad635cab07ca63fd90300. Both original source Git blobs were read directly from that parent. Execution used the previously hydrated isolated ROG checkout a5a844ec892cd5ca46e3164feeb5a3e09f4c442e; its native code and these Ledger dependencies match the canonical native stage. That checkout also contains an uncompiled Agentd reuse draft. The selected Ledger library gate does not build that draft.

There are two changed source files: 40 production lines and 135 test lines, no removals or dependency changes. The existing test module grows from 412 to 547 lines so the two closely related current-registry cases can reuse its private real-key fixture without a second fixture or extra dependency. This is reported explicitly rather than counted as a new test framework.

Final production SHA-256: fd061172939460ff0788b4f9a52803939bc134b77ad30a541b3208e1ba3724b3; Git blob 979019c0a447e0c7e61a730024d31e4e0873524b.
Final tests SHA-256: f1bfcafa285128b03925e869ac11110cb0056b0e3ca2b5fcd2b72c0edf9bd6f0; Git blob 436b42ee783f50028c9210bb1f5774e0ec0c1926.

## Execution and boundaries

- `just test -p codex-hepta-learning-ledger --lib signed_evidence --locked --offline`: six selected tests passed, 126 filtered out. Four tests are existing and two are new. The new cases use real Ed25519 test keys and deterministic verifier time values; they are not real-user grants or a wall-clock lifetime/latency measurement.
- The new tests check original issued/expiry boundary behavior, scheduled revocation, non-mutation of an opaque historical value, and current key, role, credential chain, controller and epoch changes. Each replacement configuration has an actual fresh correctly signed positive control. Removing the principal is separately rejected.
- `just fix -p codex-hepta-learning-ledger --locked --offline`: exit 0; the two sources and all other Ledger files were unchanged.
- `just fmt`: exit 0 in an isolated two-file formatting projection using exact repository justfile, formatter, shell helper, workspace/crate manifests and Rust configuration. Production remained byte-identical. Only newly appended test layout changed from tested SHA f130ae35d92a179e05231447ddce098fd1c757e56ea91756931147dcdda57a73 to the final SHA above. No tests were rerun after fix/fmt, in accordance with repository guidance.
- The initial attempt to create another full offline worktree exited 128 because its promisor object set lacked unrelated blobs. No implicit fetch or credentials change was attempted. Its complete original output is retained in the lossless archive. The actual successful gate used the existing isolated hydrated checkout.

All original logs, including the failed checkout and the exact pre-format test source, are preserved losslessly in RAW_LOGS.json. Each archive member has its raw length and SHA-256, uses gzip with mtime=0, and base64 encodes the compressed bytes. Decode base64, decompress gzip, and verify the raw SHA-256. The test/fix/fmt JSON records and FINAL_SOURCE_IDENTITY.json provide commands and exact before/after source boundaries.

The API alone does not refresh Memory grants, artifact registries, evaluation datasets, current owner trust, or a FinalUse token. Its use at actual ms/us owner boundaries and cross-owner integration are separate review and execution stages. No cross-host user benefit, foundation-model training, production deployment, reward payment or performance advantage is claimed.
