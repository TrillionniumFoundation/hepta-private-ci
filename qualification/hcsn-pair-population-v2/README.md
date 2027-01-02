# Pair population hosted qualification

This additive gate leaves all required blocking rules unchanged. It checks the
frozen twelve-file candidate from the exact source commit, then runs the seven
new tests and the complete default neuron package through existing just/nextest.
It is a source-head qualification, not a prospective-merge or HIA feature gate.
The PR path trigger selects only this frozen qualification protocol; unrelated
future population edits do not implicitly reuse its twelve-file freeze.

Use one PR event or one manual dispatch for the candidate, not both. Nextest
retries are explicitly zero, a workflow re-run attempt is rejected, and a failed
targeted gate stops before the package gate. A failed package stops before fix.
There is no automatic source repair, dispatch retry, commit, ref update or push.

The original CI recorder retains its complete bounded merged stdout/stderr log
and exact command/source identity. Output-limit or timeout events fail rather
than count as complete passes. Targeted and package evidence and JUnit files have
different directories. Counts are parsed from actual final nextest summaries;
the targeted command must observe exactly seven passing tests.

After both tests succeed, scoped just fix and just fmt run once. The formatter's
actual selection must be exactly the twelve candidate Rust paths. Full fix/fmt
logs, initial and final source copies, SHA-256/byte inventories, the complete Git
tree inventory, support inputs, tool versions, and before/after patches are
retained. Unexpected edits outside the twelve paths fail. No test runs afterward.
SUMMARY.json distinguishes tested input bytes from a format/fix-modified final
candidate; altered final bytes require review and are not called byte-tested.

The workflow uses the existing setup-ci action, pinned Rust 1.96.0, just 1.51.0,
nextest 0.9.103 and the existing hepta_ci_exec.py. All retained files live outside
the source checkout and are uploaded even after failure. The workflow requests
only read permissions and publishes no source automatically. Its first execution
has not yet occurred when these gate files are authored.
