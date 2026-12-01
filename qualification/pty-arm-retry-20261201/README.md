# PTY ARM retry: complete unsuccessful CI evidence

This record preserves the **complete decoded log**, including both remaining failures and flaky retries, for [Actions job 142275791583](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46528128980/job/142275791583), not only the passing PTY lines.

## Exact source

The job checked out synthetic PR merge **e65a59c83fe48c6c70787b2a941f54aaabc13ef3**, merging PTY source **d85f0346c006da6567e78606b7892d8245b0ddd9** into **b738c187016371a60165fdf82ca2a57112f5082a**. Both the checked-out merge and PR source have Git tree **2271bb0c01dd3e97a7332341277a907112d49e54**, independently read from GitHub Git commit objects.

Actual platform/job: Bazel test on macos-15 for aarch64-apple-darwin. The complete log starts with runner provisioning and ends after credential cleanup and orphan-process termination.

## Actual results

| Result | Observation |
| --- | --- |
| Complete job | Failure |
| Executed targets | 421 |
| Passing targets | 419 |
| Failing targets | 2 |
| Platform-skipped targets | 175 |
| PTY unit tests | PASS, 5.4 seconds |
| App-server unit tests | PASS, 12.9 seconds |
| App-server integration target | PASS, 117.8 seconds |
| tui-unit-tests | FLAKY; one failed attempt among nine |
| core-all-test | FLAKY; one failed attempt among seventeen |

The PTY target's success is evidence for the cancellable write change on this ARM run. It does not make the full CI job successful. Cancelled release/clippy lanes elsewhere in the workflow are not passes.

### Remaining failure: qualification evidence

`//codex-rs/hepta-evidence:hepta-evidence-unit-tests` timed out at **300.2 seconds**. The real 513-reference test was still executing. The predecessor traversal boundary test had been slow but eventually passed before this timeout.

Source review found repeated complete candidate-history reference serialization on ordinary receipt append, whose independent-decision validator discarded that digest. PR #7746 preserves live validation of every historical row and the existing 8192 bound while removing only unused reference serialization. It adds a real 512-reference success check without removing any of the 513 signed appends, plus a live old-row corruption/exact-signature replay control.

The subsequent Linux source gate and one same-host boundary timing comparison are reported in that PR. They do not retroactively change this failed ARM result or prove the full Bazel timeout resolved.

### Remaining failure: HTTP-client TLS fixture

`//codex-rs/http-client:http-client-ca_env-test` failed in **10.2 seconds**, with nine methods passing and one failing. The failing TLS-intercepting-proxy method reported origin accept timeout, proxy connection refused (OS error 61), and the resulting client TLS UnexpectedEof.

The fixture starts the origin's five-second accept window before preparing the proxy's certificates. Under load, that certificate preparation can consume the origin's window. PR #7740 moves preparation ahead of the origin listener start while retaining the original five-second bound and all TLS/forwarding assertions. This is a source-supported causal hypothesis under separate native and ARM qualification, not a claim that the original failed job passed.

## Exact retained text

The three parts are split only at newline boundaries. Concatenating them in order recreates the complete API-returned UTF-8 log, including its initial BOM.

1. [JOB_LOG.part01.txt](JOB_LOG.part01.txt)
2. [JOB_LOG.part02.txt](JOB_LOG.part02.txt)
3. [JOB_LOG.part03.txt](JOB_LOG.part03.txt)

Total UTF-8 bytes: **1264943**. [MANIFEST.json](MANIFEST.json) records each part's exact Git blob and byte count. The publication readback is compared with all three original strings in sequence.

The workflow's separate 10440046-byte Bazel artifact 15439397670 has reported SHA256 **42b12bfe56b85838ba7a8322556b452b4049d3b41b13225f9c87f9f71d81d4e7**. Its full binary ZIP is not included in this text-log record. This file makes no claim to archive unrelated jobs.
