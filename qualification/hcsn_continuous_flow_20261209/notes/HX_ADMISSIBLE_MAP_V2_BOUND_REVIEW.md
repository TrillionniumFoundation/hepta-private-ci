# Independent analytical review of the proposed v2 materialization bound

Reviewer: `/root/editing_literature`, 2026-12-10 UTC.

This reviews the proposed new sufficient family and error bounds before its
numerical execution. It does not change or relabel v1 and does not yet review
the v2 implementation. No candidate or oracle is evaluated here.

## 1. New family and three-coordinate derivatives

Let

\[
\chi=\frac{\sqrt{1+n_C^2}}{1024}>0,
\qquad \zeta_{\rm eff}=\zeta+C\chi,
\qquad \beta=\frac{1023}{1024}.
\]

Use the original positive family with `zeta_eff` in place of `zeta`, and
multiply the recovery coordinate by the additional factor beta. This is a
different family at the same original input coordinates; it is not a more
accurate implementation of the identical v1 function.

For the declared derivatives at fixed physical shape, `chi` is constant. A
safe implementation retains `x=zeta/C` and replaces `u,v` by `u+chi,v+chi`.
Then `v_new-u_new=n_C`, so the same cancellation-reduced alpha_x expression
holds with the shifted `pbar,n` and the extra beta factor. In particular,

\[
P_C=m(u+\chi)/J,\quad N_C=v+\chi,
\quad P_\zeta=m/J,\quad N_\zeta=1.
\]

The remaining alpha chains are `alpha_C=-(x/C)alpha_x`,
`alpha_zeta=alpha_x/C`, with beta included in both alpha_x and the logit
derivative. The previously reviewed complete b/R chains remain applicable.
Homogeneity under simultaneous scaling of C and zeta is preserved.

**Implementation warning identified before execution:** if the code instead
uses `x_eff=zeta_eff/C=x+chi`, then its C derivative is
`-(x_eff-chi)/C`, not `-x_eff/C`. The latter would omit the `C*chi` path and
give an incorrect Jacobian.

## 2. Numerator error amplification

The new numerator satisfies `N=zeta+C(v+chi)>C*chi`. Since

\[
(P/m)J=N-Cn_C,
\]

its relative sensitivity to a separately materialized P obeys

\[
\kappa_N=\frac{(P/m)J}{N}
\le 1+\frac{\max(0,-n_C)}{\chi}<1025.
\]

The original financial shape and C are fixed in this statement. Let e_P bound
the **total** relative error of the actual materialized P versus the ideal new
family. It includes fixed-moment approximation and evaluation as well as final
binary rounding. Then `|delta N|/N <= d=1025*e_P`. A claim based only on one
rounding ULP would be insufficient, as the preserved v1 evidence demonstrates.

## 3. Boundary and recovery error

Let `e_alpha<1` bound the total relative alpha error and define

\[
w=\frac{\alpha I_G}{mA_0+\alpha I_G}\in(0,1).
\]

Writing the signed relative errors as epsilon_N and epsilon_alpha,

\[
\frac{b_{\rm mat}}b=\frac{1+\epsilon_N}{1+w\epsilon_\alpha},
\quad
\frac{R_{\rm mat}}R=
\frac{(1+\epsilon_\alpha)(1+\epsilon_N)}{1+w\epsilon_\alpha}.
\]

Therefore the proposed boundary bound is correct, and the following recovery
bound is tighter than separately applying a triangle inequality to alpha*b:

\[
e_b\le\frac{d+e_\alpha}{1-e_\alpha},
\qquad
e_R\le\frac{(1+e_\alpha)d+e_\alpha}{1-e_\alpha}.
\]

These control the separately materialized financial formula using the same
exact physical moments. An independently approximated downstream kernel may
add its own numerical error; this bound does not silently absorb an unmeasured
second kernel error.

## 4. Sufficient preservation of the materialized domain

The ideal modified family satisfies `alpha<beta` and `R<beta*M_h`, where
`M_h=p*g/(p+g)`. For `e_P<1`, materialized `p_mat>= (1-e_P)*p` and fixed g give

\[
(M_h)_{\rm mat}\ge(1-e_P)M_h.
\]

This follows by monotonicity of the harmonic function and
`h((1-e_P)p,g) >= (1-e_P)h(p,g)`. Consequently all of the following are
sufficient conditions:

\[
d<1,\quad e_\alpha<1,\quad
\beta(1+e_\alpha)<1,\quad
\beta(1+e_R)<1-e_P.
\]

They imply positive materialized numerator and boundary, `0<alpha_mat<1`,
and even the stronger

\[
0<R_{\rm mat}<(M_h)_{\rm mat}<\min(p_{\rm mat},g),
\]

not just the original conservative minimum bound. These are sufficient
inequalities, not a floating-point statement without bounds on e_P/e_alpha.
Finite empirical error gates and their measured margins remain necessary.

## 5. Pressure-case correction accepted before v2 execution

The old `alpha_rounds_to_one` input is not necessarily a rejection under this
new family: the positive numerator floor and explicit beta margin remove the
old reason for failure. The reviewer flagged this before implementation/run.
The coordinating agent accepted retaining all four coordinates with a new
predeclared expectation: one admitted stabilization diagnostic and three
underflow/overflow refusals. No artificial logit cutoff should be introduced
merely to reproduce four old refusals. The v1 four-refusal evidence remains
unchanged. A pressure admission is still separate from the 45 main numerical
qualification points unless its own full derivative gates are added in advance.

The analytical bounds and derivative chain are approved. Implementation and
saved numerical evidence require separate pre-/post-execution review.
