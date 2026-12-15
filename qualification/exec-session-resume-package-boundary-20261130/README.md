# Session-resume helper Bazel package boundary correction

The first #7584 source epoch passed the native Cargo gates but failed the actual
Bazel Linux and macOS build actions. The original static assessment that the
parent tests/** glob included the helper missed the existing nested Bazel package
at tests/support/BUILD.bazel. This follow-up corrects that assessment and source
placement; the original failed logs remain complete.

## Change

Move the private session-resume helper from tests/support/session_resume.rs to
tests/common/session_resume.rs and change its explicit Rust path. The helper is
byte-identical. The two locations are not interchangeable for Bazel: support is
an existing independent package, while common remains inside the exec-server
package. No build rule, production logic, retry condition, five-second deadline,
or assertion changes.

## Actual verification

The affected original native process target completed 6 tests, 6 passed, 0 skipped.
Its test summary was 0.650 seconds; the full command took 183.358135 seconds.
The subsequent scoped fix completed in 117.009626 seconds and explicit fmt in
0.138396 seconds. All eight monitored source identities were unchanged through
each command. No tests ran after fix or fmt.

The local executor has neither Bazel nor Bazelisk. These native results do not
claim a Bazel pass. The updated PR must obtain new actual Bazel action results.
The four complete original CI logs in the archive cover GNU clippy, GNU release
build, GNU tests and musl tests. All checked out caa9191bbc8a7dd3c05ef44acf38e3cbda932dd3,
whose full tree equals the original published 785ba446 source tree.

The separate current-main integration proposal is not this source epoch. In
particular, current main already contains changes to the portable daemon client,
Memory expiry coverage, and the small FinalUse issuer; those need an explicit
combined source gate instead of being overwritten with this historical branch.
