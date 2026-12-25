# Finite direct gain edit and its numerical boundary contract

This note specializes the supplied-target construction in
`../hcsn_direct_edit_with_trainable_gains.md`. The cost generator, shape,
reset and delay remain fixed. Every linear controller coefficient, the
constant term and both normalized gains are edited. Internal targets are
given; no rule for obtaining them from external labels is established here.

## Finite constrained optimum

Let D=[H B] and lambda>0. D^T D+lambda I is positive definite even for
rank-deficient H. Eliminating w with A=H^T H+lambda I gives the positive
Schur complement

    S=B^T(B-H A^-1 H^T B)+lambda I,
    t=B^T(z-H A^-1 H^T z).

The unique optimum over the closed gain triangle lies either at its free
interior optimum or on an edge. An edge has a strictly positive quadratic
curvature, so its clipped one-dimensional stationary point is its unique
minimum; endpoints include all three vertices. Evaluating these at most
four feasible candidates with the full original objective finds the joint
optimum and w=A^-1 H^T(z-Bu). The candidate never constructs A^-1 or an
n-by-n projection matrix. The independent reference instead solves full
active-set KKT systems, so it does not reuse the Schur calculation.

## Bounds over the fixed negative-threshold domain

For c in [cl,ch] below zero, the frozen particular solution is

    E(c)=b0 exp(c)+Aminus exp(-gamma c)+Bplus exp(eta c)+fminus/r.

Thus Q=E''+gamma E'=(1+gamma)b0 exp(c)+eta(eta+gamma)Bplus exp(eta c).
The positive first term is bounded below at cl. When the coefficient of
the second term is nonnegative it may be omitted; otherwise its most
negative value is at ch. This gives the q_raw in the protocol. It must be
positive on the declared case before any use. rho is decreasing with c,
so rho(ch)>0 is its lower bound. For x>=xmin,

    N <= exp(-gamma*(xmin-ch))/rho(ch),
    |N_K| <= gamma^2*N_bound/(rho(ch)^2*q_raw),
    |(b0 exp(c))_K| <= b0 exp(ch)*gamma/(rho(ch)*q_raw).

The candidate adds fixed factors of two, and the independent high-precision
evaluation checks each final returned bound in the required direction.
The float rho intermediate is not itself advertised as outward rounded.
These inequalities are analytical over the domain, while the comparisons
of transcendental constants are finite precision, not interval enclosures.

With the actual stored positive gains and stored sigmoid range, let

    q_actual=(Delta_K/4)*(g_E*N_max+g_N*M_N).

An independently verified outward q_safe>=q_actual, q_safe<1 gives a
contraction of the exact model T on the wide cost interval. The narrow
sigmoid range is contained in this interval, ensuring an invariant set.
This statement does not assert the composite floating-point inverse is
itself contractive. All points used below must belong to this same domain.

## The residual bridge to the returned boundary

Let K_star be the exact-model cost at a supplied c_target and let the exact
binary-controller target logit error be e_true. By sigmoid Lipschitzness,

    |T(K_star)-K_star| <= L_kappa*|e_true|,
    L_kappa=Delta_K/4.

The design residual e_design differs from e_true by delta_e, which includes
all target construction and parameter materialization differences. Therefore
L_kappa*(|e_design|+|delta_e|) is a conservative target residual bound.

At the returned cost K_hat the numerical inverse supplies c_ret and the
numerical controller G_num(K_hat). Define K_eff=K_exact(c_ret),
eps_ret=|K_eff-K_hat|, eps_forward=|T(K_eff)-G_num(K_hat)| and
r_fp=|K_hat-G_num(K_hat)|. For K_eff,

    |K_eff-K_star| <= eps_ret+eps_forward+r_fp
                     +q_safe*|K_eff-K_star|
                     +L_kappa*(|e_design|+|delta_e|).

For K_hat use |K_eff-K_star|<=eps_ret+|K_hat-K_star| in the controller
comparison; the eps_ret coefficient becomes q_safe. The common coefficient
one used in the protocol is therefore valid for both costs. Dividing by
1-q_safe gives E_cost. Since the true boundary is Lipschitz with bound M_b,

    |B_returned-b0_exact exp(c_target)|
    <= M_b*E_cost+|B_returned-b0_exact exp(c_ret)|.

The last complete discrepancy includes boundary, exponential and product
materialization. It is not restricted to rounding b0. The protocol bounds
each numerical contribution separately and directly compares the returned
cost with an independent high-precision edited fixed point as well.

The exact edited fixed point's target bound is
L_kappa*|e_true|/(1-q_safe). The saved independent oracle root has a tiny
nonzero residual, explicitly divided by 1-q_safe in the numerical check.
Nonzero ridge fit error is expected and is not a root-solver failure.

## Limits of the construction

Zero backward calls follow from finite linear algebra and scalar root
solving, not from free target construction or free inference. No timing
advantage over BP is measured. Financial-shape updates, unknown useful
internal targets, generalization, nonstationary input semantics and global
constraints for an arbitrarily edited recurrent circuit remain separate
problems. Finite raw gain logits are exported, but only the normalized-gain
runtime is exercised here; no unfrozen network adapter is implicitly covered.
