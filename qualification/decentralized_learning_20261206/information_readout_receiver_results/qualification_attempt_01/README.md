# Receiver-only replay qualification — attempt 01

All 72 predeclared parent/policy/law cases passed.  Each case compared the instrumented original simulator with the uninstrumented original and with independent receiver-only transcript and actual-drive replays.  The 792 stored dtype/shape/byte equality predicates are all true.  The three malformed-input boundary checks reject undeclared source metadata, nonzero unreceived payload, and a direct source-value-to-sink coefficient.

This is qualification of the frozen source at commit **35d9496f8ac5bf6a92db458d7eed7f0263a19159**.  It is not a fitted readout result.  There were **zero SVDs, zero head fits, zero teacher calls, and zero hidden-weight edits**.  No validation or fresh task generator was used.

## Actual cost and identity

- Original durable job: `1a24bc8c8c0-e37d-14061`, terminal succeeded, exit 0, output durable and complete.
- Outer wall including imports: **18.452712886966765 seconds**; child CPU user **15.786452**, system **0.202212** seconds.
- There were 384 unique task episodes, reused across two fixed parent families and three policies.  Each of instrumented simulator, canonical simulator, transcript replay and drive replay executed 72 calls / 2,304 episode forwards; 9,216 episode executions in total.  Replays use the padded original eight-cell step and are counted.
- Python 3.12.3, NumPy 2.3.5, SciPy 1.17.0, one declared BLAS/OpenMP thread.  The full NumPy configuration and actual stderr are retained.  The harmless missing-PyYAML formatting warning is not hidden.
- Original candidate closure: **0ce24208bac50d3b310071c1e42089f825d05337ce38b730c3f683885d25720c**, 232 members plus CANDIDATES.json itself.
- Complete raw qualification archive: **1,107,883 bytes**, SHA256 **071d1240c450fe99c57a7feffca905e292cb675e39eff90ca897abc45f9935fc**, Git blob **530d0a7a2957aa5c00df0b5c8b86186e5c70cb86**; 240 archived files include all raw task sets, receiver/local arrays, per-case guards, complete qualification JSON, source/configuration/execution, stdout/stderr, outer receipt, input-materialization receipt and environment setup receipt.
- Input bundle: **105,987 bytes**, SHA256 **d1f3f3cffad470a218a26cecb1dad3ebce4b2ddf28e865d7d5ed8309c8e475ae**, Git blob **052b6bf49da359501093c1bbc2ec430e72623d7a**.  It contains 28 exact source/input files plus their manifest.  The independent private desktop materialization rechecked every file with zero mismatches.

## What this establishes

Within the pinned concrete FP32 runtime and checked cases, the legal V0 receiver record suffices to reproduce the sink's actual drive, all forty state checkpoints and terminal state/projection exactly.  No source value, marker, onset, width, hidden event-kind or label was accepted by receiver replay.  A complete receiver record is stored so the execution can be reproduced.  The full eight-cell state was used only for canonical audit and never as a T readout feature.

The result does not prove cross-platform equality, arbitrary-model purity, task accuracy, or statistical identification of a decoder.  Receipt timing remains information in the contract.  Observed maximum packet counts were dense 80, periodic8 10 and rise1 12; multiplying by 12 gives logical payload bytes only, not serialized wire cost.  Every development and fresh trace must pass the same receiver-only and drive-only guards before its readout is accepted.

## Publication and transport

The qualification was complete before transfer.  Read-only SSH chunk transfers encountered transient banner/connection failures; retained chunks were resumed using the original file version.  No experiment or source was regenerated.  The final Git blob exactly equals the producer's full-file Git hash.  The complete qualification must be published and its closure verified before the separate fit phase can start.
