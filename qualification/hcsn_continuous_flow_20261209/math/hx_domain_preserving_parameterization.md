# A smooth parameterization inside the sufficient HX recovery domain

This is an analytic construction for the frozen-generator HX regenerative
family. It does not characterize the entire economically admissible domain.
It supplies a nonempty, smoothly trainable family that stays inside the
sufficient domain used by the global verification theorem. No task-training
or numerical qualification result is asserted in this note.

## 1. Exact dependence of the boundary on recovery

Let `D = sigma^2 / 2`, `q = r + ell`, with r, delta, sigma, m, C, P positive,
ell nonnegative and tax pi in [0,1). Write

\[
\eta=\frac{\sqrt{\nu^2+2r\sigma^2}-\nu}{\sigma^2}>1,
\qquad
\gamma=\frac{\sqrt{\nu^2+2r\sigma^2}+\nu}{\sigma^2}>0,
\quad \nu=r-\delta-D.
\]

The two weighted first-passage integrals are
`I_F = integral_0^infinity exp(-eta x) F_m(x) dx` and
`I_G = integral_0^infinity exp(-eta x) G_{q,m}(x) dx`.
Both are positive and finite and do not depend on C, P, pi or recovery alpha.
Define

\[
A_0=\frac{\delta}{\eta-1}=D(\gamma+1)>0,
\quad
J=\frac{1-e^{-qm}}{\eta}+e^{-qm}I_F>0,
\quad
n_C=\frac{1-\pi}{\eta}+\frac{I_G-J}{mq}.
\]

The original smooth-fit boundary numerator can be written exactly as

\[
N=\frac Pm J+C n_C,
\qquad
b(\alpha)=\frac{N}{A_0+\alpha I_G/m}.
\]

For N>0, the per-bond recovery is

\[
R(\alpha)=\frac{\alpha b(\alpha)}m
=\frac{\alpha N}{mA_0+\alpha I_G}.
\]

Let `p=P/m`, `c_coupon=C/m` and `M=min(p,c_coupon/q)>0`.
The sufficient recovery condition is equivalent to

\[
R(\alpha)<M
\quad\Longleftrightarrow\quad
\alpha(N-MI_G)<MmA_0.
\]

If `N-M I_G <= 0`, it holds for every alpha in [0,1]. Otherwise it requires
`alpha < M m A_0/(N-M I_G)`, in addition to alpha in [0,1]. Equality is not
part of the strict sufficient domain. This exact inequality can serve as
an admission check; a minimum-based cap need not be differentiable when
the two recovery limits coincide.

## 2. A smooth family with positive boundary numerator

The following construction avoids relying on a positive numerator by luck.
Choose any positive C, m and flow scale zeta, and epsilon>0. For any allowed
physical parameters and pi above, compute `n_C` and J, and set

\[
T_\epsilon=\sqrt{n_C^2+\epsilon^2},
\qquad
P=\frac mJ\left[\zeta+\frac C2(T_\epsilon-n_C)\right].
\]

Then P>0 and substitution gives

\[
\boxed{N=\zeta+\frac C2(T_\epsilon+n_C)>0.}
\]

Both signs are strict because `T_epsilon>|n_C|`. Positive quantities may be
parameterized by smooth positive maps, with explicit numerical floors only
when the chosen implementation contract calls for them. This construction
couples P to the other parameters; P is not an independently free coordinate
after the transformation.

For stable floating-point evaluation, calculate `T_epsilon + n_C` directly
when n_C>=0, and as `epsilon^2/(T_epsilon-n_C)` when n_C<0. The analogous
identity applies to `T_epsilon-n_C` when n_C>0. These are equivalent formulas,
not clipping a negative numerator or changing the mathematical family.

## 3. A smooth recovery coordinate

Use a harmonic lower bound rather than a nonsmooth minimum:

\[
M_h=\frac{p(c_{\rm coupon}/q)}{p+c_{\rm coupon}/q}
\quad\text{so that}\quad
0<M_h<\min(p,c_{\rm coupon}/q).
\]

Let `H = m A_0 M_h > 0` and let z_alpha be any finite real coordinate. Set

\[
\boxed{
\alpha=\operatorname{sigmoid}(z_\alpha)\frac{H}{N+H}.
}
\]

This gives 0<alpha<1. Moreover,

\[
0<R(\alpha)
<\frac{\alpha N}{mA_0}
<M_h\frac{N}{N+H}
<M_h<\min(p,c_{\rm coupon}/q).
\]

Therefore every finite coordinate tuple in this constructed family has a
positive smooth-fit b and strictly satisfies the recovery condition used
in `hx_matched_reset_global_optimality.md`. The analytic conclusions of
that theorem apply: monotone source, positive continuation value on x>0,
positive curvature at the boundary, and the matched-reset verification.

The transformed financial quantities remain differentiable with respect to
the unconstrained coordinates wherever the physical first-passage integrals
are differentiable. Their complete chain, including the dependence of P and
alpha on the other coordinates, must be differentiated. Treating P or alpha
as constant after this transformation would give the wrong gradient.

## 4. Scope and remaining implementation work

The parameterization is deliberately sufficient, not exhaustive. The harmonic
bound and positive-numerator transformation may exclude otherwise valid
financial parameters. The seven previously audited financial cases keep
their original five-sufficient/one-refuted/one-undecided labels; this note
does not relabel them or hide their negative values.

This proof closes existence of a smooth domain-preserving trainable family,
not a practical large-model training result. Before production use, the
transformed map needs independent value/gradient checks over a declared
finite numerical range and a measured conditioning envelope. Recovery near
zero, extremely short maturity, vanishing diffusion and extreme logit
coordinates can remain numerically ill-conditioned even though the exact
inequalities are strict.
