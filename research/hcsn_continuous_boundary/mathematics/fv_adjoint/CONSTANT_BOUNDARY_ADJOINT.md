# A proved FV/B3/FIFO adjoint-convergence subclass

## What is proved

For a **constant prescribed boundary**, the actual centered finite-volume
transport, half-cell endpoint killing, cubic B3 initial/reset deposition,
and exact FIFO refractory delay have convergent raw boundary derivatives
for discounted whole-life event, escape, and full-law Call/Risk occupation
observables. The result includes every later reset, not only the first
excursion. On compact positive-gap parameter sets the value and first
derivative errors are `O(h^2+Delta)`; under the actual refinement
`Delta proportional to h^2` they are `O(h^2)`.

The `1/h` norm of the B3 derivative is not assumed bounded. Its cancellation
against the resolved backward value is explicitly proved. Endpoint generator
consistency is not assumed either: the actual endpoint rows imply modified
boundary equations that converge to Dirichlet conditions at order `h^2`.

The proof concerns the exact-arithmetic finite recurrence and its ordinary
derivative. It does not replace the reset stencil, modify the endpoint
rates, or exchange the FIFO for an exponential waiting-time compartment.
It is a substantial constant-boundary subproblem of the remaining general
finite-volume theorem. It does not yet establish all time-varying feedback
hidden/input/initial-boundary adjoints of the 166-parameter network.

## 1. Exact discrete operator and discounted outputs

Let `D=sigma^2/2>0`, fixed relative drift `beta=mu`, `L>0`, physical initial
point `x0`, physical reset `a`, delay `tau>0`, and constant boundary `b`.
The two starts `x0-b` and `a-b` remain in a compact subset of `(0,L)`.
Set `h=L/N`, `Delta=tau/m`, with the same positivity/CFL conditions as the
source code. At centers `y_k=(k+1/2)h`, the backward active generator has

\[
 a_+=D/h^2+\beta/(2h),\quad a_-=D/h^2-\beta/(2h),\quad q_h=2D/h^2.
\]

The interior row is

\[
 (A_hu)_k=a_+u_{k+1}+a_-u_{k-1}-2D u_k/h^2.
\]

The endpoint rows are exactly

\[
 (A_hu)_0=a_+u_1-(a_++q_h)u_0,\qquad
 (A_hu)_{N-1}=a_-u_{N-2}-(a_-+q_h)u_{N-1}.
 \tag{1}
\]

Their deficit is the appropriate lower event or upper escape probability.
The active step matrix is `P_h=I+Delta A_h`.

Fix an observation discount `s>0`, distinct from the QVI field's own
discount `r`. Define

\[
 s_h=\frac{e^{s\Delta}-1}{\Delta},\qquad R_h=(s_hI-A_h)^{-1}.
 \tag{2}
\]

The two columns of discounted first-exit transforms are exactly

\[
 F_h=R_hq_he_0,\qquad G_h=R_hq_he_{N-1}.
 \tag{3}
\]

Indeed a first step contributes `e^{-s Delta}`, giving
`F=e^{-s Delta}(P_hF+Delta q_he_0)` and hence (3). There is no
continuous-time approximation in this identity.

For an active observation vector `f_h`, its left-clock discounted
occupation before exit is exactly

\[
 U_h^f=\Delta\sum_{n\ge0}e^{-sn\Delta}P_h^nf_h
      =e^{s\Delta}R_hf_h.
 \tag{4}
\]

This factor `e^{s Delta}` matters when comparing the exact finite
recurrence with a continuous resolvent.

## 2. Backward resolvent consistency, including the actual endpoint rows

The normalized active Call/Risk fields are finite linear combinations of
`1`, `y`, `exp(-kappa*y)`, and `exp(-2*kappa*y)`, with coefficients smooth
in `b` on the admitted boundary interval. The same is true of their
`b` derivatives. We prove the result for this finite function family.

For an exponential `exp(gamma*y)`, the interior discrete symbol is

\[
 d_h(\gamma)=\frac{2D}{h^2}\{\cosh(\gamma h)-1\}
                 +\frac\beta h\sinh(\gamma h).
 \tag{5}
\]

The two real roots of `d_h(gamma)=s_h` satisfy

\[
 \gamma_{\pm,h}=\gamma_\pm+O(h^2+\Delta),\qquad
 \gamma_\pm=\frac{-\beta\pm\sqrt{\beta^2+4Ds}}{2D}.
 \tag{6}
\]

To verify (6), expand (5) on a fixed compact gamma interval and use
`2D gamma_+ + beta=+sqrt(beta^2+4Ds)` and the corresponding negative
quantity for `gamma_-`. These are bounded away from zero on any compact
`s` interval inside `(0,infinity)`. Equivalently, the exact quadratic for
`z=exp(gamma h)` is

\[
 a_+z^2-(s_h+2D/h^2)z+a_-=0.
\]

Interior particular solutions are explicit. For `f=c0+c1*y`, use
`c0/s_h+beta*c1/s_h^2+c1*y/s_h`. For `f=exp(q*y)` with `q<0`, use

\[
 V_h(y)=\frac{e^{qy}-e^{\gamma_{-,h}y}}{s_h-d_h(q)}.
 \tag{7}
\]

The second numerator term is homogeneous. Formula (7) has a removable
singularity if `q=gamma_{-,h}`. Its correct limit is
`-y exp(q*y)/d_h'(q)`. Thus resonant observation discounts such as
`s=r`, where a QVI exponential solves the homogeneous continuum equation,
are included. There is no actual pole in the resolvent.

The full analytic interpolant of a grid solution is a linear combination
of these particular solutions and the two homogeneous exponentials.
It remains to determine its coefficients from the **actual** endpoint
rows, not from an assumed pointwise generator limit.

Suppose an analytic interpolant `V_h` obeys the interior equation at all
centers, including ghost centers. Rewriting (1) shows that a backward
value with endpoint rewards `d0,d1` obeys exactly

\[
 \frac{a_+V_h(h/2)+a_-V_h(-h/2)}{q_h}=d_0,
 \quad
 \frac{a_-V_h(L-h/2)+a_+V_h(L+h/2)}{q_h}=d_1.
 \tag{8}
\]

Taylor expansion gives the lower expression

\[
 V_h(0)+\frac{h^2}{8}V_h''(0)
                  +\frac{\beta h^2}{4D}V_h'(0)+O(h^4),
\]

and the same expression at `L` for the upper row. The `O(h^4)` statement
is for the finite analytic family under consideration. For each
homogeneous exponential, the two coefficients are

\[
 M_h(\gamma),\quad e^{\gamma L}M_h(\gamma),\qquad
 M_h(\gamma)=\cosh(\gamma h/2)
                   +\frac{\beta h}{2D}\sinh(\gamma h/2).
\]

They converge to `1` and `exp(gamma L)`. The limiting two-by-two
Dirichlet determinant is nonzero because `gamma_+ != gamma_-`.
Its inverse is uniformly bounded on the compact parameter domain.
Equations (6)--(8) therefore prove, for every fixed finite derivative
order `k`,

\[
 \|V_h-V\|_{C^k([0,L])}=O(h^2+\Delta),
 \tag{9}
\]

where `(s-L_beta)V=f` with the correct endpoint rewards. This statement
holds also for the derivative with respect to `b`, because only the
forcing coefficients and endpoint rewards vary smoothly with `b`.
For first-exit transforms the forcing is zero and endpoint rewards are
`(1,0)` or `(0,1)`; active occupation uses zero endpoint rewards.

The apparent resonance in (7) is handled by its analytic divided-difference
extension. Compactness then gives (9) uniformly even across resonance.

## 3. Prove the B3 cancellation instead of bounding its total variation

Let `w_k(g)=B3((g-y_k)/h)`, with the whole stencil in the corridor.
The finite implementation normalizes these weights; in exact arithmetic
their sum is already one. The cubic cardinal spline identities are

\[
 \sum_kw_k=1,\quad
 \sum_kw_k(y_k-g)=0,\quad
 \sum_kw_k(y_k-g)^2=h^2/3,\quad
 \sum_kw_k(y_k-g)^3=0.
 \tag{10}
\]

They can be checked directly using the four nonzero piecewise-cubic
weights on a single unit cell; integer translation covers every phase.
In particular the initial/reset law has nonzero variance `h^2/3`.

Although `sum |w_k'(g)|=O(1/h)`, differentiating the first three identities
gives

\[
 \sum_kw_k'=0,\quad
 \sum_kw_k'(y_k-g)=1,\quad
 \sum_kw_k'(y_k-g)^2=0.
 \tag{11}
\]

Taylor-expand the smooth interpolant from (9) around `g` through order
two. Equations (11), the support `|y_k-g|<=2h`, and the explicit spline
bound `sum |w_k'|<=8/(3h)` give

\[
 \boxed{\sum_kw_k'(g)V_h(y_k)
                =V_h'(g)+O(h^2\|V_h'''\|_\infty).}\tag{12}
\]

All third derivatives are bounded uniformly by (9). Thus the raw B3
derivative converges without replacing the stencil by a smoothed
continuum gradient or assuming its divergent l1 norm is harmless.
The undifferentiated sampler has error `O(h^2)` by (10).

For fixed physical initial/reset `x`, `g=x-b`. Consequently

\[
 \frac d{db}\sum_kw_k(x-b)V_h(y_k,b)
 =-\sum_kw_k'(x-b)V_h(y_k,b)
                     +\sum_kw_k(x-b)\partial_bV_h(y_k,b)
 \longrightarrow -V_y(x-b,b)+V_b(x-b,b).
 \tag{13}
\]

The error is `O(h^2+Delta)` uniformly on the positive-gap domain.
This explicitly includes the learned-initial-boundary contribution and
the moving relative reset point while holding physical positions fixed.
It is valid at every grid phase, including spline knots, because B3 is C2.

## 4. The FIFO and every future renewal

Let `F_i,G_i,H_i` be the initial-cohort sampled lower transform, upper
transform and active occupation. Let `F_a,G_a,H_a` be their reset-cohort
versions. All four observables can have different initial and reset
positions; the current prototype uses the same physical `a` initially.

The age observation at the `q`th tick after an event is sampled at
remaining time `(m-q-1/2)Delta`, for `q=0,...,m-1`. Its exact discounted
age occupation is

\[
 A_h^G=\Delta\sum_{q=0}^{m-1}e^{-sq\Delta}
                 G((m-q-1/2)\Delta,b).
 \tag{14}
\]

For the smooth age Call/Risk fields, this and its `b` derivative converge
uniformly at order `O(Delta)` to

\[
 A^G=\int_0^\tau e^{-su}G(\tau-u,b)du.
\]

The FIFO release occurs exactly `m Delta=tau` after the event. Its
discount factor is therefore **exactly** `delta_s=exp(-s tau)` on every
grid. The full discounted lower count, upper escape, and observation are

\[
 N_s=\frac{F_i}{1-\delta_sF_a},\qquad
 E_s=G_i+\frac{\delta_sF_iG_a}{1-\delta_sF_a},
\]

\[
 M_s=H_i+\frac{F_i(A^G+\delta_sH_a)}{1-\delta_sF_a}.
 \tag{15}
\]

The same formulas hold exactly on the finite grid, using its transforms
and (14). Since `0<=F_a<=1`, every denominator is at least
`1-exp(-s tau)>0`. The derivative of these rational expressions is
therefore uniformly continuous and bounded on the admitted compact set.
Combining (9), (12)--(14) proves

\[
 \boxed{|O_h(b)-O(b)|+|\partial_bO_h(b)-\partial_bO(b)|
                     \le C(h^2+\Delta),}\tag{16}
\]

for each `O=N_s,E_s,M_s^C,M_s^R`. The ordinary derivative of the exact
finite recurrence equals the derivative in (16), because (2)--(4) and
(14)--(15) are algebraic identities for that recurrence. All delayed
birth probabilities are differentiated through the denominator; they are
not held fixed.

## 5. Independent continuum reference and executed qualification

The verification solves the actual tridiagonal finite resolvent. Its
continuous comparator uses the killed diffusion's Green density

\[
 R_s(x,y)=\frac{e^{\beta(y-x)/(2D)}}{Dk\sinh(kL)}
       \sinh(k\min(x,y))\sinh(k(L-\max(x,y))),
\quad k=\frac{\sqrt{\beta^2+4Ds}}{2D}.
\]

It integrates the active fields and their independent spatial/field
derivatives by quadrature. The two continuous exit transforms are

\[
 F_s(x)=e^{-\beta x/(2D)}\frac{\sinh(k(L-x))}{\sinh(kL)},
 \quad
 G_s(x)=e^{\beta(L-x)/(2D)}\frac{\sinh(kx)}{\sinh(kL)}.
\]

An additional explicit active/age unroll differentiates each actual
finite step, including the midpoint age observations and reset weights.
It checks the resolvent's clock factors and full-renewal algebra.
Central finite differences check the raw finite derivative independently.
Five offsets within each spatial cell guard against a favorable mesh
alignment. All records are in `RESULTS.json`.

## 6. Why the general feedback theorem remains separate

For a time-varying boundary, the backward equation is nonautonomous. The
fixed coefficient exponential representation in (5)--(9) no longer
represents its complete propagator. The learned velocity also changes
the active transition matrix and depends on the evolving observations.
Proving the full theorem requires uniform derivative stability and
consistency for those nonautonomous propagators, followed by the local
feedback argument; (16) cannot simply be asserted at every frozen tick.

The exact resolvent calculation supplies a rigorous reference for the
actual reset stencil, endpoint rows and FIFO, and shows that their raw
boundary gradients can converge at second order despite the divergent
individual stencil derivatives. It rules out the claim that the B3
`1/h` factor alone forces gradient divergence, while preserving the
remaining time-dependent mathematical task.
