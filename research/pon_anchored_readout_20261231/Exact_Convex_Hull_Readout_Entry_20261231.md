# Exact convex-hull entry for saved readout moments

Date: 2026-12-31.

The module exact_hull_entry_v1.py supplies a checked entry computation for the saved residual-readout problem. It returns a positive direction, an exact zero convex combination, or a budget-limited unresolved result. It makes no model, TRAIN, or CAL calls and changes no frozen R10 source.

The active-set geometry follows Wolfe's established minimum-norm method [1]. This implementation adds exact arithmetic, an independent result check, input binding, explicit resource outcomes, and a separately checked binary64 conversion. Finite termination of the unrestricted geometric procedure is not a promise that a fixed execution budget will suffice; the method has known exponential worst-case examples [2].

For \(q_g(w)=w^\top G_gw-2c_g^\top w\), pass the rows \(c_g^\top\) of every nonidentity group in original order. Only exact \(G_g=c_g=0\) identifies an identity group. Such groups remain in the original objective normalization and final verification. A zero cross vector with nonzero \(G_g\) must stay. Handle the all-identity case directly: positive ridge has unique optimum zero.

The geometric decision is \(Cv>0\). Ruling it out does not rule out every strict quadratic descent mechanism when a saved \(G_g\) is indefinite. The weak quadratic problem always contains zero.

## 1. Independent result condition

For \(K=\operatorname{conv}\{c_i\}_{i=1}^m\), verify
\[
y_i\ge0,\quad \sum_i y_i=1,\quad z=\sum_i y_ic_i,
\qquad c_i^\top z\ge\|z\|^2\quad(\text{every }i).
\]
For any \(x=\sum_i a_ic_i\in K\), the last inequality gives \(z^\top x\ge\|z\|^2\), hence
\[
\|x\|^2\ge\|z\|^2+\|x-z\|^2.
\]
Thus \(z\) is the unique minimum-norm point. If \(z\ne0\), it is a common positive direction. If \(z=0\), its exact nonnegative weights rule out \(Cv>0\), since otherwise \(0=\sum_i y_ic_i^\top v>0\).

The independent checker reconstructs this combination and checks every inequality; it does not reuse the active-set linear solve.

## 2. Active support and exact affine solve

The support \(S\) is affinely independent. Its current point is the minimum-norm point of its affine span and has positive barycentric weights. A single input vertex establishes the initial condition. The implementation chooses a minimum-norm vertex and breaks ties by original index.

With \(Q_S=(c_i^\top c_j)_{i,j\in S}\), affine weights solve
\[
\begin{pmatrix}Q_S&\mathbf1\\\mathbf1^\top&0\end{pmatrix}
\begin{pmatrix}a\\t\end{pmatrix}
=\begin{pmatrix}0\\1\end{pmatrix}.
\]
The matrix is nonsingular. A homogeneous solution has \(\mathbf1^\top u=0\) and
\(0=u^\top Q_Su=\|\sum_i u_ic_i\|^2\). Affine independence gives \(u=0\), then \(t=0\).
The complete input can be rank deficient; this calculation adds no ridge.

For a current affine minimum \(z\), every \(x\) in that affine span has \(z^\top x=\|z\|^2\).
An input with \(c_j^\top z<\|z\|^2\) therefore lies outside the span. Insert a most violating point, with an index tie rule; the enlarged support stays affinely independent.

If its affine weights are nonnegative, remove exact zero weights. Otherwise move from current weights \(y\) toward affine weights \(a\) to the first face:
\[
\theta=\min_{i:a_i<0}\frac{y_i}{y_i-a_i},\qquad
y'=(1-\theta)y+\theta a.
\]
Delete all exact zero weights, then recompute on the smaller support.

## 3. Strict descent and finite unrestricted termination

The inserted point receives a positive coefficient in the new affine minimum. To see this, write its displacement from the old point as \(c_j-z=d+n\), with \(d\) in the old direction space and \(n\) perpendicular to it. Here \(n\ne0\), \(z\perp d\), and
\(z^\top n=z^\top(c_j-z)<0\).
The coefficient along the new perpendicular direction is
\(-z^\top n/\|n\|^2>0\). Thus a newly inserted zero weight does not force a zero-length face step.

After a face deletion, all remaining current weights are positive. Whenever an affine target has negative weights, the displayed ratio consequently has \(0<\theta<1\) and removes at least one support point.
For current point \(x\) and affine minimum \(a_*\),
\[
\|(1-\theta)x+\theta a_*\|^2
=\|a_*\|^2+(1-\theta)^2\|x-a_*\|^2<\|x\|^2.
\]
The strict inequality holds for a nonzero step toward a distinct target. Each face phase strictly decreases norm, and each completed major step reaches a lower-norm affine minimum.

Each minor deletion reduces support size. Each affinely independent support has a unique affine minimum. Strict descent prevents revisiting a completed support, so the ideal exact procedure terminates after finitely many supports. A crude bound is the number of nonempty subsets with size at most \(\min(m,d+1)\). This is a termination argument, not a practical time guarantee.

The implementation checks support repetition, affine equalities, simplex weights, deletion progress, and strict descent. An invariant failure raises an arithmetic error; it is not accepted as an absence of a direction.

## 4. One stored binary64 conversion

A positive rational projection is not itself a stored binary64 direction. Let \(M=\max_k|z_k|>0\). Compute its integer binary exponent exactly, choose a power of two \(s\) so that \(1/2\le sM<1\), and convert each \(sz_k\) to binary64 once. Reinterpret those actual stored coordinates as exact dyadic rationals and recompute every \(c_i^\top\widehat z\).

Only strictly positive products produce positive_binary64_direction. A nonpositive product returns conversion_lost_margin; it never becomes a geometric impossibility claim. The conversion does not retry scales or repair coordinates.

For example, take the binary64 subnormal \(\epsilon=2^{-1074}\) and rows \((1,0),(-1,\epsilon)\). Their exact projection is
\[
z=\left(\frac{\epsilon^2}{4+\epsilon^2},
        \frac{2\epsilon}{4+\epsilon^2}\right)\ne0.
\]
Every rational group product is positive. Under this prescribed normalization, rounding erases the first coordinate, so the first group product becomes zero. The explicit test records conversion_lost_margin. This is a limitation of this particular stored conversion, not a claim that no other representable direction exists.

After an accepted direction, the separately proved finite step bound still has to be evaluated on the actual saved moments. Any stored step and final weight conversion need the original exact feasibility and prediction checks. This module supplies an entry direction; it does not replace those checks.

## 5. Bounded execution and actual controls

Inputs contain 1–21 rows and 1–54 coordinates. The code accepts finite int, float, or Fraction coordinates, rejects booleans, preserves zero rows and duplicates, and limits input numerator/denominator sizes to 8192 bits. Floats are converted to their exact dyadic values.

Default limits are 64 major steps, 512 affine solves, a cooperative five-second deadline, 8192 bits for checked rational results, and 256 history entries. Deadline checks and bit checks occur around arithmetic; they are not operating-system preemption of an individual large-integer operation. The independent checker and conversion operate separately on a completed bounded-size result. Arithmetic invariant failures raise an error. Reaching a budget returns budget_exhausted with no accepted projection and no claimed infeasibility.

The actual original control run used a 20-second external wall limit, CPU limits of 15/16 seconds, 536870912 bytes of address space, one CPU affinity, and nice adjustment 15. It exited 0 in 0.2942225980004878 seconds; unittest reported 16 tests in 0.088 seconds. Source hashes were unchanged. There were zero model, TRAIN, or CAL calls.

The 16 controls cover a single vertex, opposite vertices, a retained zero vertex, duplicate vertices, the exact least-squares counterexample, a genuine minor-face deletion, an origin-containing triangle, dependent rows at full 21×54 shape, thin dyadic geometry, subnormal conversion loss, separate major/minor/bit exhaustion, invalid inputs, result tampering, and changed-input rejection.

The original module SHA256 is 23e3142137d52211532d0b618f290cb596c434877ed0381f184b5c2ee88f0648. The test source SHA256 is debe5b1af61d1c33aaa4cf1dab5036c7db2635e6e7a75742563d6169895f446e. The retained execution receipt binds these files and the complete stdout/stderr hashes.

These analytic controls establish the listed implementation behaviors. They do not provide cross-source/category model-gain evidence, and this candidate has not been inserted into frozen R10.

## References

[1] Philip Wolfe. Finding the nearest point in A polytope. Mathematical Programming 11, 128–149 (1976). https://link.springer.com/article/10.1007/BF01580381

[2] Jesús A. De Loera, Jamie Haddock, and Luis Rademacher. The Minimum Euclidean-Norm Point in a Convex Polytope: Wolfe's Combinatorial Algorithm is Exponential. SIAM Journal on Computing 49(1), 138–169 (2020). https://epubs.siam.org/doi/10.1137/18M1221072
