# Independent static review: terminal binary64 and STOP row space
Date: 2026-12-20, America/New_York.
Reviewer task: /root/neuron_resume20. Static mathematics and source reading only.

Reviewed the complete 5737-byte parent document Hepta_Terminal_Binary64_And_Stop_Rowspace_20261220_ZH.md and the original 4445-byte joint_deploy.py, SHA c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26. No rank, elimination, exponentials, head, model, optimizer, or parameter search was executed.

## Verdict
The numeric antisymmetry, exact three-exp-word condition, and ideal STOP row-space obstruction are correct under the document's stated finite binary64, separate basic operations, round-to-nearest ties-to-even assumptions. These are conditional theorems, not measurements of all floating-point control state or an exp error bound.

For p in [0,1], scaling by two is exact in standard binary64, including gradual-underflow values. RN(-y)=-RN(y) as a numerical value, so RN(1-2p)=-RN(2p-1). Signed-zero bit patterns need not be negatives. Sterbenz covers 2p in [1/2,2]; outside it the difference magnitude is at least 1/2. Thus either terminal is zero exactly when p=1/2.

Let d_minus=2-2^-52 and d_plus=2+2^-51. Then
1/d_minus-1/2 = 2^-54/(1-2^-53) > 2^-54,
1/2-1/d_plus = 2^-53/(1+2^-52) > 2^-55.
These are beyond the upper and lower half-probability rounding midpoints respectively. Monotonicity excludes every other representable positive d. Therefore RN(1/d)=1/2 iff d=2. The RN cell of d=2 is the closed interval [2-2^-53,2+2^-52], including both ties because 2 has even significand. Subtracting one and intersecting the binary64 grid leaves exactly {1-2^-53,1,1+2^-52}. No assumption of correctly rounded exp is used: e denotes its already produced word.

For the ideal model, H_S b=0 implies h_t dot b=0 whenever h_t is in the exact row space of H_S. A target requiring strict positive or negative logit at t then contradicts this equation. One exact row-space witness suffices; full rank49 is unnecessary. Submit strictness must follow the actual legal set and lower-index tie convention. A generic submit label alone is not always such a strictness requirement.

## Qualification boundary
Actual binary64 STOP requires the probability word1/2 and the separate Q comparisons. It does not imply ideal h dot b=0. The ideal row-space obstruction therefore diagnoses the conservative joint domain only. It does not certify all executable shared weights infeasible.

The frozen50 readback should still save both terminals and check their observed numeric/bitwise relations. Its profile captures declared runtime identities and fegetround; this static theorem must not be cited as proof that all hardware controls, candidate-dot underflow premises, or a global sigmoid error bound have been measured. No proposed rank or row-space audit was executed here.
