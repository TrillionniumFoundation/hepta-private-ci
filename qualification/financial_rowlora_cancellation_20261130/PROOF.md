# A zero materialized RowLoRA delta need not preserve the two-linear floating computation

## Verified scope

This is a manufactured exact-arithmetic certificate for declared binary32 round-to-nearest, ties-to-even operations. No actual model weights, reachable dataset activation, Torch invocation, GPU kernel, or production edit is involved. The source attachment independently authenticates the original adapter's two-linear forward and materialized-weight norm paths.

The actual source file is 11,087 bytes with SHA256 64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d. Its selected first scorer profile permits rank 2 on rows 0,1,2,3. The adapter computes an inner linear with A, an outer linear with B, then adds those outputs at selected base rows. Its norm path instead materializes B@A into the base weight before converting the completed weight to double precision.

This difference is enough to invalidate a general implication from zero materialized effective-weight distance to unchanged two-linear floating outputs. It does not establish that an observed original activation has the manufactured values or that a particular ROCm kernel implements this exact scalar reduction contract.

## Exact construction

Set s=2^32. In the first two input coordinates use
\[
A=\begin{pmatrix}s&s\\3s&3s\end{pmatrix},\quad
B=\begin{pmatrix}3&-1\end{pmatrix},\quad
x=\begin{pmatrix}1\\2^{-24}\end{pmatrix}.
\]
The real product BA is zero in both columns. The products 3s and -3s are individually exact binary32 values, so the materialized binary32 product is also exactly +0 in both columns.

The first inner exact sum is s+256. The binary32 spacing at s is 512. This is the midpoint between s and s+512, and the lower significand is even; hence the stored first hidden value is s.

The second exact sum is 3s+768. The spacing near 3s is 1024, with distances 768 to the lower neighbor and 256 to the upper. Its stored value is 3s+1024. Consequently,
\[
\operatorname{RN}_{32}\bigl(3s-(3s+1024)\bigr)=-1024,
\]
whereas the forward using the materialized zero delta is zero. All products and sums used in this counterexample are finite. Its nonzero products are exactly representable; the decisive rounding occurs at the stored first-linear outputs.

The word certificate is:

| Item | Binary32 word | Exact value |
|---|---|---:|
| s | 4f800000 | 4294967296 |
| 3s | 50400000 | 12884901888 |
| stored hidden 1 | 4f800000 | 4294967296 |
| stored hidden 2 | 50400001 | 12884902912 |
| two-linear increment | c4800000 | -1024 |
| both materialized delta columns | 00000000 | 0 |

The certificate also pads A to 2-by-768, x to length 768, and B to 4-by-2 with zeros in the three other selected rows. The 3,072-word materialized delta is zero; the selected first output is -1024. It checks nearest-neighbor distances independently of the generic Fraction-to-binary32 routine and retains six normal/subnormal/tie boundary controls.

## A nonzero frozen base avoids the zero-norm rejection

The original norm function rejects a zero pretrained norm. Therefore the full manufactured source-contract example must not use an all-zero base.

Choose a frozen 768-by-768 base with one weight equal to 1 at output row 0, input coordinate 2, and all other weights and biases zero. The manufactured input has coordinate 2 equal to zero. The base's output on this input is zero, while its squared Frobenius norm is 1.

Adding the all-zero materialized adapter product preserves this base exactly. The original effective-weight delta-squared numerator is therefore zero and its denominator is positive. Its layer relative norm is zero. Other adapter layers can remain unchanged with positive base norms, so the global norm is also zero. Meanwhile the separate two-linear selected-row increment remains -1024.

This is a derived source-contract example, not a call to the actual norm method or an evaluation of the loaded checkpoint. The old mathematical certificate is preserved; the additional source-binding record states the positive-base extension explicitly.

## What the norm report proves

The report faithfully measures the difference between its two materialized floating effective weights. Converting those completed weights to double precision does not recover a hidden intermediate rounding path. The counterexample does not show a bug in the arithmetic of that measured norm; it shows that the measured object does not by itself bound the deployed two-linear computation.

A materialized effective-weight distance can be useful as one component of an admission contract. It cannot alone imply an arbitrary-small forward change for unrestricted factor scales. The same warning applies to a fixed-point export derived only from the already-cancelled effective delta.

## A supplemental path bound

For a specified scalar dot implementation with no overflow or underflow and binary32 unit roundoff u=2^-24, a conservative relative-error bound may use gamma_(2n)=2nu/(1-2nu) for an n-term multiply/add reduction. Under that contract,
\[
|\operatorname{fl}(B\operatorname{fl}(Ax))-BAx|
\le [\gamma_{2n}+\gamma_{2r}+\gamma_{2n}\gamma_{2r}]
\,|B|\,|A|\,|x|.
\]
Here n is the input width and r the adapter rank. This follows by bounding the inner error, propagating it through |B|, and then bounding the outer reduction. A norm consequence is obtained using ||B||_F ||A||_F ||x||_2.

If the comparison target is the separately materialized floating product rather than the exact BA, its own product-rounding error must be added. Comparing a new factor pair to a nonzero old factor pair requires both paths' error bounds; the final base-output addition must also be included. Overflow, underflow, FTZ, non-nearest rounding, or a different library reduction contract requires an appropriate different bound rather than silently reusing this one.

The path matrix |B||A| detects cancellation that BA hides. For this construction its nonzero row is [6s,6s] despite BA=0. A predeclared cap on an appropriate path norm or factor-product norm can limit this failure mode, but no new threshold or production rule is installed by this note.

## Implications for weight-space programming

A weight-edit verifier should distinguish actual stored factors, the materialized effective matrix, the specified forward arithmetic, and observed model behavior. Canonical re-factorization can reduce cancelling factors but itself changes the floating execution and must be validated as a new candidate.

Exact synthetic certificates help identify a missing assumption. Actual source-bound forward evaluation remains necessary, and validation on a finite set does not become a uniform guarantee merely because a materialized norm gate also passed. This note asserts no improvement in model quality and no impossibility of a valid repair.
