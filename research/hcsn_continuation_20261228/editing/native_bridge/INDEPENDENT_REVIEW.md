# Independent mathematical and identity review

Reviewer: the HCSN mathematics agent, independent of the bridge implementer.
This is a pre-execution, read-only review. No model, fitting, native consumer,
Rust compilation or additional numerical experiment was run by this reviewer.
The original Rust `PinnedQ24ProjectionV1` implementation was also read directly.

## Decision

No remaining mandatory numerical or identity correction was found. The bridge
can proceed to its predeclared qualification. This decision does not assert
that an unexecuted qualification has passed, or that the full body is native.

- Every finite Float32 number in the admitted range is exactly represented by
  Float64; multiplication by 2^24 is exact at this range. `round_ties_even`
  therefore implements the declared nearest-even conversion without an
  intermediate rounding error. Signed half-way controls are appropriate.
- The original dense projection accumulates products in i128, rounds the whole
  dot product nearest-even, then adds the Q24 bias. The Python integer reference
  uses that same specified order, including negative values. All D coordinates
  are consumed; the bridge does not silently select a four-coordinate prefix.
- Both original finite-range guards and the original projected-output range
  guard remain active. The Float32 comparison tolerance is a qualification
  threshold for the prescribed examples, not a uniform D=1024 error theorem.
- The full cache input digest includes prior state, session, cursor, generation,
  numerical/source/checkpoint pins, row and exact original input bit patterns.
  Output and final-state pins remain in the frame commitment, outside that
  causal-input digest, so divergent output cannot evade a cache identity clash.
- The public driver constructor decodes and checks raw artifacts again. Caller
  expected pins and context are required; these commitments are not an owner
  authorization or a proof that a remote model execution was honest.
- The code calls the existing native projection, immutable cache, shared owner,
  CellHead and SharedStem buffer types. The two CellHeads are declared numeric
  echo/negate fixtures with value=0 and uncertainty=1, not learned policies.

## Required correction tracked

The initial producer assigned `fresh_body_forward_events` and `session_work`
only after a successful suffix. An exception after real prefix/prepare work
could therefore leave a misleading zero count. This was reported before the
new body run. The reviewed correction saves `session_v2.WORK` in `finally`,
inspects the live session ledger when available, reports inspection failure as
unknown rather than zero, and distinguishes a constructor that did not return.
No additional experiment was needed to inspect this control-flow correction.

## Reviewed source identities

Paths below are relative to `tools/hcsn/editing_continuation_20261228/native_bridge/`.

| File | SHA256 |
| --- | --- |
| rust/wire.rs | 3be00976432c0ee576d293a2252ba6a5f7e5035a0b00cc0ff6f9953fb698f728 |
| rust/lib.rs | b0ade5263e79ec2ac0b171a16bd7d6c5bb311dd82211db6932a4d34e92ad233e |
| rust/consumer.rs | 74f953b470dbaa4d278cd063aef3f2edb22f257865ba5bd533af25b1e9d4d9e5 |
| rust/qualify.rs | 94f8bd10d58c443b1c4dd9b7bc3d0fe07856314956f09c7e899f8d1700f7976b |
| produce.py | fc22e69820857caf3d73ef07c13fe67e421711fb943d56256fe88f09f91183cb |
| PROTOCOL.json | 898e2b2536e719e4206ba68a8508e509175b7983da6fcf681ceae5733c5b6c85 |

## Saved-evidence post-execution review

The implementer subsequently supplied the single prescribed fresh tiny producer
and native qualification. `review_saved_math.py` independently recomputed the
complete signed-integer projection from the original Float32 wire bits for all
16 saved rows, including both heads and both widths. It did not import Torch,
execute a model, load a native binary, or rerun the qualification.

All **30 saved-data review checks passed**. Every dense Q24 result, echo and
negation agrees exactly with the saved actual native returns. Comparing those
returns against the separately saved actual Float32 ACT outputs reproduces
the maximum absolute discrepancy **4.172325134277344e-7**. Every expected
Float32 reference also matches its stored ACTUAL.npz row. The native report
contains 45 passing checks and 16 distinct successful projection rows.

All 173 recorded native source identities agree before and after execution;
172 are independently equal to the corresponding local files. The remaining
generated capsule Cargo.toml is deliberately excluded from the local comparison:
it is not the production workspace manifest. All producer source identities
also match. The saved producer ledger records seven new tiny body event steps,
one checkpoint load and zero new large-body steps; the 0.1B case is saved-output
replay. This review confirms saved evidence consistency, not remote attestation.

The replayed native report additionally records one encode, one projection and
one cache entry for each row, shared allocation between two CellHeads, and all
declared wrong-generation, revoked-access and stale-lease refusals. These flags
were checked against every retained row. Their control flow was statically
reviewed above; this post-review did not itself repeat those native operations.

Evidence identities:

- Native stdout: `082544957ad3707e6afe7b6a4581553c7a722be0cf70706bbffcfabb6a793ae7`.
- Execution record: `1922b819e84a8fb84843c8e059b9c20a4ebcfc4762c2691a2c7a75771a19bf30`.
- Independently recomputed details: [SAVED_MATH_REVIEW.json](SAVED_MATH_REVIEW.json).
