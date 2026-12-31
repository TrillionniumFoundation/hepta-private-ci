# Strict entry and finite readout preservation

## Scope and connection to the frozen experiment

This note concerns the small, saved-coefficient residual-readout problem used by the frozen R10 TRAIN protocol. It does not change that protocol, its seven models, its three ridge values, its anchors, its input split, or its acceptance tests. The entry method in that frozen experiment remains one least-squares proposal per horizon followed by exact checks.

The source inspected here is `r10/primal_barrier_v10.py`, SHA256 `25d66ea55425d5e60e29c5ef23b090bc7e4a139eee15d2abdb5d34305cc29894`. The protocol is `R10_TRAIN_PROTOCOL_FREEZE_V1.json`, SHA256 `2d67b8522662da3c87b84bffd913bc4a5c5cc89c64f0029ff6290ba2cd0f054c`. All statements below refer to the actual saved finite coefficients, interpreted exactly as dyadic rationals. No statistical generalization or runtime arithmetic equivalence is assumed.

## 1. A strictly improving feasible ray

For groups \(g=1,\ldots,m\), let \(G_g\) be a finite symmetric matrix and \(c_g\) a finite vector. Define

\[
q_g(w)=w^\top G_gw-2c_g^\top w,\qquad
F_\lambda(w)=\frac1m\sum_gq_g(w)+\lambda\|w\|_2^2.
\]

A group is an identity group only when every entry of \(G_g\) and \(c_g\) is exactly zero. Let \(A\) contain all other groups. Identity groups remain in the objective average and in the final verification.

Suppose \(A\) is nonempty and a nonzero finite direction \(v\) satisfies

\[
b_g=c_g^\top v>0\quad(g\in A).
\]

Write \(a_g=v^\top G_gv\), \(\bar b=m^{-1}\sum_gb_g>0\), and \(h_1=m^{-1}\sum_ga_g+\|v\|_2^2\). Set

\[
B=\min\left(
\{1\}\cup\left\{\frac{b_g}{a_g}:g\in A,\ a_g>0\right\}
\cup\left\{\frac{\bar b}{h_1}:h_1>0\right\}
\right).
\]

Here the last set is empty when \(h_1\le0\). Every included quantity is positive. For any \(0<\alpha\le B/2\),

\[
q_g(\alpha v)\le-\frac32\alpha b_g<0\quad(g\in A),
\qquad
F_1(\alpha v)\le-\frac32\alpha\bar b<0.
\]

Indeed, if \(a_g>0\), then \(\alpha a_g\le b_g/2\), so
\(q_g(\alpha v)=\alpha(\alpha a_g-2b_g)\le-3\alpha b_g/2\).
If \(a_g\le0\), the stronger bound \(q_g(\alpha v)\le-2\alpha b_g\) holds.
The identical argument with \(h_1,\bar b\) gives the objective bound. Finally,

\[
F_\lambda(\alpha v)=F_1(\alpha v)-(1-\lambda)\alpha^2\|v\|_2^2<0
\quad\text{for }0<\lambda\le1.
\]

Thus one verified direction gives a strict entry point for all three frozen ridge values \(10^{-4},10^{-2},1\). This sufficient result needs symmetry but does not need positive semidefiniteness of the saved matrices.

If all groups are identities, \(F_\lambda(w)=\lambda\|w\|^2\), and zero is its unique global minimizer for every positive ridge. This conclusion applies to that exact algebraic case.

### Dyadic selection and finite storage

Let \(\beta\) be the largest power of two not exceeding \(B\), and choose \(\alpha=\beta/2\). Then \(B/4<\alpha\le B/2\), which proves the preceding margins in exact arithmetic.

A finite binary64 implementation also has exponent and underflow limits. Multiplying a representable direction by a power of two can lose subnormal components or produce all zeros. Consequently, the proof is applied to the actual stored output only after recomputing every \(q_g\) and \(F_1\) exactly from those output coordinates. A failed exponent or actual-output check establishes failure of this entry attempt. It does not establish infeasibility of the underlying problem; zero already satisfies all constraints \(q_g\le0\).

## 2. Least squares is an entry proposal, not a completeness result

A positive direction may exist even when the least-squares proposal for \(Cv=\mathbf1\) has a negative group product. The following exact example makes this distinction explicit:

\[
C=\begin{pmatrix}1&0\\-3&1\\0&2\end{pmatrix},\qquad
G_1=G_2=G_3=I_2.
\]

The least-squares solution is

\[
v_{\rm LS}=\frac1{41}(-1,24)^\top,\qquad
Cv_{\rm LS}=\frac1{41}(-1,27,48)^\top.
\]

It is the unique least-squares solution because \(C^\top C=\begin{pmatrix}10&-3\\-3&5\end{pmatrix}\) has determinant \(41>0\), and \(C^\top C v_{\rm LS}=C^\top\mathbf1=(-2,3)^\top\). Its first group fails the required strict positivity.

Nevertheless, \(v=(1,4)^\top\) gives \(Cv=(1,1,8)^\top>0\). Taking \(\alpha=1/64\) gives \(w=(1/64,1/16)^\top\) and

\[
(q_1(w),q_2(w),q_3(w))
=\frac1{4096}(-111,-111,-1007),\qquad
F_1(w)=-\frac{589}{6144}<0.
\]

The accompanying Python file checks these equalities using rational arithmetic. It is a synthetic mathematical example, with no model forward passes, TRAIN data, CAL data, or performance claim.

## 3. A complete geometric condition for a positive direction

Assume the nonidentity index set \(A\) is nonempty; the all-identity case is handled in Section 1. Let its cross vectors be the rows of \(C\). Exactly one of the following holds:

1. There is a vector \(v\) with \(Cv>0\) componentwise.
2. There are weights \(y_g\ge0\), \(\sum_gy_g=1\), with \(\sum_gy_gc_g=0\).

To prove this, consider the compact convex hull \(K=\operatorname{conv}\{c_g:g\in A\}\). If \(0\in K\), its convex-combination weights give the second condition, and \(0=\sum_gy_gc_g^\top v\) rules out the first. If \(0\notin K\), let \(z\) minimize \(\|z\|_2^2\) on \(K\). Then \(z\ne0\). For every \(c_g\), the segment \(z+t(c_g-z)\) stays in \(K\). Minimality at \(t=0\) implies \(z^\top(c_g-z)\ge0\), so \(c_g^\top z\ge\|z\|^2>0\). The vector \(v=z\) gives the first condition.

When every nonidentity \(G_g\) is positive semidefinite, this is also a complete condition for simultaneous strict quadratic feasibility: if \(q_g(w)<0\), then \(2c_g^\top w>w^\top G_gw\ge0\), giving \(Cw>0\); the reverse direction follows from Section 1. Without established positive semidefiniteness, only the sufficient positive-direction result is used. An exact zero convex combination then rules out positive linear entry, not every possible quadratic entry.

A bounded proposal problem is

\[
t_*=\max_{\|v\|_\infty\le1}\min_{g\in A}c_g^\top v.
\]

The compact domain makes the maximum attainable. It has \(t_*>0\) precisely when a positive direction exists. Any proposed \(v\) can be checked directly by exact products. For any proposed simplex weights \(y\), the elementary upper bound

\[
\min_gc_g^\top v
\le \sum_gy_gc_g^\top v
\le \left\|\sum_gy_gc_g\right\|_1
\]

holds throughout the unit cube. An exactly zero weighted cross vector therefore supplies a finite obstruction to positive linear entry. An approximately zero numerical vector does not.

These observations describe a possible independently frozen successor entry method. The current R10 run is not retroactively changed or relabeled by this proposal.

## 4. Exact effect of changing stored weight coordinates

Let \(w\) be a stored native solution and \(\widehat w=w+\delta\) the actual binary32 coordinate conversion, both interpreted exactly. For each symmetric saved \(G_g\),

\[
q_g(\widehat w)-q_g(w)
=2\delta^\top(G_gw-c_g)+\delta^\top G_g\delta.
\]

Hence the explicit componentwise upper bound is

\[
q_g(\widehat w)\le q_g(w)
+2\sum_i|\delta_i|\,|(G_gw-c_g)_i|
+\sum_{i,j}|(G_g)_{ij}|\,|\delta_i|\,|\delta_j|.
\]

All terms can be evaluated from the two actual stored vectors. If the right-hand side is nonpositive, coordinate conversion preserves that saved constraint. Direct exact evaluation of \(q_g(\widehat w)\) is sharper and remains decisive when this sufficient bound is inconclusive. This bound concerns coefficient conversion; it does not include errors in forming the moments or evaluating the neural, projection, and clipping paths.

For reference, exact clipping onto \([0,1]^n\) cannot increase squared distance to a target in that cube. If a later numerical operation produces a coordinate perturbation \(e\), its squared-loss change is exactly \(2e^\top(p-y)+\|e\|^2\), where \(p\) is the clipped prediction. The actual path must supply or verify its error bounds. A generic coordinate-rounding bound cannot replace measurement of an entire inference pipeline.

## 5. The anchor and the two required baselines

For one fixed group and horizon, write \(L_A,L_O,L_R,L_W\) for the actual finite squared losses of the anchor, original model, R4 baseline, and candidate.

If \(L_A\le\min(L_O,L_R)\) and \(L_W\le L_A\), then \(L_W\le\min(L_O,L_R)\). When the anchor itself exceeds one baseline, the necessary improvement is more specific:

\[
L_W-L_A\le-\Delta_A,\qquad
\Delta_A=L_A-\min(L_O,L_R).
\]

The displayed loss comparison uses a strict zero-tolerance criterion. For the actual MSE gate allowing \(\varepsilon=10^{-12}\), and with every loss expressed in the same MSE normalization, the corresponding condition is \(L_W-L_A\le-\Delta_A+\varepsilon\). If sums of squared errors are used instead, the allowance is \(N\varepsilon\), where \(N\) is the shared coordinate count.

Merely improving the anchor may be insufficient. The frozen experiment therefore checks the original and R4 baselines directly on each actual binary32 prediction path, while reporting anchor-relative progress separately. It also keeps the unchanged models whose anchors fail; it does not replace or remove them.

## What this establishes

The results give an exact sufficient entry condition, a quantitative descent margin shared across the three frozen ridges, an explicit failure example for the least-squares proposal, a complete geometric alternative for positive linear entry, and a finite coordinate-conversion bound. They distinguish three separate questions: whether a useful direction exists, whether the implemented entry proposal finds it, and whether the resulting actual inference outputs pass the original acceptance tests. Cross-source and cross-category improvement still requires the corresponding independent empirical observations.
