# Native HIA edit-budget consumption

Frozen on 2026-12-29, America/New_York. This file describes the authored
experiment; execution results belong in the subsequently retained receipts.

## Exact task

The HIA function consumes one absolute Q24 weight delta from an unsigned Q48
squared-norm budget. Its ABI is (remaining:u64, delta:u32) -> u64. It widens
delta to u64, multiplies in u64, and subtracts with checked arithmetic.
Insufficient remaining budget aborts rather than wrapping into a larger budget.

For 0 <= d <= 2^32-1, d^2 <= (2^32-1)^2 < 2^64. Consequently the u64 wrapping
multiply equals the mathematical square on this input type. The checked
subtraction returns r-d^2 exactly when d^2 <= r and aborts otherwise.

Starting with a squared budget B in [0,2^64-1], repeatedly feeding each returned
remaining value into the next call succeeds exactly when every prefix sum of
nonnegative delta squares is at most B. This is equivalent to the final sum
being at most B. Induction gives remaining = B - sum(delta_i^2).

This profile requires each absolute delta to fit u32 and the squared budget to
fit u64. The existing Rust owner retains its wider u128 implementation. This
experiment does not replace the owner guard, compute signed deltas, authenticate
a source model, solve ridge, or make a production adoption decision.

## Source-bound numeric integration

The six deltas come from the real, already executed Rust probe at
3d8ce02eb958e388e4b8662e5f8917c68d1107f8:
research/decentralized_cell_20261228/results/rust_probe_v2.json
(blob 10e6bacdbd804fa2c47abd78ec9ad3142a2ec04e).

Its absolute deltas are
[887683, 6879546, 11495500, 13759092, 1775367, 10563432].
The squared budget is 18014398509481984. Their squared sum is 484313290792382,
and the expected remaining budget is 17530085218689602. All arithmetic used
to author the JSON workload is integer arithmetic, including values above
the exact integer range of IEEE-754 double precision.

The 47 cases include square-minus-one refusal, exact-square exhaustion,
square-plus-one acceptance, maximum u64 remaining, the six actual Rust deltas
with their successive remaining budgets, and the actual sequence under a
budget one unit smaller than its squared norm. CASE_INDEX.json preserves
the origin of every case.

## Independent checks

Use the discovered installed HIA Core v8 and direct Linux x86-64 backend.
Retain the source, workload, objective and incomplete external-cost policy as
immutable HIA artifacts. Import the source and check Core admission. Emit a
shared image, preserving both the original object and final ELF.

Request independent scalar supplied-ELF lowering refinement against the exact
emitted bytes. The installed profile allows widening wrapping casts,
u64 wrapping multiply and checked unsigned subtraction. Its all-input claim
is within its independent Core/x86/ELF models, with the recorded ABI, loader,
stack, checker and solver assumptions. It is not a kernel-checked proof of
the complete hardware ISA or the entire HIA language.

Then execute the frozen workload against those exact bytes. The universal
Core-to-image relation and the finite native observations are distinct evidence.
A deliberate checked-to-wrapping-subtraction source mutation is a proposed
negative control for Core behavioral equivalence; any rejection or unsupported
result must be retained under its actual status.

## Cost and publication

The objective permits an unchanged artifact for functional qualification.
A same-image baseline, if admitted, is only an execution reference. It cannot
establish speedup. External model/discovery costs are unknown in the retained
cost policy and are not silently zero. No production slot adoption is requested.
