# Restore the existing whole-repository formatting gate

The original hosted `repo-checks / build-test` job [141622943573](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46350153066/job/141622943573) failed on research candidate PR #7528. Its actual prospective-merge checkout was `0819c4433b709637a60043eea06ff77cea498012`, combining the unchanged `7c85a33292d97e74d63d0490f4a32bc4641e1263` base and router change `3e119de9ab41d0d650ee2eecbfe449021f4677b0`.

The six formatting violations were already present in that base: five Python files and `codex-rs/rmcp-client/BUILD.bazel`. No newly introduced router or bundle module was listed by the failed formatter. This continuation changes only those six files through their original owning formatters. It does not change formatting policy, assertions, accepted inputs, dependencies, workflow routing or scientific qualification.

## Independent validation

- Original `just fmt-check` reproduced both formatting failures locally, exit 1, in 17.586057 seconds.
- Original `just fmt --all` succeeded in 15.174540 seconds.
- Original `just fmt-check` then succeeded in 14.928413 seconds. This invokes all five original groups: Just, Rust, Bazel/Starlark, Python SDK and Python scripts.
- All five Python files have exactly equal `ast.dump(..., include_attributes=False)` before and after formatting, including all assertions and literals. The Bazel change only moves the existing `unit_test_extra_srcs` keyword after `extra_binaries`; both retain the same constant values. Independent parsed comparison after sorting these literal keyword arguments is equal.
- `git diff --check` succeeds. No behavioral tests were added or rerun for this mechanical change, following the repository's instruction not to rerun tests after formatting.

The formatter used the unchanged repository configuration and frozen Python lock. Buildifier 8.5.1 was verified against the exact repository pin `887377fc64d23a850f4d18a077b5db05b19913f4b99b270d193f3c7334b5a9a7`; DotSlash 0.5.9 matches the original hosted job, and Rust 1.96.0 and just 1.59.0 match the established validation toolchain.

`MECHANICAL.json` records before/after file identities. `EXECUTION.tar.gz` retains the original hosted failure, local before/fix/after logs, the six original files and their formatted versions. Historical source-bound lock-candidate approvals are not regenerated or relabeled for this new source. Their original named-branch and source identity guards remain unchanged.

## Remaining CI is separate

The candidate's hosted Windows job [141622943876](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46350153066/job/141622943876) also failed because `remote_windows_sandbox_process_accepts_process_write` invokes a restricted-token route that this candidate deliberately refuses after an ambient parent `FILE_DELETE_CHILD` isolation defect. That failure and the unchanged refusal are preserved. Formatting does not qualify a replacement Windows sandbox or make that gate pass. The independent cargo-deny failure on PR #7529 also remains unresolved until its original diagnostic is available. Normal hosted checks must evaluate this new head.
