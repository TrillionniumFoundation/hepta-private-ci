# CI observations and unresolved gate results

The historical cargo-deny job failed inside its `Run cargo-deny` step. Its diagnostic log has not been recovered, so the cause remains unknown. `CI_OBSERVATIONS.json` retains the API observations and separates them from source fixes and later queued runs.

## Historical cargo-deny failure

[Run 49466419732, job 152279718341](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49466419732/job/152279718341) tested head `e45292bbdfdab7be3e715c49623222d19271c7ae`. The job is recorded as `failure`; its parent workflow was later recorded as `cancelled`. Toolchain installation, the tracked RustSec advisory-policy check, and the clean-worktree check succeeded. Step 7, `Run cargo-deny`, failed.

The dedicated job-log connector returned `Transport closed`. Generic GitHub fetch does not support the job-log or check-run endpoints, and the historical run has no retained artifacts. The browser fallback showed the same failed job, but raw logs require sign-in. Its seven public annotations contain cancellation notices for higher-priority waiting workflow requests; they do not identify the cargo-deny diagnostic. No advisory identifier, license issue, dependency ban, network cause, or dependency-resolution cause is inferred from these observations.

## Codespell source correction

[Commit 7e61853](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7e61853a8c9622bfffeee67a9d5035adeb786f17) changes only the author citation for reference R8 in `THEORY.md` to the standard short form `Aviv Tamar et al. (2015)`. The commit diff was read directly. This is the source correction for the reported historical Codespell issue. It does not modify a spelling allowlist, deny configuration, dependency, or workflow gate.

The correction's presence in Git is established. This report does not claim a later Codespell CI run passed: the observed blocking run at that commit was queued, and that observation does not establish the result for later heads.

## PSD and HIA recovery

The original PSD gate remains `LAUNCHED_RESULTS_NOT_YET_OBSERVED`. One further read of job `desktop / 1a2783fbe0c-10ced-1c97b`, plus the two original HIA artifact-tail reads, returned MCP timeouts. These observations were appended to `RESOURCE_COVARIANCE_GATE_ATTEMPTS.json` without removing earlier attempts or submitting a replacement execution identity.

The four frozen PSD Rust sources and the original input checkpoint survived the local environment interruption; their SHA256 values were verified again after recovery. No test pass or failure is inferred from the interrupted environment or unavailable job observations. The earlier 166-test PASS belongs to `codex-hepta-ndu` and is not a result for the newly changed `codex-hepta-prompt-optimizer` crate. The previously completed HIA finite execution and per-case comparisons remain separate from the two incomplete raw-artifact downloads.

A later read of the same original PSD job, after local execution had recovered, returned `Mcp error: -32603: Internal error`. That observation is appended to the gate-attempt record. It still supplies no authoritative process exit or crate-test result, and no replacement job identity was submitted.
