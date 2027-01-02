# Pair population hosted qualification

This additive gate leaves all required blocking rules unchanged. It checks the
frozen twelve-file candidate from the exact source commit, then runs the seven
new tests and the complete default neuron package through existing just/nextest.
It is a source-head qualification, not a prospective-merge or HIA feature gate.
The PR path trigger selects only this frozen qualification protocol; unrelated
future population edits do not implicitly reuse its twelve-file freeze.

The automatic entry runs only for PR `opened`, not `synchronize` or `reopened`.
The path filter alone would still match the complete PR diff on later pushes.
The existing manual dispatch entry remains available but was not invoked here.
Nextest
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
is retained below; later branch heads must not reuse its successful status.

## First retained qualification

Run `53251113773`, attempt `1`, qualified exact source
`98a1542106a0aa3492ce0259bce11abb43a2bdd5` and tree
`5d9dce2ed9275b773d8b70d4a43dfec1e9c44252`.
The actual results were seven targeted tests passed (581 filtered/ignored) and
587 package tests passed (one existing ignored E64 fixture test). These two
commands overlap and their counts are not additive.

Scoped fix/fmt then changed six files. The final formatter commit is
`f0ebcef272150064cd82cec63cfba8fb4fe10e8f`; those final bytes were not tested
again, as required by AGENTS.md. The retained result explicitly reports
`final_bytes_tested=false`. This event-only documentation stage does not alter
the frozen inputs, rerun the qualification, or transfer a green status to the
current branch head. Required CI retains its original events and rules.

The complete artifact is ID `18446683995`, SHA-256
`4f25ad6d041d6e80b68496d2dcd8ce3815444aa0a559edddba4136ff22efb91c`.
Both complete command logs and their observed test counts were retained. No
JUnit file was found at the runner's assumed path, so the archive does not
contain JUnit XML; the actual result is established by the preserved full logs.
