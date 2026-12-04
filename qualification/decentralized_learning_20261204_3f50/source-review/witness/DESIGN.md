# A: witness transition preflight

Status: source only; no formatter, Cargo, model or native test has been executed. Base is the exact e3b commit.

The original complete `record_witness_durable` transition runs on a clone before any witness or CURRENT publication. It checks phase, exact withdrawal scope/frontier, admission integrity and time/eligibility, registry receipt, witness context and binding. `DatasetWithdrawalRegistry` in closure_v2.rs is an owned value: an optional scope, a Vec and two BTreeMaps. Its append operation needs `&mut self`; this call only holds `&DatasetWithdrawalRegistry`, and `now` is a fixed value. No interior mutability is present in these fields.

The precomputed receipt and storage receipt contain binding, witness digest, file digest and encoded length. The production code explicitly compares all four fields before CURRENT publication. Thus assigning the prevalidated clone only after exact CURRENT readback retains the original witness receipt and state-digest semantics. The existing-file branch still performs actual file decoding/digest validation and synchronization.

The simpler alternative of adding a pure clone preflight but retaining the original transition after CURRENT would repeat all transition checks and could still reject a future inconsistent storage receipt only after CURRENT. The selected change compares actual receipt before CURRENT, then assigns the validated state. It does not persist the new checkpoint early.

A real witness-storage failure keeps the original transaction and leaves CURRENT absent. A checkpoint failure after CURRENT leaves WitnessDurable in memory, and an earlier RegistryDurable durable checkpoint can be resumed using its exact saved snapshot; the same head/witness are reconciled through the original existing-file path. The new source tests model both cases with actual temporary filesystem objects. They have not run.

Normal Service retains its existing publication preview, writer fence, signature verification, payload/registry writes, signed head, checkpoint and ACK semantics. The shared inner function also serves the PFT route; no PFT-specific authorization or sidecar logic is changed.

This does not resolve B: a non-acknowledged publication tied to a prior withdrawal head may be rejected by normal Service recovery after the withdrawal frontier advances. No abort/retire phase, frontier rollback, historical receipt rewrite or published-head rollback is introduced here.
