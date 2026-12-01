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
source preparation passed official Rust 1.96 formatting. The first independent
qualification is recorded below; the corrected canonical-TMP epoch is **not yet
observed** before its new run.
This is an engineering fixture correction, with no model, final-panel, useful
learning, adoption or reward claim. The separate native Replay qualification
keeps its own frozen source and execution epoch.

## Original independent qualification and runner correction

At exact source `817b7309e2bf640ae8301373f37b755dd0f79025`, run `46599652586`,
Ubuntu job `142477360980` passed **285 tests, 7 original skips**, then scoped fix,
fmt and the unchanged-source gate. The fanout case passed in 2.725 seconds.
Artifact `15463791088` is 82175 bytes, SHA256
`ace47b9f3d9d96dc9d98508211e87378fe212cdf776f378d95f67e6cdd120a14`.

Mac Intel job `142477360542` failed with **125 passed, 160 failed, 7 skipped**.
All 160 original failure records report the existing canonical-directory guard
rejecting a symlink-traversing cognitive root. The fanout case failed at consumer
store construction, before reaching the profile or peer work. Artifact
`15464147144` is 78057 bytes, SHA256
`a3a2b18b71ac4d798873614b8473efb65f2f980080fd8aa2e5664665978992da`.
All 107 selected source hashes and 9 retained source files match exact Git source
on both platforms. Neither original result is relabeled or erased.

The historical Mac Intel baseline was a Bazel job. Its original log and workflow
explicitly allocate a private canonical `/private/tmp/bz.XXXXXX` root and pass it
through `CODEX_BAZEL_MAC_TEST_TMPDIR`; the original test launcher applies it to
`TMPDIR`. The first independent Cargo runner omitted that fixture setup.

The new runner epoch uses the already qualified owned canonical temporary-root
helper from exact source `ab037520e7eec04f6fbb6e457dcd866f832194a4`, verifying its
two file hashes and unchanged 8 cleanup controls. It records cleanup on failure
as well as success and requires the private root to be gone before qualification.
This only establishes the explicit canonical fixture scope; it does not claim
default long-path production behavior. Rust bytes remain exactly those of source
817b7309, including the production symlink refusal and every fanout assertion.
The full package gate now also explicitly requires the original 285-pass /
7-skip denominator, with no new ignored cases or test filters.
