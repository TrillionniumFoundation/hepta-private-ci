# Exact lower bound for the frozen Q147 edit

This concerns the 651 already frozen affine action-margin constraints, with
the compiled B49 head held fixed. It does not replace the native policy guard.
The reference is the historical derived `d64fe724...` Q head, whose 147 Q words
also occur unchanged in the fixed B49 input. This is not the recovered original
trained `608e4f54...` checkpoint, and it is not joint optimization of Belief and Q.

Let `d` be the 147 exact differences between serialized F64 candidate words and
reference words, using row-major `[48 weights, bias]` for each of three Q actions.
The fixed affine class is

\[
 A d\le b,\quad \lVert d\rVert_\infty\le M=16,
 \quad\lVert d\rVert_1\le128.
\]

Here `b` uses the original final margin `delta=2^-20`. The producer solved with
an internal `2*delta` margin; that stricter system is not presumed feasible after
F64 serialization. All coefficient words and all dot products are interpreted
as exact rationals for this certificate.

For any vector `y>=0`, put `s=A^T y`. Since `Ad<=b`,

\[
 \lVert d\rVert_1\ge -b^T y+
 \inf_{|x_j|\le M}\sum_j(|x_j|+s_jx_j)
 =-b^Ty-M\sum_j\max(0,|s_j|-1)=L(y).
\]

The coordinate infimum is zero when `|s_j|<=1`, and
`-M(|s_j|-1)` otherwise. Consequently no approximate dual-feasibility assumption
is needed. The exact residual penalty accounts for every violation of the usual
dual infinity-norm constraint. Dropping the L1 cap in the infimum only enlarges
the domain and leaves this a valid lower bound for the original capped problem.
The zero witness certifies zero, so a displayed lower bound may take `max(0,L)`.

An exactly feasible serialized candidate gives an upper bound
`U=sum_j abs(d_j)` on the infimum. The rational difference `U-L>=0` bounds its
suboptimality in this sufficient affine class. It does not establish minimum
L0 support or minimum modification among all native sigmoid/neural policies.

## Optional exact scalar improvement, fixed before proposing a witness

For one proposed nonnegative `y`, define `q=-b^Ty`, `a_j=|(A^Ty)_j|`. Then

\[
 L(\alpha y)=\alpha q-M\sum_j\max(0,\alpha a_j-1),\qquad\alpha\ge0.
\]

This is a continuous concave piecewise-linear function. Its finite breakpoints
are `1/a_j` for nonzero `a_j`. The exactly feasible candidate proves
`L(alpha*y)<=U` for all `alpha>=0`, so the final unbounded segment cannot have
positive slope. A maximum is attained at zero or a finite breakpoint (or along
a constant final segment). We evaluate exactly the predeclared set
`{0,1} union {1/a_j:a_j!=0}`, with ties choosing the smaller alpha. This is a
finite rational evaluation of one witness ray, not a second optimizer call and
not a new candidate fit. Both the raw witness bound and the selected bound are
retained.

## Scientific boundary

The proof assumes only the stated frozen finite affine system, exact dyadic
input words, and the box bound. It says nothing about unseen states, a different
environment law, root-only versus all-state preservation, the clipped Q32 NDU
objective, market utility, production admission, or unrestricted neural edits.
The actual native behavior of this existing candidate was qualified elsewhere;
this study performs no model forward or native evaluation.
