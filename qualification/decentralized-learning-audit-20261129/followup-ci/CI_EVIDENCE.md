# Native CI follow-up evidence

This is a dated evidence archive. It does not qualify the documentation commit's inherited production source, transfer an old head's pass to a newer head, or close all project gates. Exact tested heads and merge trees stay separate from the commit retaining these records.

| Source and execution | Observed result | Retained evidence |
| --- | --- | --- |
| #7404 head 700df0e4; Mac ARM job 141426561002 | Actual daemon product PASS 0.7s and forwarder PASS 45.3s; neither cached. App-server retains two zsh-decline failures before its original retry succeeds, FLAKY 2/18. | [Full decoded log](native-ci-700/job-141426561002.log.gz), [byte manifest](native-ci-700/manifest.json) |
| Same head; Windows shard 4 job 141426561005 | Original filesystem sandbox case fails with logon error1326. The complete log does not identify the account mutation interleaving. Repeated diagnostic printing is not an additional attempt. | [Full decoded log](native-ci-700/job-141426561005.log.gz) |
| Same head; blob-policy job 141426486273 | Fence initialization failed before checkout; this is not an oversized-blob verdict. | [Full decoded log](native-ci-700/job-141426486273.log.gz) |
| Same head; cargo-deny job 141426560693 | Action step failed; the job-log connector repeatedly returned Transport closed. Toolchain preparation versus actual dependency-audit failure cannot be distinguished. | [Exact action/workflow sources and read-only retrieval evidence](cargo-deny-access-evidence.tar.gz) |
| #7425 head 4d90fbe6; initial native macOS job 141422114730 | crates.io DNS resolution failed before the native tests executed. | [Original full log](first-cache/original-dns-failure.log) |
| Same source and merge tree; single official retry job 141444152664, attempt2 | 50 wrapper tests and 10/10 native tests passed, zero native skips, clean worktree passed. The whole run remains failed because cargo-deny remains failed. | [Successful full log](first-cache/retry-success.log), [complete attempt receipt](first-cache/retry-receipt.json) |
| #7415 original head 6feb9154; Mac Intel job 141406650245 | Memory peer-truncation and backpressured code-mode tests failed. Completion of its scientific experiment is not whole-CI qualification. | [Complete original log](first-study-mac-intel-failure.log.xz) |
| #7430 head b81713c2; Windows shard1 job 141437984627 | Environment discovery test fails with transport disconnected; 3/4 cases passed. Proxy-task outcome and discovery-attempt count were not printed. | [Full decoded log](environment-recovery/job141437984627.log.gz), [byte manifest](environment-recovery/manifest.json), [read-only diagnosis](environment-recovery/DIAGNOSIS.md), [exact source pins](environment-recovery/SOURCE_PINS.json) |

## Identity and boundaries

Mac ARM checked out merge f27fac0a6b8cd91fadfad1b7f396621ac2a078a3. Its complete tree 1e6b8292fef5c256f8092150e12bfbdc203b3754 exactly equals source head700df0e4b8771354ecf8ba347ed36fce1305ce6e. The Windows and blob-policy rows identify the requested workflow head; a job that failed before checkout cannot prove a tested working tree.

The first-cache retry retained head4d90fbe67664717a3463fd45ed96ff1ebeb9b4fa and checkout6e37d07c8eef27e6db9b7f95a62c8cae5651d07e, tree6c891776122bcebae4f9653f7498fc7e15f7ad0a. The earlier API response403, while the original workflow was still running, did not start a retry. Exactly one actual single-job retry occurred after completion. The 84 scientific workers were not replayed.

The environment diagnosis states a reachable fixture failure mechanism, not a proven explanation of that Windows execution. It neither changed source nor ran a reproduction. Its proposed observability change and any later implementation require separately identified evidence.

[The check-run snapshot](ci-status-20261129T181331Z.json) preserves the later heads' state as observed at 18:13:31UTC, before the cache retry's recorded finish. It contains check metadata only; a success entry alone does not establish a noncached target execution. Subsequent results must be appended with their own timestamps and source identities.

The [Chinese audit report](../REPORT.zh-CN.md) separately discusses source findings, three fixed-cost campaigns, HIA, circuit design and still-open end-to-end goals. The original Rust sources and guard policies are unchanged by this evidence branch.
