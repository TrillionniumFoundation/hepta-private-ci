# Local validation harness correction

The first authorized local engineering attempt ended with exit 1 after
3.1377626309986226 seconds. All 22 completed checks passed. The failure occurred
while executing the isolated adoption `Router.plan` method: its explicit test
namespace omitted the standard-library `os` module used by `os.fstat`.
This was a validation-harness error, not an observed defect in the frozen
Colab package. No task child had been started at this point.

The original harness, stdout, stderr, and `actual/` result remain unchanged.
The corrected harness adds only `os` to that isolated namespace, writes a new
`actual_v2/` directory, and reduces its self-alarm to 20 seconds and external
watchdog to TERM at 24 seconds plus a 1-second KILL grace. Together with the
completed first attempt, the planned execution bound remains below 30 seconds.
No frozen product source, cloud resource, SDK authentication, or Git ref was
modified.

The corrected main attempt completed the actual private-input roundtrip,
including child limits, immutable input attestation, durable submit/run ledger,
and verified artifact collection. It then encountered a fixture precondition
failure in the old ordinary runner. That runner sets its declared per-file
cap directly; the fixture had inherited `RLIMIT_FSIZE=4 MiB` but declared the
default `max_artifact_bytes=32 MiB`, so the child exited with
`ValueError: not allowed to raise maximum limit`. The new ordinary path retains
that same code. The frozen package was not changed.

The private success and old-path failed prefix remain in `actual_v2/`.
Only the two remaining ordinary-path cases are completed in a separate
`normal_completion/` run, declaring a consistent 4 MiB artifact cap. The
private roundtrip is not repeated. The first two measured engineering runs
used 3.137762631 and 4.507644055 seconds; the completion process has a TERM
watchdog at 21 seconds with 1-second KILL grace, preserving a cumulative
functional-execution bound below 30 seconds. This is not a cloud resource test.
