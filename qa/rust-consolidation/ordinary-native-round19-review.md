# Ordinary Rust consolidation after 8649a095

This is an in-progress integration record. The target remains ordinary Rust
branches consolidated into `main`, with HIA branches and their aliases retained.
No remote branch was deleted in this batch. The last independently read `main`
was `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`; this record does not claim that
the integration candidate has been accepted into `main`.

## Source composition

The reviewed candidate before this evidence commit is
`2fe34cd00389c8c5005ad3901d1cd0d9d7f057e5`. All source-history integrations used
normal Git merges and their natural ancestry.

- `30729092` retains the existing, stronger pinned-browser validation and the
  complete current tests. Its actual conflict was reviewed; the resulting tree
  is unchanged.
- `05044b59` retains the current Synapse version, git SHA1 and contradictory OCI
  revision checks. Its actual conflict was reviewed; the resulting tree is
  unchanged.
- `1903b60b` retains the current production scale validator and both incoming
  cross-category receipt cases. Three expected diagnostic strings were mapped
  to the current precise errors. The complete 48-test Python suite passed after
  the existing benchmark fixture was materialized from its exact Git blob. The
  initial missing-fixture failure remains in the evidence.
- `29cb9a22` retains the current successor-generation implementation and the
  original source assertions. The reviewed normal merge has an unchanged tree.
- `1724c767` adds nine original execution receipt cases to the current V2 tests.
  V1 compatibility and production validation are unchanged. The donor's
  contradictory retryable fixture was corrected for its indeterminate state;
  the original assertions remain.
- `ae93a391` retains compatible snapshot constructors, separate scheduling
  metrics and same-generation priority rotation. Eight original input-bound
  cases, the three group-digest assertions, and the original 2/1025 dequeue
  assertions are included.
- `ae965579` composes explicit, opt-in Riccati NDU APIs with the existing
  Bellman-core types. The existing five F32 tests remain and 33 incoming Rust
  tests are registered. Their native qualification is still pending. The
  frozen 182-finding spelling snapshot is independent of the current spelling
  gate; no existing workflow gate or timeout was removed.

The ordinary automation effect entry now requires schema 4 and routes through
the existing PQ decoder using the same bounded file snapshot. Legacy classical
fixtures use a test-only entry. HCSN routing and typed duplicate-field rejection
remain. The explicit ordinary-schema rejection occurs before legacy field
decoding. The restored public entry still requires Linux native qualification.

The Worker metrics fixture now shares its original file-opening helper. The
parent-continuity fixture explicitly handles invalid IDs. Eight Linux test
modules explicitly import the existing assertion macro, resolving 97 observed
macro-resolution errors without changing assertion bodies.

## Completed native results and exact scope

Linux round 19 is frozen at
`f71c3840b13423deb3383924b8c9b141360c7e56`. At the captured checkpoint:

| Scope | Observed result |
| --- | --- |
| Memory original regressions | 3 passed |
| Memory lineage group | 26 passed |
| Memory complete package | 760 passed, 12 skipped |
| Fleet durable group | 143 passed, 11 skipped |
| Model-provider PQ binding case | 1 passed, 91 filtered out |
| Provider-effect group | 12 passed, 80 filtered out |
| Model-provider complete package | 92 passed, 0 skipped |
| Agentd mem-direct integration | 5 passed |

These tests used zero retries. Counts are the native nextest summaries, and
individual log SHA256 values are retained in the companion JSON. The source of
this round predates the restored public PQ entry and later Worker fixture fixes;
its results must not be relabeled as qualification of those changes.

On Mac source `5309f615b3dba2ff7eccde30703c8a086c8d3891`, the execution-core
library passed 33 tests and the Codex adapter library passed 62 tests; mem-direct
passed its original five tests. These results precede the later nine adapter
cases. The executor proxy test subsequently passed after compiling its actual
`test_stdio_server` prerequisite, with its original request-isolation assertions.

## Open failures and repairs awaiting qualification

Linux round 19's Agentd library build failed on 97 ambiguous assertion-macro
imports. The eight-import repair is committed separately. Its sequence
integration suite ran all five tests: two passed and three failed. The observed
failures include a noncanonical ObjectiveFunction identity and two issuer
deadlines; these remain failures at the frozen source.

The Mac B04 recovery test reached restart and retained its original 60-second
limit. The successor exited with the concrete recovery-frontier mismatch
diagnostic. The repair uses the existing stopped-owner checkpoint preparation
helper after the original stop completes and before the original restart. It
retains signature verification, the actual product maintenance entry, monotone
frontier facts and the same owner. Production rejection, expected request count,
and timeout are unchanged. The repaired original test is not yet recorded as
passing here.

The remaining full-package and strict gates, newer regression cases, hosted CI,
and final merge to `main` remain pending. Branch reachability is tracked
separately from semantic and native qualification. The earlier v591 object
request that received HTTP 403 remains stopped; no alternate access route was
used.
