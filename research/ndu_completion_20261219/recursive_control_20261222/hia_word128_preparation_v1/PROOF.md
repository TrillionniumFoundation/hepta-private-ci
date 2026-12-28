# Bounded word arithmetic for the Riccati HIA port

## Scope and representation

The qualified Rust profile uses u128 intermediates. Existing 64-bit HIA actor results do not establish that arithmetic. This reference provides a possible implementation using only bounded integer operations; no HIA compilation, execution or timing is claimed here.

Let B=2^16 and represent A=sum_{i=0}^7 a_i B^i with eight little-endian integer limbs, 0<=a_i<B. Each public operation validates length and range. Addition and multiplication reject unsigned 128-bit overflow. Division requires 0<D<2^90, sufficient for this Riccati profile.

The reference's Number operations are exact: all integer intermediates are below 2^35, inside binary64's exact integer range. BigInt is used only for independent test conversion and expected results.

## Addition, comparison and subtraction

An addition column a_i+b_i+carry is at most 2B-1, with carry in {0,1}. Store its low base-B digit and propagate its quotient by B; reject a final carry. The column invariant gives the exact sum when representable.

Compare highest unequal limbs to compare unsigned words. Internal subtraction requires A>=B. Each signed difference a_i-b_i-borrow is in [-B,B-1]; adding B on borrow yields a valid limb, and final borrow is zero.

Division or reduction by the constant B can lower to shifts/masks on nonnegative values. A native shift that checks only its count still needs this value-range proof; it does not independently prove that high bits are preserved.

## Checked multiplication

Compute all sixteen convolution columns:
\[
t_k=c_k+\sum_{i+j=k}a_i b_j,\quad
z_k=t_k\bmod B,\quad c_{k+1}=\lfloor t_k/B\rfloor.
\]
At most eight products contribute. Starting from c_0=0, the induction hypothesis c_k<=8(B-1) gives
\[
t_k\le8(B-1)^2+8(B-1)=8B(B-1)<2^{35},
\]
and c_{k+1}<=8(B-1), completing the induction. Every primitive product, sum and carry fits signed 64-bit arithmetic.

The convolution invariant identifies emitted low digits and carry with the exact polynomial product. After sixteen columns the complete product is represented. It is below B^16, so no further carry is needed. It fits eight limbs exactly when the high eight limbs vanish. Checking them rejects overflow; returning only the low half would be incorrect.

## Restricted long division and ceiling

Process N's 128 bits from highest to lowest. Before a step maintain 0<=R<D. Append the next bit b to form X=2R+b<2D<2^91. Therefore its eight-limb shift does not overflow. If X>=D, subtract D and append quotient bit one; otherwise append zero.

For processed numerator prefix P and quotient prefix q, the invariant is
\[
P=qD+R,\qquad0\le R<D.
\]
Appending b gives 2P+b=(2q)D+(2R+b). The comparison/subtraction restores the invariant with precisely the next quotient bit. After 128 steps, q=floor(N/D) and R=N mod D.

Each shift column is below 2^17. Subtraction uses the already proved bounds. Distinct quotient bits are set only once, so each quotient limb remains below B.

The outward upper quotient is q if R=0 and checked q+1 otherwise. If D=1, R=0; if D>=2, the ceiling is at most 2^127. Thus valid division cannot overflow the increment, while the explicit guard remains.

This proves arithmetic correctness and bounds. It does not establish constant physical duration or a native backend's correctness.

## Required Riccati ranges

For S=2^48 and Q=2^32, the exponential argument numerator obeys U<=54Q<2^38. A Taylor term before multiplication is at most S; its product with U is below 2^86. For k<=40, the divisor k*2^38 is below 2^44. The rounded quotient is at most S, with inclusive endpoints preserved. The conservative tail product hi_40*U*42 is below 2^92 and its positive divisor 41*(42*2^38-U) is below 2^49, also inside the restricted division domain.

For the original uniform-law Mobius endpoint, mass M<=64, z<=4QM, and E_Q48<5S/2. Hence
\[
N=4E_{Q48}zQ<2^{124},\qquad
D=4SMQ+(E_{Q48}-S)z<2^{90}.
\]
The output magnitude is at most 4Q=2^34, including the exact -4 endpoint. Rejecting that inclusive endpoint would be a porting error.

The counted-law interface encloses its rational mean before using the endpoint arithmetic at mass one. Its original counts and mean-rounding remainder must remain intact; the limb primitive is not permission to replace a count law with a uniform-world mask.

## Verification and next native gate

The fixed reference checks 144 multiplication pairs, 144 additions, 120 divisions, 120 ceilings, ten invalid inputs and the observed column bound: 539 checks. Values include zero, one, limb boundaries, 32/48/64/90/124-bit boundaries and the largest unsigned 128-bit word. BigInt independently supplies products, sums, overflow decisions, quotient/remainder identities and ceilings.

Finite checks support the reference; the column and division invariants justify the algorithm. Native acceptance additionally needs the actual HIA type/operation semantics, bounded loops, ABI, memory ranges, input/output aliasing and emitted bytes. Mathematical integer equality does not automatically establish those properties.

The independent capability-source bundle aae225e997c57c82c0c3bd0e13cabb36f814bd3b identifies Core loops, checked 64-bit arithmetic and a borrowed-byte ABI as a possible route. Its old SafeCore profile is acyclic with limited operations/blocks and lacks division. The previous actor/K256 qualification cannot be reused to claim this new program proved.

A new HIA candidate must bind exact compiler/target source, preserve all guards and outward rounding, and state its own workload and qualification scope. Existing actor timings cannot be reported as a Riccati speed result. Physical resource cost and owner decision admission remain separate from these arithmetic checks.

## Reference guard revision

The first 535-check reference used Array.prototype.some for input validation. That skips absent array indices. A separate sparse-array addition returned eight NaNs instead of rejecting the input. The retained predecessor and counterexample record this failure. Version 2 checks every index from zero through seven and adds sparse, partially sparse, NaN and Infinity rejection cases. The 539-check regression passed; arithmetic formulas and domain bounds did not change. This host representation correction does not constitute a HIA execution result. Native byte-buffer admission must read and validate all eight words explicitly.
