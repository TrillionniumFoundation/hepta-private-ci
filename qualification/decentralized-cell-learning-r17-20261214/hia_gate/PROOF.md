# Exact u64 gate proof

## Proposition and encoded domain

Let B=2^64. Each of the six inputs is an unsigned 64-bit integer. Interpret the two norms as U_a=B*a_hi+a_lo and U_b=B*b_hi+b_lo. This interpretation covers every unsigned 128-bit norm, even though the inherited fixed ridge profile has a smaller norm bound.

For 1<=m<=2^28 and 1<=h<=128, the kernel returns true exactly when

    2*h*(U_a+U_b) < 256*m^2.

For every other u64 m or h it returns false. This is a mathematical statement about the algorithm and its listed Core control-flow graph. The finite oracle and execution checks are separate evidence.

## Strict threshold equivalence

Set z=256*m^2 and S=U_a+U_b, both mathematical nonnegative integers. In the admitted domain, z>=256 and z<=2^64 and 2h is positive. Integrality gives

    2h*S < z
    iff 2h*S <= z-1
    iff S <= floor((z-1)/(2h)) = T.

The use of z-1 is essential: it rejects equality without an epsilon.

Since h>=1, T<=floor((2^64-1)/2)=2^63-1. If either norm high limb is nonzero, that norm is at least 2^64, so S>T. Rejecting nonzero high limbs is therefore necessary for acceptance and loses no successful mathematical input. This conclusion does not assume that the norms themselves initially fit u64.

When both high limbs are zero, S=a_lo+b_lo. For nonnegative limbs,

    S<=T iff a_lo<=T and b_lo<=T-a_lo.

The second subtraction is evaluated only after a_lo<=T. No potentially overflowing sum of low limbs is ever computed.

## Exact bounded construction of z-1

For m=2^28, z=2^64 is not a u64. The cap branch returns the exactly representable z-1=u64MAX without computing z.

For 1<=m<2^28, m^2<2^56, so both the checked multiplication and the shift by eight fit u64. The shift count eight is in [0,64); the independent product bound also proves that the shift discards no bits. This matters because the retained HIA language specifies that int.shl.checked checks the shift count and otherwise shifts within the fixed word. The result is at least 256, so subtracting one cannot underflow.

The denominator 2h belongs to [2,256]. Its checked multiplication cannot overflow and its divisor cannot be zero. Unsigned division returns the exact floor T. After a_lo<=T, T-a_lo is in [0,T], so the final checked subtraction cannot underflow.

## Totality of the actual Core

The generated primitive-v1 Core has one function, six u64 parameters, one bool return, seven blocks and thirty operations. Its control-flow graph is acyclic:

- entry uses constants, comparisons and Boolean operations only. All out-of-domain inputs and nonzero high limbs go directly to refuse.
- cap_check distinguishes the maximal m before any square or shift.
- cap_value contains only the u64MAX literal.
- small_value has the bounded square, shift and subtraction proved above.
- threshold computes a nonzero denominator and division, then branches on a_lo<=T.
- last_check performs the now-safe subtraction and final comparison.
- refuse returns false.

Edges pass every required value explicitly; no value from an untaken predecessor is assumed. The two arithmetic branches join with a mathematically identical z-1 value. No loop, memory access, external call, wrapping arithmetic instruction or floating operation appears. The declared trap effect is required by the instruction grammar, even though the bounds prove that none of those arithmetic traps is reachable for a typed input.

This proof establishes totality and equivalence for the described Core model, subject to the independent mapping between that graph and the preserved JSON. The construction script independently interprets the actual JSON on the frozen 128-case finite workload. The installed HIA verifier and backend provide their own separately recorded evidence; neither a source hash nor this argument replaces their required receipts.

## Connection to the fixed readout certificate

For the inherited exact ridge state, let G be positive definite with G>=lambda*I, Q the fixed Q24 weight matrix, D=2^24 and R=D*T-G*Q the exact integer residual. For candidate a and competitor b, the exact decision margin perturbation satisfies

    |x^T G^-1 (R_a-R_b)| <= sqrt(h)*||R_a-R_b||/lambda,

where h=||x||^2. The triangle and two-norm inequalities give

    ||R_a-R_b||^2 <= (sqrt(U_a)+sqrt(U_b))^2 <= 2*(U_a+U_b),

with U_j=||R_j||^2. Hence a positive integer candidate logit gap m is certified when lambda^2*m^2>2h*(U_a+U_b). With lambda=16 this is precisely the kernel predicate. Native logits in [-8D,8D] imply every positive pair gap m<=16D=2^28. The fixed binary augmented query has h<=128.

This sufficient gate can refuse a pair accepted by the exact residual-difference rule. It does not become a necessary condition for correct actions. Here equivalence is only to the strict two-norm inequality, not to every earlier certificate.

m must retain the candidate-minus-competitor orientation: callers must not replace it with abs(gap). A negative signed gap is rejected before conversion; ordinary modulo conversion of a native-range negative gap would also exceed the permitted cap, but that is not an authorization to skip caller validation. Zero gap and zero query norm are intentionally refused by this kernel. Correct first-index ties and zero-RHS overrides require their own authenticated caller rules.

## Trust boundary that remains open

Norms supplied by different cells must be recomputed or independently authenticated against the same G/T/Q, feature/action order, lambda, denominator and snapshot. Passing these six scalar inputs through this kernel cannot establish their provenance. The fixed-panel check binds preserved norms and logits by SHA and compares the same 6,656 pairs; it is not a protocol for untrusted distributed cells.

The retained HIA direct backend supports the needed multiplication, division and shift instructions. Its narrower independent supplied-ELF refinement profile does not list those operations. If that check reports unsupported, emission, same-implementation encoding checks and finite native cases remain distinct observations; they do not constitute all-input machine refinement. Full ISA, checker and solver soundness, caller/loader assumptions and side channels remain outside this proof.

