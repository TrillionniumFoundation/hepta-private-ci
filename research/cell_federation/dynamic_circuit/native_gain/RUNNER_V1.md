# Frozen native gain runner

The ordered source stages are the numerical API, the twelve native controls,
their fixed protocol, the original-byte collector and the preparation tool.
No gate is launched by importing these modules or by preparing the leaf.

`prepare_v1.py --worktree ABSOLUTE --evidence-root FRESH_ABSOLUTE` first binds
the clean Git worktree and all complete files from the three numerical crates.
It snapshots the repository recipe, Python recipe adapters, toolchain, Cargo
configuration, original lock, nextest configuration and this entire research
directory. Five reused helper/template files are extracted from their exact
Git revision and recorded with independent provenance.

The preparation imports only the already reviewed preparation/process helper
copies. It verifies the restricted leaf workspace against the original
workspace and materializes a new leaf. It writes SOURCE_FREEZE.json,
PREPARATION.json and INVOKE.json. This does not compile Rust, run tests or
call a model. No older compiled binary is substituted for the new source.

The actual gate uses the exact frozen INVOKE argument vector and the source
freeze digest. The runner repeats all source checks, validates the imported
helper path and requires the recorded user nextest configuration to remain
absent. It uses the repository's `just test` recipe and selects only
`weighted_gain::tests::`. The source-bound package and lock remain complete;
the selection does not strip production code out of the crate.

The raw stdout/stderr and exact owned PID wait4 result are retained by
`execution_support_v1.py`. The collector saves every available call marker,
summary marker and malformed marker location before reading JUnit.
It accepts exactly the twelve native testcases, successful first attempts,
complete unique numerical call traces and unchanged source/leaf bytes.
A failure or ambiguous tail remains a failed result and is not retried by
this runner. The stock nextest retry is still captured and disqualifies a
first-attempt claim.

The JUnit interpretation uses nextest's published Jenkins-style representation:
skipped test reporting defaults to none; previous failed attempts are retained
as retry/flaky child elements. Those elements are refused here. The exact
status name is read before optional timing, ordinal and binary fields, so an
ordinal does not masquerade as a failure or cause a missing-PASS report.
Reference: https://nexte.st/docs/machine-readable/junit/ (read during this stage).

The code intentionally keeps incomplete entry counts distinct from returned
method totals. An accepted first attempt has 17 constructor and 22 check
entries/returns, including the registered refusals. There is no claim of
complete error-variant coverage: ProductOverflow, LimitOverflow and
ShapeOverflow are unreachable with the current typed bounds; the sum overflow
case is an actual reachable refusal.

The frozen invocation is one build/test command. Compiler processes, nextest
worker processes and their nested costs are not relabeled as one model
prediction. The result has no state publication, risk reservation, reward or
semantic utility effect.
