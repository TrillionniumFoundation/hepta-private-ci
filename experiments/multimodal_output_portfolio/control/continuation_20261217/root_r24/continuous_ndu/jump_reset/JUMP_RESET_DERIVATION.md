# Continuous NDU with resets and jumps: a conditional extension

## Conclusion and scope

For a finite-rate stochastic reset, the infinitesimal variance includes the squared **whole continuation-value jump**. With the convention Gamma(V) = L(V²) - 2 V L(V), the missing term is

    integral [V(t,R^a(x,z)) - V(t,x)]² nu^a(x,dz).

A Cole–Hopf transform that cancels the diffusion gradient-square term leaves a nonlocal jump remainder. Replacing that remainder by zero changes the model except under a separately justified small-jump limit or a different, explicitly entropic preference. A predictable threshold reset or a deterministic refractory release is not automatically a Poisson reset and must not be assigned an invented nu dt intensity.

This is a new mathematical supplement with an exact finite-generator checker. It does not change J1/J2/J3/J4 source, their frozen h functions, registered objectives, observed results or historical protocol seals. It does not execute a new stochastic optimizer, a model, native code, H or refs. It adds no credit to the fixed whole-repository semantic-coverage ledger: the actual support sources cited below were already covered.

## 1. State, generator and assumptions

Let x include the joint modality state, public memory, remaining resources, refractory ages, and any shared parameters that are part of the controlled Markov state. For a fixed admissible control a, suppose a regular Markov process has the finite-activity generator

    L^a f(x)
      = b^a(x) dot grad f(x)
        + (1/2) tr[A^a(x) D²f(x)]
        + integral [f(R^a(x,z)) - f(x)] nu^a(x,dz),

where A^a = sigma^a (sigma^a)^T. The mark z describes the full joint event; R^a changes the full state, not merely a selected output label. For the displayed small-time expansions assume the relevant first/second moments, generator domains, time differentiability and uniform integrability needed for the o(dt) remainder. For an optimization limit, those remainders must be controlled uniformly over admissible actions, or the limit and supremum require a separate argument.

A compensated small-jump convention is also possible, but then its explicit truncation drift belongs in L. The linear compensation terms cancel out of Gamma. This does not eliminate requirements on second moments or the process's actual compensator.

Expanding L(V²) - 2 V L(V) directly gives

    Gamma^a(V)
      = grad V^T A^a grad V
        + integral (Delta_z^a V)² nu^a(dz),

    Delta_z^a V = V(t,R^a(x,z)) - V(t,x).

There is no factor 1/2 in this definition of Gamma. For a time-dependent V,

    E[V(t+dt,X_{t+dt}) | X_t=x,a]
       = V + dt (V_t + L^a V) + o(dt),

    Var[V(t+dt,X_{t+dt}) | X_t=x,a]
       = dt Gamma^a(V) + o(dt).

The V_t term cancels from the leading variance. Independent marginal reset rates cannot reconstruct the joint squared jump when the modalities share an event. The same joint mark and reset map must be used for both the first and second terms.

## 2. A time-consistent local recursion must specify its time scaling

For a newly registered continuous-time approximation, one possible family is

    h_dt(v) = v + dt g(v),

    h_dt(V(t,x))
       = sup_a { E[V(t+dt,X_{t+dt})]
                 - kappa Var[V(t+dt,X_{t+dt})]
                 + dt r^a(x) }.

This implies, subject to the preceding hypotheses,

    V_t + sup_a { L^a V - kappa Gamma^a(V) + r^a } - g(V) = 0.

Terminal conditions, stopping rewards, admissible controls, discounting and the public filtration remain part of the definition. This algebra alone does not prove well-posedness, convergence of a discretization, or optimality of a learned shared-parameter controller.

Order preservation is an additional requirement for a recursive control interpretation. If continuation values remain in an interval of width D and 2 kappa D <= 1, the directional derivative of CE(Y)=E Y-kappa Var(Y) is E[(1-2 kappa(Y-E Y)) Delta Y], which is nonnegative for every nonnegative perturbation along a path that remains in that interval. An increasing h_dt then preserves this order. For D=1 and kappa=1/4 this sufficient bound has a factor1/2 margin. This does not prove that a proposed continuous dynamics preserves that value interval; that invariance and the regularity of h_dt are separate obligations. Without an appropriate domain/order condition, the displayed PDE is a formal small-time expansion, not a completed comparison or dynamic-programming theorem.

The actual frozen J1 core uses h(v)=9v/8+v³/64 and kappa=1/4. It does **not** become h_dt merely by taking shorter simulation steps. At v=1/2, h(v)-v=33/512 exactly; this gap does not vanish as dt tends to zero. A future choice g(v)=v/8+v³/64 is a new family, not a reinterpretation of those old scores. [Source S6]

## 3. Exact finite-generator check and a concrete counterexample

The companion checker uses only exact fractions from the previously reviewed rational helper. It evaluates

    Q = [[-3/2, 1, 1/2],
         [1/4, -3/4, 1/2],
         [0, 0, 0]],

    V = (0, 1/4, 1),       kappa = 1/4.

All row sums and off-diagonal signs are checked. The generator formula and direct squared-jump formula independently produce

    Gamma(V) = (9/16, 19/64, 0).

For dt in {1/2,1/4,1/16,1/256,1/65536,1/1048576}, the exact stochastic kernel P_dt=I+dt Q satisfies, state by state,

    Var_{P_dt}(V) = dt Gamma(V) - dt² (Q V)²,

    [CE_{P_dt}(V)-V]/dt
      = Q V - kappa Gamma(V) + kappa dt (Q V)².

The complete 18 rows are saved; these are exact Euler-kernel identities, not a claim that I+dt Q equals the continuous-time semigroup exp(dt Q). Shift invariance and quadratic scaling of Gamma are also independently checked.

For a two-state one-way jump of rate1 from value0 to value1, Gamma=1 and the mean-variance infinitesimal rate is 1-1/4=3/4. Omitting the jump-variance term incorrectly returns1. This is a finite example with no PDE or neural approximation.

## 4. Why the pure-diffusion Cole–Hopf cancellation does not remove jumps

Fix a constant kappa>0 and write Z=exp(-2 kappa V). Define

    G_kappa(d)
      = exp(-2 kappa d) - 1 + 2 kappa d - 2 kappa² d².

For a fixed control the exact transformed equation is

    Z_t + L^a Z
        - 2 kappa Z [r^a - g(V)]
        - Z integral G_kappa(Delta_z^a V) nu^a(dz) = 0.

Under the same action set, the negative monotone transformation converts the optimization to

    Z_t + inf_a {
          L^a Z - 2 kappa Z [r^a - g(V)]
                - Z integral G_kappa(Delta_z^a V) nu^a(dz)
        } = 0.

Indeed, the expression inside this equation for each a equals
-2 kappa Z [V_t + L^a V - kappa Gamma^a(V) + r^a - g(V)].
The diffusion product rule cancels its own gradient-square term, but the exact jump chain rule contains exp(-2 kappa Delta V)-1, not its quadratic Taylor polynomial. The remainder depends on V at the reset state, equivalently on log[Z(Rx)/Z(x)]; the equation remains nonlocal. Nonlinear g and action optimization can also prevent a linear equation even in the pure-diffusion case.

Taylor's integral remainder gives

    G_kappa(d)
      = -(2 kappa d)³ / 2
        * integral_0^1 (1-s)² exp(-2 kappa d s) ds.

Thus it is nonzero for every d != 0 and has the opposite sign to d. In a particular multi-mark law positive and negative residuals may cancel, but no universal operator cancellation follows. If |d|<=M,

    |G_kappa(d)| <= (2 kappa)³ exp(2 kappa M) |d|³ / 6.

At kappa=1/4 and d=1 the remainder is exp(-1/2)-5/8<0. The checker encloses exp(-1/2) between its exact alternating Taylor partial sums through orders16 and17, verifies both enclosure endpoints, and proves the upper remainder endpoint strictly negative. It never invokes host Math.exp. The coefficient of d³ is exactly -1/48.

An entropic local certainty equivalent would instead yield the jump term

    integral [1-exp(-2 kappa Delta V)]/(2 kappa) nu(dz).

That is a different generator preference from integral[Delta V-kappa(Delta V)²]nu. In the two-state example its rate 2[1-exp(-1/2)] is strictly greater than3/4, also verified with the same exact enclosure. The difference is bounded by

    (2/3) kappa² exp(2 kappa M) integral |Delta V|³ nu(dz).

Finite O(1) jumps occur with O(dt) probability, so their third and higher cumulants are themselves O(dt). Merely shrinking dt does not make them higher order than the drift. A diffusion approximation needs a separately established vanishing third-moment/jump-size condition; no such condition is asserted for the existing Hepta reset implementations.

## 5. Cashflows, martingale representation and predictable resets

If a marked reset also pays a random cashflow c^a(x,z), the relevant jump in value-plus-cashflow is Delta V+c. Its mean and variance contributions use

    integral (Delta V+c) nu,
    integral (Delta V+c)² nu,

including the cross term. Replacing the second expression by separate output and fee variances loses their covariance.

For a Markov BSDE representation of the no-jump-cashflow equation, the noise integrands are both

    Z_B = sigma^T grad V,
    K(z) = V(t,R(x,z)) - V(t,x).

Under a valid martingale representation and square-integrability assumptions one writes

    dY_t = -f(t,Y_t,Z_B,K,a) dt
           + Z_B dW_t + integral K(z) compensated_N(dt,dz),

    f = r^a - g(Y) - kappa (|Z_B|² + integral |K(z)|² nu^a(dz)).

The Brownian integrand alone is insufficient when the filtration contains additional jump noise. The actual NDU/FBSDE specification already requires an adequate martingale representation or the missing orthogonal martingale, and treats structural surgery as a new field/state domain needing transport or a new epoch. These requirements remain; this supplement does not assume them away. [Source S5]

A known deterministic reset at an announced intervention time has zero conditional transition variance given the full pre-intervention state and selected intervention. It is handled by an impulse operator or a reset boundary condition; refractory age may have to be included in x. A random reset mark at such an event would need its own conditional kernel and immediate recursion, not an invented absolutely continuous Poisson intensity.

The pathwise quadratic variation of a jump process includes squared jumps, including predictable jumps. That pathwise statement is not a license to put every deterministic or predictable finite-variation reset into a martingale variance density nu dt. Boundary local time and matching conditions also require their own analysis.

The stationary verification document gives a relevant exact alternative: a fixed-environment reflected diffusion, an impulse cost K, and deterministic refractory delay tau with

    M V(x) = -K + exp(-r tau) V(reset),

plus an explicit refractory-state extension and release matching. Its value-minus-cost intervention inequality and derivative matching, not a fictitious Poisson risk term, produce that verification. It fixes the diffusion/reset/payoff environment. Moving the learned boundary while recalibrating costs is not a proof of global optimality for one unchanged control problem; the document explicitly limits that scope. [Source S4]

## 6. What the actual source implements

S1, continuous_time.rs, is clock/profile metadata and interval planning for value kernels, population grids and refractory ages. It explicitly does not claim to implement the numerical transition kernel. Its presence therefore cannot establish the stochastic assumptions used above.

S2, hcsn_pen_phase.rs, advances a held-drive threshold/reset cell by an analytical hit time and a reset evolution over the remaining interval. Its drive and public input determine that local update. The filtered spike output is not an observed random-hazard contract. This source uses its own f32/FMA arithmetic, independent of the new integer head backend.

S3, hcsn_qvi.rs, evolves a full active-population/refractory-age law with an escape ledger. It checks total mass, positivity and finite fields. law_step performs an explicit active-grid update, deposits boundary-killed mass into the age queue, shifts that queue, releases old age mass and records top escape. These are deterministic updates of a probability law conditional on the input, not a sampled Poisson reset of the entire controller state. The law state, age and escape ledger cannot be replaced by one scalar hazard without a separate equivalence proof. Its Call/Risk quantities are local observables feeding class logits; they are not already the user's complete global recursive NDU solver.

Consequently the required next implementation contract is specific: identify which reset events are exogenous marked jumps, which are controlled impulses, and which are deterministic updates of a represented population law. Give each its real joint transition and cashflow semantics. Only then select the corresponding generator, impulse operator or deterministic state update. [Sources S1-S4]

## 7. Simultaneous multimodal allocation and cross-modal jump covariance

For a true simultaneous allocation a=w, all relevant dynamics and constraints must see the same weight vector: b^w, sigma^w, R^w, nu^w and any event cost c^w. Shared theta remains shared; conditioning on a state does not grant independent parameters to each branch.

For a linear jointly held output Y=w^T X, the continuous and jump quadratic variation contributes

    w^T [A + integral d(z)d(z)^T nu(dz)] w.

The jump second-moment matrix is the relevant instantaneous covariance density. For nonzero conditional mark means it should not be replaced by the centered mark covariance alone: random event arrival itself contributes variance. The checker uses zero-mean marks, so the two matrices coincide in its explicit examples.

All three examples have unit event rate, each modality's mark equal to +/-1/4, and identical marginal second moment1/16. Four equal simultaneous shares give:

| Joint law | Uniform jump Gamma | Any one vertex Gamma |
| --- | ---: | ---: |
| 16 independent equiprobable signs | 1/64 | 1/16 |
| One common sign across all four | 1/16 | 1/16 |
| Paired signs (+,-,+,-) or the negative | 0 | 1/16 |

Every joint mark probability, zero mean, covariance entry and quadratic-form equality is checked exactly. A base level1/2 keeps all example output values in[0,1]. These are mathematical examples of the missing joint contract, not a rerun or re-registration of the finite J3/J4 benchmark.

Where differentiability and dominated differentiation hold, the jump contribution to a frozen-state Hamiltonian satisfies, for d^w=V(R^w x)-V(x),

    partial_wj integral[d^w-kappa(d^w)²]nu^w
      = integral(1-2kappa d^w) grad V(R^w x) dot partial_wj R^w nu^w
        + integral[d^w-kappa(d^w)²] partial_wj nu^w.

For a measure derivative the second integral is interpreted against that signed derivative measure; it is not a guessed pointwise density. Include event-cost derivatives when c is part of the jump. Resource constraints and KKT conditions are additional. A stationary KKT solution is only a candidate unless concavity/global comparison is established; none of this gives a global optimizer over the shared neural parameter ball.

## 8. Reproduction and open implementation work

Run verifyJumpNduSupplement(makeBinary32Oracle) using the frozen source and rational helper listed in the delivery map. It returns205 exact checks and the complete result, including all18 small-time rows, the strict exponential enclosure, and all three joint covariance matrices. The general identities in Sections1-7 are proofs, not claims of exhaustive numerical enumeration.

The implementation work still open is: one explicit joint generator/impulse contract; its public-state and filtration sufficiency; integrability and well-posedness; a correctly scaled new local utility family; a consistent numerical scheme with probability/mass/variance bounds; and actual training/inference integration. These cannot be closed by the finite algebra checker or by the existing threshold-cell source alone.

## Pinned actual-source map

All private repo files below are from the fixed snapshot22e9f7df460818ba9aaeadd0e08961ca1e81abda, except S6 which is the already frozen J1 scientific core. The associated machine-readable source map records exact bytes and hashes.

- S1: continuous_time.rs, Git03b25e51dc4025824b7ad95ad2c66148bda1eb44, whole17052-byte source read.
- S2: hcsn_pen_phase.rs, Git74946f3a54486a8d9f191001baa418d0e1bd1ea7, whole7863-byte source read.
- S3: hcsn_qvi.rs, Git2494aed61430e9b3b712dd669d8b1e8de253cc67, whole18313-byte source read.
- S4: stationary verification document, Gitde40037a9ebff0cc26dc003469ae026d3343b4fb, whole10444-byte document read.
- S5: NDU_FBSDE_SPEC.md, Gitd7ecc62df03eb1cf9456787b5cc7d916c414b258,32126-byte document; scoped reread of martingale representation, state surgery and jump/epoch passages, not a new whole-document audit.
- S6: frozen J1 core, Git7df2baa1e8daac7fb930845b40462c78b96fcb2e; previously whole-source reviewed, h/CE definitions reconfirmed here.
