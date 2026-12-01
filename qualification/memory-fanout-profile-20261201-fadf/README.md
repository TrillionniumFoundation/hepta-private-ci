# Memory fanout fixture host profile

The original Mac Intel job `142429152203`, run `46585118120`, at source
`074ded102e56e8ffcf392756a1620528fc26c8d8` reported 284 passing Memory crate
tests, one failure and seven ignored tests. The failed fanout fixture requested
16 peers but completed four; its assertion expected all 16. The original panic
did not print full coverage, so the other 12 outcomes are not independently
classified as deadline versus discovery, transport or authority failure.

The fixture already requests a 20-second budget and states that it tests fanout
and coverage independently of the production latency budget. However,
`with_federation_sources` installs the default two-second host profile, and the
existing product path clamps the request budget to that profile. Its effective
budget therefore remains two seconds, including a one-second discovery phase.

This change installs the fixture's existing 20-second value through the existing
validated `MemoryFederationHostProfile::try_new` and
`with_federation_sources_profile` APIs. Every other limit and concurrency value
comes from the original default profile. The empty result and original
16 requested / 16 completed / 0 failed / 1 truncated / 0 omitted assertions
remain unchanged, with complete coverage included in any failure diagnostic.
The production two-second default, 30-second ceiling and budget clamp are unchanged.

The independent qualifier runs the complete original `codex-hepta-memory`
package on Ubuntu and Mac Intel, with two threads, zero retries and no test-name
filters. It requires the original fanout test to report PASS once and the complete
package to pass. Existing ignored cases and per-test deadlines remain unchanged.
Only after successful tests does it execute scoped `just fix`, then `just fmt`;
no tests follow that final phase. Source mutation fails qualification and is
retained with complete logs, original counts, exact source identities and costs.

The original failed run is retained and is not retried or relabeled. Initial
source preparation passed official Rust 1.96 formatting. Corrected native
package tests and Clippy are **not yet observed** before this qualification runs.
This is an engineering fixture correction, with no model, final-panel, useful
learning, adoption or reward claim. The separate native Replay qualification
keeps its own frozen source and execution epoch.
