# Original-log collector recovery, version 2

The fixed numerical protocol ran once. Its owned just test child exited 0:
338 tests passed, one stock-profile test was skipped, and all 52 mandatory
names (40 prior controls and 12 feature-expansion controls) passed. The outer
collector exited 1 because its PASS-line pattern omitted the actual nextest
(ordinal/total) field between duration and binary name.

The original failed FINISH.json, original collector source, complete stderr,
JUnit, numerical trace frames, and source freeze remain in the delivery.
The independent reader verified these original bytes and exact source
bindings. Every new control has one ordinary JUnit testcase with no retry or
flaky child, one complete numerical trace, and two ordinary PASS lines with
the same ordinal: progress output and final output from the single attempt.

The future collector now permits the optional ordinal field. Its recovery
check reparses copied original evidence only. It launches no Rust test,
build, model, Cell, or numerical experiment. The initial failed collector
result has not been overwritten or reclassified as a successful run.

The normal scoped just fix and just fmt completed after the test run.
The only fix was a test-only needless vector replaced by an equal array
slice. Formatting changed six Rust files; original, after-fix, and
after-format bytes and complete patches are retained. Per repository
instructions, numerical tests were not rerun merely after style changes.

A lower expanded ridge objective establishes neither novel representation
capacity nor positive utility. Duplicate features can lower the penalty
without enlarging the function span; equal-input conflicting targets remain
inconsistent. Timing of this qualification is not a BP speed comparison.
