# Typed complete-state backend, phase 1

Frozen before its first worker execution. This stage implements a concrete
save→cold restore→advance→cold read path for the already-qualified restricted
population map. It does not retrain or repeat the previous 960-step migration
experiment. Its input is the original b1a2c5bc N=8 capsule, all eight existing
contexts and original exposed events. Fresh scientific N remains zero.

## State and authority

The checkpoint retains CONTRACT.json, arrays.npz and MANIFEST.json, with all
parameter, prior, geometry, normalizer, head, complete fast/reference/eligibility,
slow, shape/dtype and raw-byte records. The external anchor is also retained.
The typed identity is an integrity reference to those complete artifacts;
neither it nor a caller-provided SHA establishes a currently authoritative source.
All phase-1 outcomes are explicitly UNANCHORED and DENY_ALL. There is no
allow-research switch, release/adoption write or dispatch to agentd.

Readouts are full non-pickle READOUT.npz artifacts with a typed schema and every
array's shape, dtype and raw-byte SHA, including FP64 predictions, memories,
features and eligibility credit and integer ticks. They are directly consumable
and never converted into a fabricated Q24 vector. Existing V1 SparseCheckpoint
wire types and inference permissions are unchanged.

## Minimal new numerical execution and gates

1. A new OS process restores the original capsule, seals all state and emits a
   readout at t=1. This performs no state steps.
2. A second new process restores only that newly sealed checkpoint and advances
   to t=1.025 with the original event bytes. Expected work is exactly 12 state
   steps and 36 kernel attempts/completions over the eight contexts, with no fits.
3. A third process restores the new t=1.025 checkpoint and reads it with no
   advancement. Complete state and typed readout arrays must agree byte for byte
   with the preceding process. State must actually differ from t=1.

Clock conversion uses the two declared periods, 25,000,000 and 12,500,000 ns.
Ticks, multiplication, ordering, integer limits, event extents and public input
boundaries are checked. No unchecked float cast selects a physical clock.

Rejections include the existing split t=1.4 anchor against merged t=1.4 state,
an unaligned target clock, and a changed typed source component. Every such
case must reject before a kernel attempt. Reissuing a completed request must
read back the identical original receipt/PID. A saved request without a terminal
receipt must return UNKNOWN/READBACK_ONLY and cannot execute. Reusing its output
operation with changed request bytes must conflict. All failed attempts and wall
times remain recorded; no retry may overwrite an initial failed source/run.

The original capsule binds the exact Python/NumPy/numerical environment on ROG.
This small CPU continuation therefore runs there to preserve that binding.
Colab/Kaggle have priority for new compute campaigns; they cannot be silently
substituted for a different environment under this existing cold-continuation
identity. The earlier provider UNKNOWN is neither resubmitted nor reclassified.

## Subsequent native seam

The next stage adds a separately versioned hepta-neuron request/checkpoint/
proposal interface and a shared operation fence. It must preserve V1 exact
snapshot CAS, writer epoch, source/deletion frontier, stable operation identity,
pending-readback and receipt semantics. A host-provided current-source witness
must be distinguished from these unanchored mechanism results. New native
interfaces are not proof of agentd consumption until an actual native call
crosses the adapter boundary. Task efficacy and system-level net benefit remain
separate blockers.
