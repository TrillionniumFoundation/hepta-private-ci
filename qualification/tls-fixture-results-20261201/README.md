# Original TLS fixture qualification: Linux and ARM

Source: `5bb433bbd561d595d4543648a2862bd04360c6f2` ([#7740](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7740)). Both original complete HTTP-client packages passed on this exact head and remained byte-identical after scoped fix and explicit-base formatting. The original five-second deadlines and request/TLS assertions were unchanged. There were no retries and no skipped tests.

| Platform | Original tests | Test body | Build plus tests | Complete qualification |
| --- | ---: | ---: | ---: | ---: |
| Ubuntu 24.04, x86_64 | 93/93 | 2.766 s | 79.949333 s | 99.061665 s |
| macOS 15, arm64 | 95/95 | 2.745 s | 96.371954 s | 114.744719 s |

The previously failing proxy case passed in 0.143 s on Linux and 0.220 s on ARM. The two extra ARM tests are platform-specific tests in the original package; counts are not merged or transferred between platforms.

## Preserved evidence

Run [46550340697](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46550340697), jobs 142311740650 and 142311741226, executed the unfiltered package, scoped fix, explicit-base fmt and diff checks. Each original ZIP contains 15 files with 14 fully verified manifest entries: exact before/after source, all command logs and costs, source identity, empty final diff and execution records. Full workflow logs are also retained here. `VERIFIED_READBACK.json` contains source, platform, artifact and timing details.

- Linux artifact 15441855621: 21,345 bytes, SHA256 `1d243cd87c1f6a26122c0c04e4bbd2e6a1e4457ba850dfc31e0c1c27b7ad0810`.
- ARM artifact 15440483509: 21,470 bytes, SHA256 `5d495507474e02d2c29cb831b6c964fa09945bd5c7019d3239029ee5a9ae069f`.

An independent readback downloaded the original archives, verified every manifest entry and complete member coverage, matched both source copies against the published candidate, checked exact test counts and the original proxy case, and required all four command exits to be zero. Readback job `1a22f49baf0-4d5a-2fa` completed with exit 0 and complete durable output. It took 2.367147 seconds; this is offline evidence verification, not another test run.

## Scope

The fixture change prepares the proxy certificates before starting the origin's bounded accept deadline. This removes certificate preparation from that deadline. These observations establish the two complete package passes. They do not turn the earlier ARM Bazel run's 419-pass/2-failure result into a pass; that original failure remains preserved in [#7752](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7752). The separate evidence-history timeout and the five-package combined-source gate have their own qualification records.
