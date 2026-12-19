# Genuine continuum first derivatives on a strict first-window subdomain

## 1. Proved subdomain and exclusions

This result concerns the continuous finite-corridor law underlying the
current `qvi` temporal model. It gives genuine Fréchet derivatives of its
boundary feedback with respect to the **68 feedback parameters** and its
deterministic input path on a sufficiently short first window. The 68
parameters are the 20 lower input weights, 8 biases, 16 raw local gains,
and 24 admitted boundary links. The eight initial-boundary parameters are
held fixed here; the 80 readout weights and 10 offsets have the separate
direct sensitivities described previously.

The hypotheses are:

- Fixed Brownian drift \(\mu\in\mathbb R\), volatility \(\sigma>0\), fixed discount and
  reward parameters, finite corridor length \(L\), and \(\tau>0\).
- A fixed initial boundary vector strictly inside its admissible compact
  interval, and initially all mass active at the fixed physical point
  \(a\), uniformly inside every admissible corridor.
- **No initial refractory mass and a strict horizon \(0<H<\tau\).**
  Thus no reset release takes place during the window.
- Fixed finite reference parameters and a bounded deterministic reference
  input. A small open neighborhood of these parameters and inputs is used
  for differentiability. Piecewise-C1 inputs are included, but the chosen
  input Banach space is \(L^\infty\), so its domain is genuinely open.
- A sufficient small-window operator bound \(Q_2(H)<1\), given below.
  For any finite reference gains and links such a positive window exists.

The theorem does not cover hidden sensitivities after reset releases,
initial-boundary sensitivities, or convergence of finite-grid hidden
autograd gradients. Those are not inferred from the successful numerical
four-grid adjoint checks. This is a concrete first-window result with a
linear response equation and a well-defined continuum adjoint.

## 2. Spaces, coordinates, and the fixed path functional

Use the velocity Hilbert space

\[
 \mathcal H=L^2([0,H];\mathbb R^8),
 \qquad \|v\|_{\mathcal H}^2=\sum_i\int_0^H|v_i(t)|^2dt,
\]

and the input Banach space
\(\mathcal X=L^\infty([0,H];\mathbb R^5)\), with essential-supremum
norm. The feedback parameters belong to an open subset of
\(\mathbb R^{68}\). For a deterministic candidate velocity,

\[
 b_v(t)=b_0+\int_0^t v(s)ds.
\]

The integration map sends \(L^2\) continuously into continuous paths;
\(\|b_{v+w}-b_v\|_\infty\leq\sqrt H\|w\|_2\). Work in a small
open \(L^2\) neighborhood of the actual solution velocity so that the
boundary path remains in a compact admissible interval. The reference
solution is bounded by the earlier forward theorem; nearby candidate
velocities need only be in \(L^2\) for the likelihood calculation. Any
self-consistent solution of the bounded boundary scheduler is again
bounded.

For one cell, its relative-coordinate background path is

\[
 Y_t=z_0+\int_0^t(\mu-v(s))ds+\sigma W_t,
 \qquad z_0=a-b_0\in(0,L).
 \tag{1}
\]

Define \(T\) and the lower/upper exit mark as fixed functionals of this
path's first exit from \((0,L)\). The background path may be continued
after exit solely to define likelihoods; the physical law still remains
refractory or escaped. Because \(H<\tau\), the cell cannot reactivate.

At time \(t\), each observable can be written as a bounded measurable
functional \(F_k(t,Y_{[0,t]};b_v(t))\), \(k=C,R\):

- If \(T>t\), use the active relative-position field.
- If the lower exit occurred at \(T\leq t\), use the age field at
  remaining time \(\tau-t+T\).
- If the upper exit occurred, use zero.

For a fixed path, the phase and hitting time in this expression do not
depend on the final argument \(b\). Only the analytic field does. On the
admitted compact boundary interval these fields have uniformly bounded
first and second derivatives in that final argument. Path discontinuity
of the hit/exit functional is not replaced by a surrogate derivative.

## 3. Exact deterministic-drift likelihood identity

Let \(\mathbb P_v\) be the law in (1). For a deterministic
\(w\in L^2(0,H)\), put

\[
 S_t(w)=-\frac1\sigma\int_0^t w(s)\,dW_s,
 \qquad q_t(w)=\frac1{\sigma^2}\int_0^t w(s)^2ds,
\]

\[
 Z_t(w)=\exp\{S_t(w)-q_t(w)/2\}.
 \tag{2}
\]

The minus sign is required: replacing \(v\) by \(v+w\) changes the
relative drift from \(\mu-v\) to \(\mu-v-w\).

The deterministic-drift change of measure can be checked directly without
assuming smooth hitting functionals. The stochastic integral in (2) and
any finite vector of Brownian coordinates are jointly Gaussian. Exponential
tilting gives \(\mathbb E_vZ_H=1\), and under density \(Z_H\),
\(W_t+\sigma^{-1}\int_0^t w\) has the finite-dimensional distributions
and continuous paths of Brownian motion. Hence \(Y\) has drift
\(\mu-v-w\). Equality first for cylinder events and then for bounded
measurable path functionals establishes

\[
 m_k(v+w)(t)=\mathbb E_v\left[
 Z_t(w)\,F_k(t,Y;b_v(t)+Jw(t))\right],
 \quad Jw(t)=\int_0^t w(s)ds.
 \tag{3}
\]

This argument is a deterministic Gaussian change-of-measure proof. It
does not compare path measures with different initial points: \(z_0\)
is fixed. It also does not move a reset injection point, because there is
no release in this window.

## 4. Fréchet derivative and a uniform remainder

Differentiating (3) gives the true moment derivative

\[
 \boxed{(D_vm_k[v]w)(t)
 =\mathbb E_v[\partial_bF_k(t,Y;b_v(t))]Jw(t)
 -\frac1\sigma\mathbb E_v\left[
 F_k(t,Y;b_v(t))\int_0^t w(s)dW_s\right].}
 \tag{4}
\]

Both terms are needed. The first changes the analytic current-boundary
field; the second changes the law. The first term alone is a frozen-law
derivative and the second alone misses the current-boundary dependence.

Here \(F_b\) holds the **relative path \(Y\)** fixed, not the physical
active position. In particular the active Call has direct derivative zero,
and active risk differentiates its amplitude only. The shift of the
relative position is already included in the score term. Adding a second
physical-coordinate spatial derivative to \(F_b\) would double-count
that effect. Physical initial/reset point \(a\) stays fixed throughout.

Here is a direct uniform remainder check. Since \(S_t\) is Gaussian
of variance \(q_t\),

\[
 \mathbb E(Z_t-1)^2=e^{q_t}-1,
 \quad
 \mathbb E(Z_t-1-S_t)^2=e^{q_t}-1-q_t
                       \leq\tfrac12q_t^2e^{q_t}.
\]

Also \(\|Jw\|_\infty\leq\sqrt H\|w\|_2\). Taylor's formula for
the field in its compact boundary argument, followed by Cauchy–Schwarz,
therefore bounds the remainder in (3) after (4) by
\(C\|w\|_2^2\), uniformly in \(t\leq H\), for \(w\) in a fixed
small neighborhood. This proves Fréchet, rather than merely directional,
differentiability of
\(m_k:\mathcal H\to L^\infty(0,H)\).

Continuity of the derivative follows from the same Gaussian identity at
nearby reference drifts and uniform continuity of the field derivatives.
Equivalently, the second mixed variation is

\[
 \mathbb E_v\left[
 F_{bb}Jw_1Jw_2+F_bJw_1S_t(w_2)+F_bJw_2S_t(w_1)
 +F\{S_t(w_1)S_t(w_2)
       -\sigma^{-2}\!\int_0^t w_1w_2\}\right],
\]

which is uniformly bounded by a constant times
\(\|w_1\|_2\|w_2\|_2\). No spatial derivative of a hitting time
appears in this proof.

Let \(|F_k|\leq B_{0k}\) and \(|F_{k,b}|\leq B_{1k}\). As an
operator from \(L^2\) to \(L^2\), (4) satisfies

\[
 \|D_vm_k[v]\|_{2\to2}
 \leq B_{1k}H+\frac{B_{0k}\sqrt H}{\sigma}.
 \tag{5}
\]

The integration operator has norm at most \(H\); the score estimate uses
\(\mathbb E(\int_0^t w\,dW)^2=\int_0^t w^2\), followed by time
integration. For the current normalized fields one can take
\(B_{0C}=B_{0R}=1\),
\(B_{1C}=q/(rC(L))\), and
\(B_{1R}=\kappa/[2(1-\delta)]\). The active Call has no direct
relative-coordinate \(b\) dependence; its age part supplies the first
Call bound. The risk bound is deliberately conservative.

## 5. Differentiable continuum feedback solution

Write the target drive as

\[
 z_i(t)=d_i(t;\theta,x)-g_{Ci}m_{Ci}(t)+g_{Ri}m_{Ri}(t)
                    +\sum_jL_{ij}\widetilde b_j(t),
 \quad \widetilde b=2(b-B_-)/w_B-1,
\]

where \(w_B=B_+-B_-\). Define the velocity map

\[
 (\Psi(v,\theta,x))_i(t)
 =\alpha\{B_-+w_B\operatorname{sigmoid}(z_i(t))-b_{v,i}(t)\}.
 \tag{6}
\]

The field and likelihood result makes \(\Psi\) locally C1 from
\(\mathcal H\times\mathbb R^{68}\times\mathcal X\) to
\(\mathcal H\). Although a general nonlinear superposition map need
not be Fréchet differentiable from \(L^2\) to \(L^2\), that pitfall
does not apply here: the velocity first maps smoothly into **bounded**
boundary and moment paths, and sigmoid is applied in \(L^\infty\).
The input is also varied in \(L^\infty\), not an unrestricted spike-like
\(L^2\) input neighborhood.

Let \(G_C=\max_i g_{Ci}\), \(G_R=\max_i g_{Ri}\), and use the
Euclidean matrix operator norm \(\|L\|_2\). From (5), a sufficient
bound for \(\mathcal A=D_v\Psi\) is

\[
 \boxed{Q_2(H)=\alpha H(1+\tfrac12\|L\|_2)
 +\frac{\alpha w_B}{4}\left[
 G_C\left(B_{1C}H+\frac{B_{0C}\sqrt H}{\sigma}\right)
 +G_R\left(B_{1R}H+\frac{B_{0R}\sqrt H}{\sigma}\right)
 \right]<1.}
 \tag{7}
\]

Every finite set of gains and links admits sufficiently small \(H<\tau\)
with this property. The inequality can be maintained in a small open
parameter/input neighborhood. In a sufficiently small velocity ball the
fields remain in their admitted boundary domain.

The known forward solution obeys \(v=\Psi(v,\theta,x)\). Since
\(\|\mathcal A\|<1\), \(I-\mathcal A\) is invertible by its
Neumann series. Local contraction gives continuous dependence on
\((\theta,x)\); Taylor expansion of the fixed-point equation and this
inverse gives the Fréchet derivative

\[
 \boxed{\delta v=(I-\mathcal A)^{-1}
       \{D_\theta\Psi\,\delta\theta+D_x\Psi\,\delta x\},
 \qquad \delta b=J\delta v.}
 \tag{8}
\]

For completeness, one can obtain (8) directly: a common contraction ball
first bounds \(\|\delta v\|\) linearly by the parameter/input change.
Subtracting the first-order terms leaves an \(o(\|\delta\theta\|+
\|\delta x\|_\infty)\) remainder; multiplication by
\((I-\mathcal A)^{-1}\), of norm at most \(1/(1-Q_2)\), gives the
claimed derivative. Continuity of \(D\Psi\) gives continuity of the
solution derivative. This is the implicit differentiability argument in
the declared Banach spaces.

## 6. Explicit linear response and a continuum adjoint

Set \(s_i(t)=\alpha w_B\operatorname{sigmoid}'(z_i(t))\), and let
\(\mathcal M_{ki}=D_vm_{ki}\), acting on that cell's velocity
variation. Then

\[
 (\mathcal A w)_i
 =-\alpha Jw_i+s_i\left[
 \frac2{w_B}\sum_jL_{ij}Jw_j
          -g_{Ci}\mathcal M_{Ci}w_i+g_{Ri}\mathcal M_{Ri}w_i\right].
 \tag{9}
\]

This is a bounded causal linear operator on \(\mathcal H\). Its score
part has a deterministic square-integrable kernel. Indeed, for fixed
\(t\), the functional
\(-\sigma^{-1}\mathbb E[F_t\int_0^t w,dW]\) is a bounded linear
functional on \(L^2(0,t)\), with norm at most \(B_0/\sigma\).
Its Hilbert-space representer \(k(t,\cdot)\) can be chosen jointly
measurable, for example by expansion in a countable orthonormal basis;
\(\int_0^H\|k(t,\cdot)\|_2^2dt\leq HB_0^2/\sigma^2\).
It is supported on \(s\leq t\). Thus, writing
\(B_k(t)=\mathbb E[F_{k,b}(t)]\),

\[
 \mathcal M_kw(t)=B_k(t)\int_0^t w(s)ds
                         +\int_0^t k_k(t,s)w(s)ds,
\]

\[
 (\mathcal M_k^*p)(s)=\int_s^H[B_k(t)+k_k(t,s)]p(t)dt.
 \tag{10}
\]

No existence of a pointwise Malliavin derivative of the hit time is
assumed. The representer is the first Gaussian-chaos projection of the
bounded observable; (10) is an operator identity, not a closed elementary
kernel formula or an already implemented fast algorithm.

Let a smooth loss on boundary terminal/time-average features have velocity
gradient \(g\in\mathcal H\). Such a gradient exists because boundary
evaluation after \(J\) and boundary time averages are bounded linear
functionals of velocity. Solve

\[
 (I-\mathcal A^*)\lambda=g.
 \tag{11}
\]

The solution is unique and \(\|\lambda\|_2\leq\|g\|_2/(1-Q_2)\).
For the actual normalized upper-boundary features, if the loss cotangents
are \(a_i^{\rm mean},a_i^{\rm final}\), its explicit seed is
\(g_i(s)=2[a_i^{\rm final}+(1-s/H)a_i^{\rm mean}]/w_B\) for upper
cells and zero for lower cells. Writing \(p_i=s_i\lambda_i\), the
operator in (11) can be expanded as

\[
 \mathcal A^*\lambda
 =J^*\{-\alpha\lambda+(2/w_B)L^Tp\}
       -\operatorname{diag}(g_C)\mathcal M_C^*p
       +\operatorname{diag}(g_R)\mathcal M_R^*p.
\]

Then the loss derivative is

\[
 D\mathcal L[\delta\theta,\delta x]
 =D\mathcal L_{\rm direct}[\delta\theta,\delta x]
  +\langle\lambda,D_\theta\Psi\delta\theta+D_x\Psi\delta x\rangle.
\]

For \(p_i=s_i\lambda_i\), the concrete feedback-parameter terms are

\[
 \partial_{\mathrm{bias}_i}\mathcal L=\int p_i,
 \quad
 \partial_{L_{ij}}\mathcal L=\int p_i\widetilde b_j,
 \quad
 \partial_{W_{i\ell}}\mathcal L=\int p_i x_\ell
 \quad(i\text{ lower}),
\]

\[
 \partial_{\gamma_{Ci}}\mathcal L
   =-\operatorname{sigmoid}(\gamma_{Ci})\int p_i m_{Ci},\qquad
 \partial_{\gamma_{Ri}}\mathcal L
   =\operatorname{sigmoid}(\gamma_{Ri})\int p_i m_{Ri},
\]

where \(g_C=\operatorname{softplus}(\gamma_C)\) and similarly for risk.
Only the admitted 24 boundary links are varied. The input gradient has
the \(L^2\) representative

\[
 (\nabla_x\mathcal L)_\ell(t)
       =\sum_{i\text{ lower}}p_i(t)W_{i\ell}.
\]

These are continuum derivatives on this first window, with the law response
included through (4) and (11). Omitting that response would give a
different gradient.

## 7. Exact remaining obstacles

1. **Initial boundary.** Changing \(b_0\) while physical initial state
   stays \(a\) changes relative initial point \(z_0=a-b_0\). Such
   path laws have different deterministic starting points. Formula (3)
   cannot compare them. Merely replacing \(Jw\) by
   \(\delta b_0+Jw\) in (4) would miss this initial-margin derivative.
2. **After the first delay.** A later cohort is injected at
   \(a-b(s)\), and its birth measure depends on earlier hit times.
   Both dependencies must be differentiated. The first-window likelihood
   does not prove those moving-reset and renewal derivatives.
3. **Near-wall restart laws.** Subsequent law slices have near-wall
   density. Any extension must either track original positive-gap birth
   cohorts or establish the required kernel/source estimates for that
   density. It may not replace every restart law by \(\delta_a\).
4. **Long horizons and numerical adjoints.** The short-window inverse
   bound is not an all-time gradient bound. Continuum hidden
   differentiability on a larger domain and convergence of FV adjoints
   remain separate questions. The real four-grid numerical adjoint
   evidence is consistent with convergence but is not substituted for
   either proof.

The Gaussian likelihood proof, operator norm, and adjoint establish a
nonempty, explicit differentiable continuum subdomain. They do not claim
closure of the excluded parameters, delayed resets, or the entire
training problem.
