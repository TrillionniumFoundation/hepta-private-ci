# Windows sandbox test-account fixture coordination

## Change and scope

This candidate adds missing Windows test fixtures to the existing account file-lock convention. Full sandbox provisioning uses fixed machine-local accounts even when tests use different temporary CODEX_HOME directories. Three core elevated tests already coordinate this resource; several other real account users did not.

The patch changes **six existing test source files, +76/-1**. It adds 12 guard call sites covering **16 active Windows invocations**: four core workspace-root tests, six sandboxed shared filesystem variants, two Windows junction variants, and four Windows-sandbox elevated tests. The existing three core guards and their complete function bodies remain identical.

The guard is held in each case's owning scope before runtime/fixture construction and through its original operations, assertions, and ordinary cleanup. Conditional filesystem guards apply only when the existing sandboxed parameter is true. Existing process-local locking is retained; Windows-sandbox unit cases acquire the legacy mutex before the account File lock. No child or nested fixture acquires a second account lock.

All three helpers retain the same known-folder/filename/open/lock contract:
`FOLDERID_LocalAppData/codex-elevated-sandbox-test-accounts.lock`, read/write/create, truncate(false), File::lock. Core and exec-server use existing dirs; Windows-sandbox uses existing dirs-next. Cached dependency archives were checked against Cargo.lock and the selected source bytes against those archives before this change; both providers use the same Windows known folder.

There is no change to production authorization, credential creation, the once-only refresh, account names, permissions, tests' original assertions, ignore attributes, deadlines, shard counts, thread settings, or Cargo/Bazel metadata. No new test, skip, account operation, production mutex or retry was added.

## Exact source identity

- Upstream parent: `b81713c2c7632d8c4450e79d2937e633d22bef42`.
- Upstream tree: `00f3e8e74daf3110f34d4431514122d49504b39f`.
- Candidate source tree: `01220a3f3a7189f1394fa1fdacc2a3f1bffa4a3b`.
- All six original source blobs were fetched at this parent and matched the earlier exact `700df0e4b8771354ecf8ba347ed36fce1305ce6e` versions.
- An independent sparse worktree used a local source-only baseline commit `8cfe217e8799b3d31b132444011d4b3156486ea1`. That local commit is **not upstream history and must not be used as a publication parent**.
- The full sparse index matched the upstream tree before editing; comparing candidate/base trees shows exactly the six authorized source leaves changed. Only about 220 KB of original source/formatter context was materialized; no target directory was copied.
- Root's staged queue/Guardian files and shared build targets were not edited.

The complete patch is `final.patch`, 11,468 bytes, SHA-256 `cb9c43a3e7816a06f6a12ac2019f3aecf3464e92761591b3245ffafea41c0d1d`. The final source manifest records every source blob, byte length and SHA-256.

## Actual validation

| Check | Result and limit |
| --- | --- |
| Original `just fmt` entry | Exit 0, 2026-11-29 18:39:33 UTC, in the independent sparse worktree's codex-rs directory |
| Formatter identity | just 1.51.0; rustfmt 1.9.0-stable (ac68faa20c 2026-05-25); Python 3.13.5 |
| Formatter scope | The unchanged repository formatter selects changed paths and invokes rustfmt with the owning manifest/edition and skip_children=true. All formatter scripts, manifests and config were pinned to the upstream parent |
| `git diff --check HEAD --` | Exit 0 |
| Source preservation inspection | All original lines remain verbatim except the existing helper's visibility declaration; 146 original assertion-macro occurrences unchanged |
| Existing guarded cases | All three complete function bodies identical |
| Added guard membership | 12 call sites, 16 active Windows invocations; one owner-scope guard per case |
| Helper contract comparison | Bodies identical after normalizing the existing dirs/dirs-next crate alias |
| Native Windows, Cargo tests, Clippy | **Not run**; this is a source/format qualification only |

`check_preservation.py` is a read-only comparison of source and Git diff, not a Rust test or a simulated account/concurrency test. It records exact removed/added lines, guard locations, unchanged assertions/attributes, and helper equivalence. It does not provide native runtime qualification.

## Original failure and remaining uncertainty

The retained official failure is from **the old head 700df0e**, run `46288442631`, Windows shard 4 job `141426561005`:

`shared::file_system_create_directory_creates_nested_directories::remote_sandboxed_no_follow`

The target reported 56 passed, 1 failed, 2 ignored, with final `CreateProcessWithLogonW failed: 1326`. This operation already goes through the original once-only credential refresh. The log does not retain the initial error or a password-generation timeline.

The original full log is retained byte-for-byte as a gzip member of the evidence archive: raw 652,967 bytes, SHA-256 `60777821314fedb711511cfa0f020444a837c35a7e0479fe1b2b399383b57c63`; gzip 105,907 bytes, SHA-256 `bad6a93f01a4b128004d2e82780a70a1565c3681a4e2ebdc50eaed8933cd2946`.

Official artifact `15320384523` (`bazel-execution-logs-test-x86_64-pc-windows-msvc-shard-4`, SHA-256 `bc26a5c1e12e2b9873ddac121576e883765082e1c755a144a22b58ba586eb527`) proves that the 28.443-second filesystem invocation overlapped several core shards. It also confirms the existing --test-threads=1 and 300-second filesystem target timeout; the core target timeout was 900 seconds. The workspace-root fixture is visible inside that interval. It does **not** prove the precise password-reset interleaving caused this job's 1326.

This candidate repairs participation in an existing same-runner-user test resource convention. It does not fix production multi-home races or orphaned setup helpers, and it does not establish concurrency correctness across Windows users. Added lock queueing must still fit the original unchanged native budgets.

No old-head CI result is transferred to this candidate. Native exact-candidate Windows CI remains required. No remote branch, PR or workflow action was performed while preparing this package.

## Retained evidence

The evidence archive contains the full original job log gzip, original failure excerpt and execution-overlap metadata; exact baseline/source manifests; this patch; actual format/diff-check results; and source-preservation inspection plus its script. The original compact execution-log archive remains available by the official artifact ID above and in the read-only investigation directory.

This qualification belongs to the six-file fixture change; it does not claim closure of any unrelated CI failure.
