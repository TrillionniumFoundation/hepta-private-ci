# Native lifecycle producer binding

This is a minimal two-file port of main PR #7523 onto native parent
`75236508fa34c07c973eb9c9cc82bb0f450d4977`, tree
`941b05333f1d6f1a287c49e59ca0caadb3f98b02`.

## Source binding

The native journal preimage is blob `afa6ee9f052def7d17e291bf0fcd4e483bf4e08f`,
18,929 bytes, identical to audited main parent
`67303c23bf170fc0d9193865455efd0d262e9e1b`. The entire LearningArtifacts crate
preimage and Types dependency tree were compared with the exact native parent.
No source conflict or branch-wide merge was needed.

The final journal is blob `ceeddc93e1476c3aec2930c741aebc6dfc3ff247` and the new
test file is blob `e8f03a0adcd6ec7986fd92574060e2e705209da8`, both byte-identical
to main fix commit `141acda92e300fc0daac12e00334a17b057e02ae`.

## Behavior

The first accepted lifecycle event fixes the declared producer for its artifact.
Later producer changes reject before replay or mutation. Snapshot recovery
reconstructs this binding from accepted history. Different artifacts may have
different producers. Actor credential/role rotation and recovery of historically
valid events after credential expiry retain their previous behavior. No record
schema, event/chain digest, selection authority or payment authority is changed.

## Executed verification

Baseline and fixed builds used real LearningArtifacts and Types crates with
independent target directories. The component workspace only narrowed members
and removed unrelated patch entries; dependency constraints/lints/profiles were
retained. All 41 selected package versions/sources/checksums match the original
candidate lockfile. No old binary was reused between worktrees.

The baseline ran the three added tests: two vulnerability regressions failed,
while credential rotation/replay passed. The other 117 tests were filtered for
this negative-control execution.

The fixed crate's normal complete selection passed **119 tests**, with
**1 existing ignored worker** and **0 retries**. That worker is exclusively
started by the passing `owner_host_process_kill_reopen_matrix` driver. No new
ignore, timeout, retry, budget change or assertion weakening was introduced.

Strict `just clippy -p codex-hepta-learning-artifacts -- -D warnings`, final
`just fix`, `just fmt`, and scoped `just fmt --check` all returned zero. No tests
ran after fix/format. Cargo emitted a configuration warning for the unselected
`matrix-sdk-store-encryption` dev-profile entry; Rust/Clippy emitted no lint
failures. The original profile was retained rather than edited for this slice.

`OBSERVATION.json` and `execution.tar.gz` preserve pins, commands, dependency
checks, separate binary hashes, actual negative/positive logs and source.
These results qualify the local Linux component run; native branch CI and
downstream integration remain separate pending gates.
