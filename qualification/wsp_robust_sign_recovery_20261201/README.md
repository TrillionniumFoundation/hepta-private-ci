# Recovering disclosed-world robust terminal certificates

This research-only package replays the original 128 disclosed worlds after a
local environment replacement erased temporary outputs. It does not introduce
new examples, change checkpoint parameters, or supply a new holdout result.

The recovered Rust source matches the SHA256 recorded before the interruption.
The recovered input is required to match its original SHA256. The runner also
requires the newly generated output to match the original recorded SHA256.
Reconstructed source text and a repeated computation are distinguished from
recovering the erased execution receipt. The separate native-gain attempt made
before the interruption remains UNKNOWN.

`restore.py` verifies two immutable private evidence archives and every selected
member before restoring graph, score and interval inputs. `run_recovery.py`
checks graph and array hashes plus the exact policy oracle before execution,
records each completed stage, and computes downward binary64 averages from the
exact rational certificates. `replay.py`, `robust_terminal.rs` and `PROTOCOL.json`
retain the recovered original algorithm. Paths in that original script reflect
the original workspace; private input materialization is separate from the code.

The native program accepts posterior intervals; it does not authenticate their
model provenance itself. Only this offline evidence wrapper binds the inputs to
the saved source program output and checkpoint-derived arrays. A production
integration must construct its interval internally from its admitted checkpoint.

The seven posterior and three transition radii are declared sensitivity sets,
not calibrated market uncertainty. Transition centers are the exact rational
normalization of the saved nonnegative rows. The original-graph descriptive
values retain the saved dyadic rows. Those two semantics are not silently mixed.

The guarantee concerns gross model utility. The strictly rounded mean applies
only to the stated uniform empirical world law. Each tested uncertainty setting
contains zero-gain worlds, so an unknown future world law has lower bound zero;
any strictly positive extra cost prevents a universal positive net-gain claim.
No compute-time-to-utility conversion or market-law calibration is invented.

Restoring this computation neither reclassifies the erased 512-world confirmation
as durable evidence nor combines it with a later independent confirmation.
All code, seeds, manifests and stage receipts must be persisted before further
long experiments. Production adoption remains false.
