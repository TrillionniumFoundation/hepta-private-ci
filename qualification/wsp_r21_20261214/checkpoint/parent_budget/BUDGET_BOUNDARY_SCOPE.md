# Exact WSP budget versus the trainer's floating boundary

The geometry counts in this experiment apply to the additional **exact rational budget admission family** frozen by this WSP protocol. They are not claimed for every candidate accepted by the trainer's floating-only boundary comparison.

## Frozen evidence

LOCK.json was fixed before the experiment (SHA256 9a6f4cbbf374577e73db9dd58465d17bd93ba9b7f2d6deac5c705b2ad5cf29e1). Its serialization field explicitly requires an exact rational-dyadic squared-norm check against layer 1/200 and global 1/400 limits and rejection of rounding escape. Its radius_squared field uses those same exact fractions.

In the unchanged solve.py, profile_pass uses integer inequalities:

- Each layer: 40000 × N ≤ D.
- Global: 160000 × ΣN ≤ ΣD.

N and D represent exact squared norms of the complete merged F32 differences and configured-parent F32 references, scaled by 2^298. A separate pinned Torch process checks the actual trainer norm_report and checks agreement of output words and every exact n/d. All four observed candidates passed both systems.

## Boundary distinction

The actual trainer computes norms through F64 summation, division and square root, then compares against Python floating values .005 and .0025. Those values and intermediate results have representation/rounding error. The trainer's acceptance boundary may therefore differ slightly from the exact rational 1/200 and 1/400 boundary.

No proof that the entire floating-only trainer acceptance set lies inside the exact geometry ball was implemented. No outward budget inflation for that set was derived. Actual candidates being comfortably inside both limits does not establish equality of the two sets.

The upper counts 30/834 for real-affine arithmetic and 32/834 under the stated CPU FP32 assumptions are restricted to candidates admitted by the protocol's additional exact checks, with fixed source H, fixed B3 and all other bytes, and only A3 editable. The underlying wrong-label impossibility counts are respectively 804/804 and 802/804. Do not extend those statements to all trainer-only floating boundary candidates, other parameter slices, other forward implementations, or economic outcomes.

## Status

This is a scope clarification only. LOCK.json, the five frozen implementation files, actual_result.json, the source and candidate parameter files, and all measured counts remain unchanged. There was no new numerical run, threshold tuning, or candidate selection.
