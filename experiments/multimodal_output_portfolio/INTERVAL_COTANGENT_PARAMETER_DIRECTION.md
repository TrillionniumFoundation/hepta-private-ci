# From an interval output cotangent to an encoder parameter direction

The stored-feature pullback supplies an enclosure for a scalar objective's
cotangent at the normalized embeddings. A conventional body backward call
accepts a point seed. Choosing a point in that enclosure does not by itself
make the resulting parameter step an ascent direction for every admissible
cotangent. This note gives a bounded comparison that retains the full
interval information while using a common, fixed encoder Jacobian.

The statements apply to an explicitly declared differentiable real
extension. They require the correct global objective cotangent and the
same actual encoder forward state. A graph digest, a caller-supplied Head
seed, a floating autodiff estimate or a stored inference-mode embedding
does not establish those premises.

## 1. The two spaces and the directional margin

Freeze parameters \(\theta_0\), the admitted input/state and the scalar
objective \(F(\theta)=U(h(\theta))\). Let \(h\in\mathbb R^m\) denote the
normalized embeddings or another declared continuous output boundary.
Assume differentiability at the anchor and write
\[
 J=Dh(\theta_0)\in\mathbb R^{m\times p},\qquad
 g=\nabla U(h(\theta_0)),\qquad
 G=\prod_{i=1}^m[\ell_i,u_i]\ni g .
 \tag{1}
\]
Every endpoint is finite and \(\ell_i\le u_i\). The complete source of
the enclosure must justify that it contains this objective's cotangent;
a gradient of a different loss is not covered by (1).
The factorization \(F=U\circ h\) must include every parameter-dependence
path of the declared objective. Any direct parameter cost, timing, law or
other dependence not represented in \(h\) requires its own justified
parameter-gradient enclosure, added to the pullback set and to every
subsequent directional-margin calculation; it cannot be silently omitted.

For a proposed parameter displacement direction \(d\), define
\[
 z=Jd,\qquad
 M_G(z)=\min_{\gamma\in G}\gamma^\top z
       =\sum_i
       \begin{cases}
         \ell_i z_i,&z_i\ge0,\\
         u_i z_i,&z_i<0.
       \end{cases}
 \tag{2}
\]
Then
\[
 \nabla F(\theta_0)^\top d=g^\top Jd\ge M_G(Jd).
 \tag{3}
\]
A strictly positive lower margin therefore proves first-order ascent
under (1). The zero direction has zero margin and is always a permissible
mathematical fallback; actual action/update admissibility remains separate.

**Proof.** The chain rule gives the first equality. For a fixed coordinate,
a linear function over a closed interval attains its minimum at the endpoint
selected by the sign of \(z_i\). The box has no cross-coordinate constraints,
so these minima add. Substituting \(g\in G\) proves (3). \(\square\)

Equation (2) retains the whole interval. It need not compute a midpoint or
choose one unknown gradient and treat it as the true one. If tighter
correlations are available, minimizing over that smaller set can improve
the bound; discarding them to a containing box remains conservative.

## 2. An outward JVP enclosure

Suppose the actual same-anchor directional product has a justified interval
enclosure \(z_i\in[L_i,R_i]\). Then
\[
 \underline M(G,Z)
 =\sum_i\min\{\ell_iL_i,\ell_iR_i,u_iL_i,u_iR_i\}
 \le M_G(Jd)\le \nabla F(\theta_0)^\top d.
 \tag{4}
\]
Each bilinear coordinate product attains its minimum over its rectangle at
a corner. This remains valid if the gradient and JVP errors are correlated:
the product box contains their joint possibilities. Intersecting independent
valid enclosures before the calculation can sharpen it.

A numerical JVP returned by a floating autodiff library is not automatically
such an enclosure. With a point JVP estimate only, (2) is a directional
diagnostic; (4) becomes a rigorous bound only after its numerical and
same-forward-state premises are established. Any uncertain derivative of
normalization, branch selection, state update or stochastic randomness belongs
in that premise. Unknown coordinates cannot be replaced by zero.

## 3. Why a plausible embedding seed can give parameter descent

Take the two-coordinate cotangent box \(G=[1,2]^2\) and a scalar parameter
with Jacobian
\[
 J=\begin{pmatrix}3\\-2\end{pmatrix}.
 \tag{5}
\]
The point of \(G\) closest to zero is \(\gamma_0=(1,1)\). Backpropagating
that seed gives \(d=J^\top\gamma_0=1\). But the admissible actual cotangent
\(g=(1,2)\) yields
\[
 g^\top Jd=3-4=-1.
 \tag{6}
\]
Using the midpoint seed instead gives \(d=3/2\) and derivative \(-3/2\).
Neither is a robust ascent direction. In this case (2) reports a negative
margin and the parameter-gradient set is the interval \([-1,4]\), which
contains zero.

This example also occurs at a normalized output: use
\(h(\theta)=(3\theta,-2\theta,1)/
\sqrt{1+13\theta^2}\) at \(\theta=0\), append a zero third cotangent,
and obtain exactly (5) in the first two coordinates.
Thus normalization does not remove the mismatch between embedding-space
and parameter-space geometry.

## 4. The robust direction lives in parameter-gradient space

For the exact Jacobian, let
\[
 Q=J^\top G,\qquad
 q_*=\operatorname*{argmin}_{q\in Q}\frac12\|q\|_2^2 .
 \tag{7}
\]
The set \(Q\) is compact and convex. Its minimum-norm point exists and is
unique, even if different embedding seeds produce that same point.
For every \(q\in Q\),
\[
 q^\top q_*\ge \|q_*\|_2^2.
 \tag{8}
\]
Consequently \(d=q_*\) has margin at least \(\|q_*\|_2^2\).
When \(q_*\ne0\), the unit direction \(q_*/\|q_*\|_2\) solves
\[
 \max_{\|d\|_2\le1}\min_{q\in Q}q^\top d=\|q_*\|_2.
 \tag{9}
\]
If \(0\in Q\), the best guaranteed unit-ball margin is zero.

**Proof.** For any \(q\in Q\), convexity keeps
\(q_*+t(q-q_*)\) inside \(Q\) for \(0\le t\le1\).
The right derivative at zero of its squared norm cannot be negative.
This gives \((q-q_*)^\top q_*\ge0\), which is (8).
The stated unit direction attains the lower bound \(\|q_*\|\).
For any other \(\|d\|\le1\), its minimum over \(Q\) is no larger than
\(q_*^\top d\le\|q_*\|\) by Cauchy--Schwarz.
If \(q_*=0\), choosing \(d=0\) attains zero and no direction can have
positive minimum because zero is in \(Q\). \(\square\)

For a box directly in parameter-gradient space, its minimum-norm point
is obtained by taking the nearest endpoint to zero in each coordinate,
or zero when that coordinate interval contains zero. For the output
cotangent box in (1), applying this coordinate rule before \(J^\top\)
is generally invalid, as Section 3 shows.

## 5. Bounded proposals without materializing a full Jacobian

The projection in (7) can be posed in embedding coordinates:
\[
 \min_{\gamma\in G}\frac12\|J^\top\gamma\|_2^2 .
 \tag{10}
\]
Its gradient is \(JJ^\top\gamma\). A VJP followed by a JVP can evaluate
these two products without storing all \(mp\) Jacobian entries.
This is an implementation route, not a claim that these operations are
cheap or that an iterative solver attains the exact projection.

A fixed-budget solver may produce any feasible \(\widetilde\gamma\)
and propose \(d=J^\top\widetilde\gamma\). The usable acceptance quantity
is still (2), or the outward bound (4), evaluated for that actual direction.
An incomplete projection solve does not need to be called optimal:
a positive verified margin suffices for (3).
A nonpositive bound may reflect uncertainty, poor direction or a true
zero-gradient possibility; it is not a proof of unavoidable actual descent.

Every proposal, VJP, JVP, seed aggregation and evaluation consumes the original
episode's declared work and time. Freeze iteration, vector-size, tape-lifetime
and candidate-count caps before execution. A direction selected from several
candidates is covered by a deterministic common \(G,J\); if the enclosures
are statistical, the simultaneous event and its probability budget must
cover the entire admitted selection.

## 6. From first-order margin to an actual parameter change

Suppose the declared real objective \(F\) has an \(L\)-Lipschitz gradient
on the whole segment from \(\theta_0\) to \(\theta_0+\eta d\), with
\(\eta\ge0\). Then
\[
 F(\theta_0+\eta d)-F(\theta_0)
 \ge \eta\,\underline M-\frac L2\eta^2\|d\|_2^2,
 \qquad \underline M\le\nabla F(\theta_0)^\top d.
 \tag{11}
\]
For \(\underline M>0\), \(L>0\), \(d\ne0\), every
\(0<\eta<2\underline M/(L\|d\|^2)\) makes this bound positive.
A local sample of Hessians does not establish the required segment-wide \(L\).

For a quantized or constrained payload, use the actual represented difference
\(\Delta=\theta_{\mathrm{candidate}}-\theta_0\) and recompute its JVP margin.
For the following bound, the same \(L\)-Lipschitz gradient assumption must
hold on the actual segment \([\theta_0,\theta_{\mathrm{candidate}}]\).
A bound established only on the intended pre-rounding segment does not
suffice when quantization or projection changes that segment:
\[
 F(\theta_{\mathrm{candidate}})-F(\theta_0)
 \ge M_G(J\Delta)-\frac L2\|\Delta\|_2^2.
 \tag{12}
\]
The intended pre-rounding direction cannot replace \(\Delta\).
If quantization yields zero displacement, (12) yields zero and no strict
improvement is claimed. Projection onto feasible parameters likewise changes
the displacement that must be checked.

The anchored real objective and the executable rounded objective can differ.
If justified errors at the old and candidate parameters are \(\rho_0,\rho_1\),
subtract \(\rho_0+\rho_1\) from the right side to obtain a native-value bound.
Without those bounds, retain the first-order real-extension result and use
the original independent native evaluation for any actual update decision.
An action-switching maximum or an unresolved absolute-value boundary also
requires its appropriate nonsmooth analysis; it cannot silently inherit (11).


### 6.1 Why the actual segment matters

Consider the hand-derived example
\[
 F(x,y)=-2+x+y-32(y-x/4)^2,\quad
 \theta_0=(0,0),\quad d=(1,1/4),\quad\eta=1 .
\]
On the planned segment \((t,t/4)\), the gradient is constantly \((1,1)\),
so \(L=1\) is valid there. The values range from \(-2\) to \(-3/4\).
Rounding the candidate to the nearest integer grid gives \((1,0)\).
For \(J=I\) and the exact singleton \(G=\{(1,1)\}\), its directional
margin is one. Reusing the planned-segment constant in (12) would give
the false lower bound \(1-1/2=1/2\).

The actual change is \(F(1,0)-F(0,0)=-1\).
Along the actual segment, \(F(t,0)=-2+t-2t^2\) stays in
\([-3,-15/8]\), so both segments lie inside the utility range.
The discrepancy comes entirely from using a constant on the wrong segment.
A common convex domain with a valid \(L\) covering both segments would
remove this error. This counterexample is exact algebra; no model or
reference execution was used to construct it.

## 7. Connecting this result to the current training chain

The stored 2049-word feature bridge yields per-pair interval cotangents for
the two normalized 512-dimensional embeddings. It does not yet produce the
same-forward body Jacobian required in (1). Inference-mode captures cannot be
retroactively treated as a training tape.

A body adapter must preserve the actual checkpoint, normalization anchors,
preprocessing, stochastic/stateful state and split. If one actual body
forward serves several admitted consumers, aggregate their full cotangent
contributions in fixed order under that tape's owner before its VJP.
Matching word hashes or sample IDs alone do not establish tape identity.

The current all-zero TaskOutput initialization can yield an exactly zero
input cotangent, even while its final-layer parameter cotangent is nonzero.
For \(G=\{0\}\), this analysis returns \(Q=\{0\}\) and zero robust margin.
It supplies no reason to change the initialization or manufacture a body
update. A later, properly evaluated Head state may have different cotangents.

The present note implements no body forward/backward, optimizer step,
population learning result or replacement for the original normal gates.

## 8. Exact finite reference

The [reference source](encoder_direction_margin_reference/encoder_direction_margin_exact.body.js)
and [original result](encoder_direction_margin_reference/RESULT.json)
cover 2,916 exact two-dimensional Jacobian/box models, 20,412 directions,
40,824 JVP enclosures and 14,580 represented steps. All 118,009 checks
completed. The reference's quadratic objectives have globally valid
L=1 gradients; zero projections, zero payloads and adverse steps remain
in the result.

The [reference instructions](encoder_direction_margin_reference/README.md)
record immutable inputs, limits and independent review. The original
body-cotangent and finite-step prerequisites remain separate from this
small known-law comparison.
