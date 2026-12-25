# Independent review: static capacity and finite-anchor construction

Reviewer: the separate temporal/theory agent. The review covers the
mathematical arguments, their actual RK4/network realization, and retained
synthetic evidence. The reviewer did not rerun either qualification or
fit a dataset. Source corrections identified during review are described
explicitly below.

## 1. The static-capacity argument

### Fixed-boundary subfamily and its input dependence

Zero boundary-control weights and an interior constant boundary logit
realize a fixed target. Starting from that target makes the actual boundary
constant in the real-arithmetic model. A one-layer cell can therefore
receive any held affine drive while retaining the same initial phase state
for every input. This last condition matters: the theorem is about a static
map with a common reset state, not a streaming system with unspecified
history.

The extended Call and Risk fields are bounded on all real phase positions.
Consequently, in the linear/nonlinear split

\[
\dot w=A_0w+e_1u+e_1g(w),\qquad |g|\le A+B,
\]

variation of constants yields \(x_T(u)=a_Tu+r_T(u)\), with a remainder
uniformly bounded over all real \(u\) at fixed finite \(T\). No boundedness
of the drive itself is used to bound this remainder.

For \(\kappa=\epsilon\gamma\), the first diagonal entry of
\(e^{A_0s}\) is \(e^{-\kappa s}\cos(\sqrt\epsilon s)\). Its integral is
the stated continuous gain. The printed closed form has the correct signs.
The sufficient interval \(0<T<\pi/(2\sqrt\epsilon)\) makes the integrand
positive throughout the integration interval; the default duration lies
there.

### The actual finite RK4 map

Independent expansion of the four RK stages reproduces the four forcing
matrices \(Q_j\). Their sum on the drive column is

\[
s_h=h[I+(h/2)A_0+(h^2/6)A_0^2+(h^3/24)A_0^3]e_1.
\]

Iteration gives
\(a_M=e_1^T\sum_{k=0}^{M-1}G^k s_h\), where \(G=R_4(hA_0)\).
Every nonlinear stage forcing remains bounded even when its stage position
lies far outside the physical interval. A finite sum of matrix norms hence
bounds the remainder independently of drive.

The optional \(P\)-norm estimate uses the correct dual factor
\(\sqrt{(P^{-1})_{11}}\), powers \(q^M\), and finite geometric sum. It
does not require the nonlinear stages to remain in an endpoint ellipse.
The explicit one-substep gain has the correct cubic matrix coefficient
\(-\kappa^3+2\kappa\epsilon+\epsilon^2\gamma\).

The abstract finite-step remainder identity needs only a fixed finite
number of stages. The implemented network additionally admits configurations
through its linear-step boundedness gate; the qualified configurations
satisfy that gate. The reference exact-matrix helper restricts itself to
the balanced family \(\kappa=\epsilon\gamma\), where its diagonal \(P\)
identity is exact. The general capacity argument is not restricted to that
particular way of checking a finite gain.

### Classical density theorem and actual readout

With nonzero gain, reversing the drive sign if necessary, \(x_T(u)\) or
\(x_M(u)\) tends to opposite infinities as \(u\) tends to opposite infinities.
The normalized Risk response

\[
\sigma_R(u)=\frac{M-P(X(u);b_0)}{M-P_H}
\]

is continuous, bounded, and has limits zero and one because \(0<P_H<M\).
Its tails become exactly constant once the endpoint extensions apply.
It need not be monotone between those tails.

I independently opened the published paper by G. Cybenko,
[Approximation by superpositions of a sigmoidal function (1989)](https://papers.baulab.info/papers/Cybenko-1989.pdf).
Theorem 2 supplies uniform density on the cube for finite affine
superpositions of a continuous sigmoidal function; the paper also explicitly
states that monotonicity is unnecessary. This is precisely the classical
result used here, not a new general approximation theorem. The
[publisher record](https://doi.org/10.1007/BF02551274) identifies the paper.

The implementation's linear readout can assign zero margin coefficients,
Risk coefficient \(-\beta_j/(M-P_H)\), and the corresponding intercept.
It thus contains those affine superpositions of the actual Risk response.
Continuous functions on a compact set extend to an enclosing cube;
coordinatewise construction gives vector outputs. No fixed-width,
fixed-random-body, temporal-filter, or optimization consequence follows.

## 2. Constructive finite-anchor interpolation

The scalar finite-step remainder

\[
R_M=|e_1^TG^Mw_0|+(A+B)
\sum_{k=0}^{M-1}\sum_{j=1}^4|e_1^TG^kQ_je_1|
\]

follows directly by applying the triangle inequality to the same RK4
identity. It requires no nonlinear contraction. For rational physical
parameters and step sizes it can be evaluated by exact rational arithmetic.

A supplied separating projection sorts distinct input points. The
finite-union-of-hyperplanes existence argument is valid; the polynomial
candidate direction argument also has the stated finite bad-root count.
The implementation instead validates a supplied direction exactly over
the rational values of the stored binary64 input coordinates.

For minimum projected gap \(\Delta\), the slope condition

\[
a_Ms\Delta/2>\max(R_M-b_0,H+R_M)
\]

forces all designated left endpoints below \(b_0\) and all designated right
endpoints above \(H\). The normalized Risk therefore supplies the exact
triangular zero/one feature matrix on those anchors. This conclusion uses
the constant tails of a continuous activation, not a substituted step
function. The cell's values between anchors remain continuous.

The target-difference readout telescopes exactly to each requested vector
label. The code's interleaved Risk head rows and intercept implement that
formula. Replacing labels at fixed anchors requires only new target
differences and an intercept; the stored order and channel amplitudes
suffice. The reference properly separates this algebraic edit from its
later neural forward verification.

This is supervised interpolation with width \(n-1\), potentially large
slopes and head weights, and no unseen-input guarantee. Preserving the
other supplied anchors under a label edit is not a theorem of global
retention between or outside those anchors.

## 3. Two findings corrected during this review

### Exact rational parameter semantics

The initial helper converted the already-rounded binary64 products
\(\epsilon\gamma\) and quotient \(T/M\) to Fractions. For the initially
qualified defaults, \(\gamma=1\) and the selected substep counts were powers
of two, so this did not change those numerical cases. For a generic
configuration, however, it is not the exact rational product or quotient
of the declared parameters. A gain discrepancy multiplied by an
arbitrarily large drive cannot be absorbed into a uniformly bounded
remainder.

The current helper forms Fraction(epsilon) times Fraction(gamma), and
Fraction(dt) divided by the integer substep count. It separately requires
the exact balanced identity \(\kappa=\epsilon\gamma\), then checks the
exact \(G^TPG=q^2P\) identity, \(0<q^2<1\), and a positive gain. The current
report distinguishes these real-arithmetic rational quantities from the
separately evaluated binary64 phase map. Added counts \(M=3,5\) exercise
non-power-of-two divisions.

### Full reference construction cost

The algebraic projection, sorting, and weight generation can be described
by \(O(nd+n\log n+nq)\) scalar operations, where \(q\) is output dimension.
The actual reference also validates every sample against every constructed
cell, including exact dot products. Its complete reference cost is therefore

\[
O(n^2d+nq+n\log n),
\]

with physics setup and exact-rational bit complexity additional. The
corrected constructor metadata now includes that validation. The cost
statement about sorting and weight generation in CONSTRUCTIVE.md should
be read as that subroutine cost, not the complete constructor runtime.
The stored-order head edit alone is \(O(nq)\).

I compared the complete old and current source texts. The capacity
qualifier changes are exactly the rational-product/division correction,
new substep counts, corresponding count and semantics labels. The
constructor changes only its complexity metadata. The constructive
qualifier changes its parameter-count label from learned to stored.
No unrelated scientific formula, anchor, or comparison threshold was
altered by those corrections.

## 4. Retained numerical evidence

The original sources and successful reports are retained under
original_qualification_v1. The current reports describe the corrected
version and do not relabel the original execution.

The current capacity qualification records exact rational gains and
\(P\)-identities for \(M=1,2,3,4,5,8,16\), and 45 actual single-cell
forwards at the nine declared drives for \(M=1,2,3,4,5\). The maximum
scaled RK4 algebraic reconstruction error is
\(2.682\times10^{-16}\); the largest observed remainder divided by its
numerical norm bound is \(0.223798\). Both normalized channel responses
are exactly zero and one at the retained extreme negative and positive
drives. The nonzero gains and analytic argument supply the proof; this
finite drive set alone would not prove density.

The constructive qualification uses eight supplied two-dimensional
anchors, three output coordinates, seven cells, and slope 256. Its 56
cell forwards verify the exact triangular normalized-Risk feature matrix
at those anchors. Maximum initial interpolation error is
\(2.2205\times10^{-16}\). Editing two supplied target rows gives
maximum error \(1.2491\times10^{-16}\), with maximum change
\(2.2205\times10^{-16}\) on the six other supplied anchors.

Construction is guarded against neuron forward/reverse evaluation.
It still performs physical box/channel setup and arithmetic validation.
The subsequent head edit is additionally guarded against compatible-cost
inversion. The recorded optimizer and neural reverse counts are zero.
The 56 cell forwards belong to later validation, not to head-edit
computation. A colliding supplied projection is deliberately rejected.

The retained correction audit records all 14 original static arrays
unchanged in the current 22-array archive. It also records all 17
constructive arrays unchanged, with the entire constructive NPZ retaining
the same SHA-256. This reviewer inspected the audit and source differences;
it did not execute another array comparison or neural experiment.

## 5. Interpretation

The main result is a valid application of classical static approximation
theory to a realizable subfamily. The constructive extension gives a
separate explicit finite-anchor memorization method and algebraic head
edits. These address distinct questions and have distinct costs.

Neither result establishes statistical generalization, compact learned
features, competitive parameter efficiency, trainability of a practical
regularized objective, universality of a low-dimensional temporal state,
or a large-model time-to-quality advantage. Fixed initial states, real
arithmetic, admissible physical parameters, and nonzero finite-map gain
remain part of the stated contracts.

After the two scoped corrections above, no remaining mismatch was found
in the reviewed gain, remainder, tail, interpolation, or actual readout
arguments. The positive review is limited to those statements and the
retained finite synthetic checks.

## Reviewed current identities

| Artifact | SHA-256 |
|---|---|
| THEORY.md | 20b6179bf68e93e3e8893ec7d5b93c516a6bb50b20fc523426813b511175fbc6 |
| CONSTRUCTIVE.md | 210bde09d50d554899b4288f479cba9f4f65c0cb19ba7015f5dfe9f33ae67781 |
| qualify_capacity.py | 287208f97b89f62d8187c7b4b2a036d0728c1e57675fd2e75daba076b630d852 |
| constructive.py | 1edb3ad13dd01386f37526c88dbdf2f771c4a967f0e0a0cb6932232476f3e498 |
| qualify_constructive.py | 93cc918455f04bf0184a0304150a65713553112f35e5b6211050602970de70d4 |
| QUALIFICATION.json | c5cafce49c679d8fe04b0309366c7e278505a0776e81084b7f22701460fb6143 |
| CONSTRUCTIVE_QUALIFICATION.json | 553c642e079ddbd90df661abda2dc71d9835316c60d81827f58e947a7f04f516 |
| CORRECTION_REVIEW.json | bff829462b540c29ab5fa035bc99d72d7bba7b3cc5d90a4ea0a2cfe86c0005a9 |
| direct_target.py dependency | f178be87b3bda495a0bf8ec49419a99057f90748c4c7cc0d2873be9b69618cca |
| network.py dependency | b523e358dbf9ce3279165dbb2748787745c2ad80c8cc01d5cfd438d6c41ac391 |

The two network dependencies were independently reviewed earlier in
[the network review](../fixed_upper_moving_network_20261222/INDEPENDENT_REVIEW.md).
Their source identities in the current reports are unchanged. The
static and constructive qualification arrays have current archive hashes
14c99fdea4367520cca7a1a1f2db65cea8330d32f71a733a285e9d41513da089
and
af3efb4dbdd1dbd0719becf64b39e6bf441010a878735dcc8290e68cba188d4a,
respectively.
