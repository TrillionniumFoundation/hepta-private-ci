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

## Additional completed jobs, observed 2026-11-29 19:01 UTC

These are subsequent executions, not replacements for the earlier rows. The [additional byte manifest](native-ci-additional/manifest.json) records complete decoded logs and their lossless gzip identities, including the two later Windows rows below. [Checkout/tree bindings](native-ci-additional/checkout-trees.json) identify the actual merge commit and identical source-head tree for each job.

| Exact source head and job | Observed execution | Complete log |
| --- | --- | --- |
| #7423 `5af43fdcaeabf30328b4768cd5f617ec9c89db04`; Intel Mac 141427844943 | Noncached FinalUse process integration PASS 0.3s, host unit PASS 3.7s, issuer helper PASS 0.7s and infer binary PASS 0.3s. The same job fails the original 13MiB forward write deadline and Cloudflare WebSocket-event wait. 408 targets pass and two fail among 410 executed; 167 skipped. | [Full log](native-ci-additional/job-141427844943.log.gz) |
| #7430 `b81713c2c7632d8c4450e79d2937e633d22bef42`; GNU 141437984732 | Job SUCCESS; app-server 58.5s and core 87.6s actually executed. Wine executions are not native Windows qualification. No FLAKY/FAIL lines. | [Full log](native-ci-additional/job-141437984732.log.gz) |
| Same #7430 source; ARM Mac 141437984743 | Job SUCCESS; app-server 108.8s, core 122.8s, forward 26.3s and environment 9.9s actually executed. No FLAKY/FAIL lines. | [Full log](native-ci-additional/job-141437984743.log.gz) |
| #7404 `700df0e4b8771354ecf8ba347ed36fce1305ce6e`; Intel Mac 141426561010 | Job FAILURE: memory peer-truncation; 407 targets pass and one fails among 408 executed, 166 skipped. Original retry diagnostics remain. | [Full log](native-ci-additional/job-141426561010.log.gz) |
| #7410 `f6b26ad29bd6e83ec06d19f4b017eb2c2b09dccc`; Intel Mac 141427416480 | Job FAILURE: memory target has two failing cases; supervisord product target has one failing five-agent restart case. 406 targets pass and two fail among 408 executed, 166 skipped. Original core/app-server FLAKY outcomes remain. | [Full log](native-ci-additional/job-141427416480.log.gz) |
| #7433 `bf1b8d135c0617eed33788bd3006edc0fbf2e1b9`; Windows shard3 141444133475 | Original PowerShell stdio fixture exceeds its one-second initialization deadline; 251 cases pass and one fails in this target. Exact source still contains that old fixture and does not inherit #7404's cmd change. | [Full log](native-ci-additional/job-141444133475.log.gz) |
| Same #7433 source; ARM Mac 141444133409 | Supervisord five-agent restart case fails with read timed out; the other case passes, total 70.56s. Overall 407 targets pass and one fails among 408 executed, 166 skipped. | [Full log](native-ci-additional/job-141444133409.log.gz) |
| #7404 `700df0e4b8771354ecf8ba347ed36fce1305ce6e`; official blob-policy retry 141453580813 | Attempt2 SUCCESS at 18:51:29UTC after exactly one actual single-job retry, with unchanged source and policies. Original blob-size and clean-worktree checks executed. Fence is audit/observation-only, not enforcing protection. Other failed jobs remain failed. | [Full log](native-ci-additional/job-141453580813.log.gz), [retry receipt](native-ci-additional/fence-retry-receipt.json) |

The [19:01 check snapshot](ci-status-20261129T1901Z.json.gz) records #7410, #7430, #7433 and #7443 separately. It is a non-atomic collection of read-only API responses, not a new test run. The complete 630,533-byte JSON is losslessly compressed to meet the unchanged repository blob-size policy. #7443's Windows account-lock candidate had not completed native qualification at that observation.

The [read limitations](read-limitations-20261129.json) retain the exact HIA manifest timeout and classic main-protection 403. No native HIA operation or alternate credential route was used. Cargo-deny action failures continue to be UNKNOWN at the internal-step level because the available full-log request failed. No dependency-audit policy or test deadline was relaxed to replace that missing evidence.

The environment listener implementation and its real EOF controls are retained in [#7446 at 61f474fea179440fd47beef543c3834f10d43b43](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61f474fea179440fd47beef543c3834f10d43b43/qualification/environment-proxy-20261129), separately from the earlier read-only hypothesis. The complete component record includes the initial original execution, the after-labelled invocation that reused the original binary, and the genuine candidate execution in a new independent target. Correct source metadata alone did not identify the actual executable in the invalid invocation. This candidate does not yet establish the original Windows failure's cause or complete integration qualification.

## Windows results observed at 19:16 UTC

The [later check snapshot](ci-status-20261129T1916Z.json.gz) retains exact-head #7443 and #7446 results as a non-atomic read-only collection. These later results do not alter either candidate's frozen local component report.

| Exact source and actual checkout | Observed result | Complete log |
| --- | --- | --- |
| #7443 `7f4aa5ed5bad6facd99c3f556d2e7671b0b18742`; checkout `a76431f4357e4d7ddbdc4319ff040b74beedea2e`, identical tree `bd2f564244f3cb6be7b566f858fffaa3921f5412` | All four original native Windows shards and their aggregate SUCCESS. In shard4, filesystem-windows actually passed 19.9s and the two sandbox binary unit targets passed 76.7/77.8s. Core encrypted subagent-notification had one original failed attempt, retained as FLAKY 1/17. Other platform and cargo-deny results remain separate. | [Full shard4 log](native-ci-additional/job-141454966028.log.gz) |
| #7446 `61f474fea179440fd47beef543c3834f10d43b43`; checkout `bffff0a9b343af9da44ad7f3936fc422f2c312e8`, identical tree `01c451f7442a6952a2844febd9b04b6eaa372416` | Original native Windows shard1 SUCCESS; the complete exec-server-environment-test target actually passed 9.7s, noncached, no FLAKY line. This qualifies that platform/target execution, not the original failure's causal interleaving or the whole CI. | [Full shard1 log](native-ci-additional/job-141459034577.log.gz) |

## Chain exact-candidate failures

[The Chain evidence package](chain1037-ci/README.md) retains original job logs, all non-executable members of three official artifacts, and the complete byte identities of the original ZIPs and two excluded compiled executables. It records the new curve25519-dalek advisory gate, the actual ARM64 confirmation failure despite five native exits of zero, and both failed x64 W1 service cases. No test, budget, qualifier or source policy was changed by retaining or reading these results.

## Exact #1037 canonical sparse input follow-up

The original canonical entry completed on exact head `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`: repository check PASS, 58 original repository tests and 29 original reference tests passed, no skips. Five missing-input refusals and the prepublication missing-input failure are retained. The physical projection contains 6,142 of 42,217 indexed files; this does not certify a full-checkout scan or native pressure qualification. See [archive identities, all original attempts and independent verification](canonical-1380/README.md).

## Additional complete original CI logs

Six newly completed original logs preserve the Chain observer-erasure failure, two Hepta memory failures, ARM Unix socket ENOBUFS and Intel dependency-loading/BEP DNS failures. The Chain repository checker itself passed on the full checkout; the later suite failed. See [job links, source identities and complete compressed logs](native-ci-1933/README.md). No rerun was performed for collection.
