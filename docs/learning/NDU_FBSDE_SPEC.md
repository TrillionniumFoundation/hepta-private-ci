# NDU forward-backward implementation specification

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0  
**Specification:** `ALG-NDU-FBSDE`  
**Bound modules:** `objective.compiler`, `utility.ndu`, `intelligence.control`  
**Documentation state:** `closed` for the enumerated specification requirements only  
**Implementation state:** not implied

## 1. Scope, ownership and non-claims

`utility.ndu` owns bounded preference and recursive-utility projections for system, domain, agent and episode subjects. `objective.compiler` supplies immutable goals, legal action classes and hard constraints. `intelligence.control` composes owner ports, not a replacement store, trainer or execution spine. An organ contributes supported consequences; emitting a score does not make an organ, database row or neuron an NDU subject.

This specification defines a deterministic implementation baseline and a separately qualified stochastic candidate. It does not establish dynamic-preference efficacy, production activation, biological equivalence, or autonomous software evolution. The four-level hierarchy, event sourcing and deployment controls are Hepta engineering extensions. `docs/evidence/CLAIMS.json` and current independent evidence govern capability claims.

Existing exported deterministic primitives in `codex-rs/hepta-ndu/src/lib.rs` include `evaluate_candidates`, `solve_preference_target`, `validate_staged_updates`, `evaluate_recursive_utility` and `mul_q32_ties_even`. Reuse compatible primitives and add owner-scoped adapters; a symbol inventory proves neither a real consumer nor an implemented stochastic solver.

### Engineering scope: theory, System 1 and System 2

NDU guides a multiscale architecture without requiring every DecisionCell to solve
a full FBSDE. System 1 is the Laya-backed (or compatible) Neuron/Intuition
substrate, including state and bounded preference/action heads. System 2 supplies
recursive valuation, credit and control optimization. A cell is an optimization
unit of a registered system/domain/agent/episode subject, not a new subject enum.
Organs can coordinate local critics; local inference must not wait on a global
System 2 service. These are Hepta implementation choices, not additional theorems
of the cited NDU papers. Existing deterministic and stochastic native profiles
retain their meanings and compatibility boundaries.

## 2. Symbols, dimensions, units and normalization

| Symbol | Meaning | Pilot bound | Representation |
|---|---|---:|---|
| `s` | subject | system/domain/agent/episode | scoped identifier |
| `k` | event boundary | monotone `u64` | exact integer |
| `dt_k` | logical duration | 1 ms to 3600 s | integer microseconds |
| `P_k` | latent preference | dimension <=64, [-1,1] | signed Q32 |
| `O_k` | approved observations | dimension <=256 | normalized Q24 |
| `COST_k` | resource consumption | dimension <=32 | nonnegative Q32 |
| `R_k` | bounded risk state | dimension <=32, [0,1] | Q32 |
| `A_k` | legal action descriptor | dimension <=128 | typed bounded encoding |
| `M^P,M^U` | martingale drivers | each dimension <=32 | increment manifest |
| `U_k` | recursive utility | dimension <=8 | bounded Q32 |
| `Z_k` | utility noise sensitivity | utility x driver dimensions | bounded Q24 |
| `Sigma_k` | conditional increment covariance | driver x driver dimensions | declared numeric profile |
| `B_k` | utility/increment conditional cross moment | utility x driver dimensions | declared numeric profile |

Normalization, units, feature order, clipping locations, scales and conditional-moment conventions belong to immutable artifacts bound into `RunStartSnapshotV1`. `COST_k` is not the covariance matrix. Convert microseconds to the declared solver time unit with checked arithmetic; never silently treat microseconds as seconds. Reject invalid dimensions, non-finite numbers, unknown units and missing profiles. Pre-clipping violations and projection counts remain observable.

Signed Q32 and Q24 are distinct from the HNMF ppm/toward-zero reference. Conversion records bind both profiles, rounding, units, source/output digests and absolute error. Identifier, authority, deletion, fence and deadline fields are exact; they never pass through approximate numerical conversion.

## 3. Formal model and invariants

For a resource-constrained subject, the analysis model is

    dP_t = b_theta(t,P_t,O_t,COST_t,R_t,A_t) dt
           + sigma_theta(t,P_t,O_t,COST_t,R_t,A_t) dM_t^P
    dU_t = -f_phi(t,P_t,O_t,COST_t,R_t,A_t,U_t,Z_t) dt + Z_t dM_t^U
    U_T  = G(P_T,Y_T,J)

`J` is an immutable objective; `Y_T` is an independently observed terminal outcome. Forward and backward drivers are logically distinct; their joint convention is explicit. The selected driver/filtration must support the martingale representation required by the chosen solver. If it does not, the analysis needs an additional orthogonal martingale term or a different qualified model. The pilot rejects an unsupported representation rather than hiding unexplained noise in a fitted Z head.

The forward event discretization is

    P_(k+1) = project_P(P_k + b_theta(k,...) dt_k
                       + sigma_theta(k,...) DeltaM^P_(k+1)).

The backward conditional linear-regression convention is

    m_k     = DeltaM^U_(k+1)
    mu_k    = E[m_k | F_k]
    m_c     = m_k - mu_k
    u_c     = U_(k+1) - E[U_(k+1) | F_k]
    Sigma_k = E[m_c m_c^T | F_k]
    B_k     = E[u_c m_c^T | F_k]
    Z_k Sigma_k = B_k.

Use a stable linear solve, not explicit matrix inversion. For positive-definite Sigma, this determines Z on the supported coordinates. Only when `Sigma_k = dt_k I` does the result reduce to `B_k / dt_k`. If the manifest stores covariance rate `Q_k = Sigma_k / dt_k`, solve `Z_k Q_k = B_k / dt_k`. A general covariance rate cannot be omitted. Center both quantities unless the conditional-zero-mean martingale convention is established and checked. This corrects the formerly implicit standard-driver assumption; old artifact bytes are not reinterpreted.

For whitening `m = L xi`, with `E[xi xi^T | F_k] = dt I`, the manifest declares whether the head predicts `Z_m` or `Z_xi`; `Z_xi = Z_m L`. Coordinate conversion and residual checks precede publication. Singular covariance is unsupported in the pilot. A pseudoinverse requires a separately reviewed supported-subspace profile, null-space identifiability and residual tests.

The backward Euler candidate is

    U_k = project_U E[U_(k+1)
                      + f_phi(k,P_k,...,U_(k+1),Z_k) dt_k | F_k].

Conditional expectations use only pre-boundary features. Event duration, stopping, censoring and history conditioning are manifest fields. Future outcomes may label training rows but cannot enter runtime features. A stochastic approximation is not identical to the deterministic discounted baseline for an arbitrary generator.

Hard constraints are filtered before Pareto/scalarization. Preferences may change bounded allocation, exploration, evidence effort and abstention, never success criteria, observer identity, privacy, consent or authority. Parent/child exchange only bounded budget, shadow price, continuation utility, uncertainty, residual and expiry via `NduBoundaryConditionV1`. Freeze the parent revision; accept a candidate state with damping `P_next=(1-eta)P_old+eta*P_candidate`, eta in [1/16,1/4]. Do not select parent and child parameter artifacts in the same generation.

### Joint action and parameter control

For design analysis use augmented state S=(X,H,P,B,theta), with task state X,
cell memory H, preference P, remaining resources B and effective trainable
parameters theta. An admissible control is u=(a,v): task action a and bounded
parameter-update proposal v. Write S_next=F(S,a,v,xi), U_T=G_J(S_T,Y_T), and
U_k=R_J(S_k,u_k,Law(U_next|F_k)). Optimize U_0 over the admitted control policy.
Training, inference, evaluation and migration costs enter B and the registered
utility/cost profile once, not once per reporting level. Finite data and limited
search mean this is a bounded optimization objective, not a global-optimum claim.

In deployment theta_selected is immutable for a run; v updates a candidate copy.
Only a separately admitted compatible next-snapshot bundle changes selected
parameters. Live memory/homeostasis may change within its declared checkpoint
rules. The objective J, observation criteria, authority and hard constraints are
not coordinates of v. A trainable utility estimator fits fixed external outcomes;
it cannot maximize its own output by rewriting the success measure.

For organ composition, declare initiation, internal policy, termination, elapsed
time, consumed resources, successor summary and missing-information bounds. Time
recursion is not hierarchy recursion. Discount by gamma**duration only for a
registered discounted profile with compatible units; a general recursive utility
uses its declared aggregation rule. A compressed message is not automatically a
Markov-sufficient state. Unsupported abstraction or delayed/missing observations
must increase uncertainty or request further state, never certify exact value.

## 4. Deterministic reference algorithm

Set diffusion and both increments to zero. Use the registered discrete utility profile, canonical event ordering and signed fixed-point arithmetic:

    validate objective, subject, legal set, units, predecessor and coefficients
    P[0] = predecessor preference
    for event k in canonical order:
        P[k+1] = registered_projection(P[k] + dt[k]*bounded_drift(P[k],event[k]))
    U[n] = bounded_terminal_utility(P[n], independent_outcome, objective)
    for k from n-1 down to 0:
        U[k] = registered_projection(instant[k] + discount[k]*U[k+1])
    publish immutable candidate rows, counters, source lineage and residuals

Feasibility precedes scoring. Missing support/units is unavailable, not zero cost. Without a registered complete scalarization profile, return a Pareto frontier and slow-path/abstain disposition. All candidates include the permitted no-op/abstain alternative.

`NDU-GV-001`: P0=0; two unit steps; drifts 0.25,-0.5; instantaneous utilities 0.5,0.25; discount 0.8; terminal utility 1. Expected real values are P=[0,0.25,-0.25], U=[1.34,1.05,1]. Q32 nearest/ties-to-even goldens are P=[0,1073741824,-1073741824], U=[5755256177,4509715661,4294967296]. Canonical reference goldens are exact; the separate adaptive zero-noise comparison uses the declared tolerance.

The deterministic fixed-point solve has at most 64 iterations and residual <=2^-20; exhaustion reports unavailable. Damping, clipping or a bounded iteration count alone does not prove convergence.

## 5. Trainable or estimated algorithm

Separate `PreferenceFilter`, bounded `PreferenceDriftNet`, factorized `PreferenceDiffusionNet`, monotone/bounded `UtilityGeneratorNet` and `ConditionalZHead`. Coefficient artifacts identify the operating domain, model architecture, conditional features, moment window, increment units, dt floor, eigenvalue floor, condition-number ceiling and optional whitening transform. The full-rank pilot requires a positive covariance eigenvalue floor and condition estimate <=10^6. Failure disables the stochastic candidate.

Train on immutable `DatasetSnapshotV1`, grouped by episode, principal scope, objective class and real observation time. Fit normalizers and conditional-moment models on training folds only. Keep all correlated trajectory rows together. Evaluate out of time and on an independent fixed external objective, not only the adapting internal utility. Report latent-state identifiability and parameter sensitivity; equivalent hidden-state parameterizations are not identified by an internal utility gain.

The candidate loss is a recorded weighted sum of filter, BSDE, Z regression, conservation, stability and calibration losses. Pilot optimizer defaults remain AdamW, learning rate 3e-4, weight decay 1e-4, gradient norm cap 1.0, at most 200 epochs, early stopping after 12 validation evaluations. Record exact precision, software/device tuple, batch construction, counter-based random stream and search budget. Defaults are specifications, not measured training results.

Start with deterministic/scalar or tabular baselines. Add stochastic or neural complexity only after equal-resource ablations show supported improvement. Prediction, utility, policy, calibration and observer models have separate artifacts and may not self-label their own outcomes.

### Utility-to-parameter learning contract

Each update binds the fixed objective, behavior policy, critic/recursive-value
revision, input filtration, observed outcomes, parameter-group mask, estimator,
training budget and successor artifact. Recursive utility U and noise sensitivity
Z are not parameter gradients. Obtain dU_0/dtheta by a justified differentiable
model/unroll, appropriate adjoint or likelihood-ratio estimator; record model bias,
conditioning and truncation. Discrete tool/environment effects are not assumed
differentiable. A generic TD target is not a valid solver for every recursive
aggregator.

A useful initial special case freezes state and continuation estimates Q0,Q1,
uses a binary policy p=sigmoid(z_theta), and linear conditional expectation:
J=p*Q1+(1-p)*Q0, dJ/dtheta=(Q1-Q0)*p*(1-p)*dz_theta/dtheta.
This is a one-step policy improvement, not the total derivative of an arbitrary
NDU trajectory. Discounted actor-critic/distillation may implement the initial
registered profile; more general NDU sensitivities need their own conformance.

Separate prediction q_theta(y|s,a), behavior mu_theta(a|s), preference dynamics and
value estimation. Preserve proper prediction supervision and calibration while
improving action utility. Freeze/cross-fit the critic used to train a candidate;
compare on independently observed later outcomes. Correlated decisions require
joint or conditional propensities, not products of unconditional marginal scores.
The organ credit estimator and its support checks are specified in
`CAUSAL_LONGITUDINAL_SPEC.md`; cells may not substitute private rewards.

Local head/adapter updates, organ coordination and shared-base consolidation have
separate cadence and data minima. Frozen parent reference, bounded update norm,
compatible bundle and no-change remain required. Parent and child can train
candidate copies concurrently against named references; they cannot silently
select incompatible updates into the same running generation. Local inferred
advantages and successful numerical residuals do not establish longitudinal gain.

### Quantized encoder proposals under recursive utility

For T1, define a distinct stochastic-rounding (SR) training profile for a named round-to-nearest,
ties-to-even (RNE) encoder boundary. Bind the exact forward owner and its rounding/overflow
contract: a toward-zero projector keeps its rule, and a pinned RNE projection that rejects
out-of-range values still rejects them. The profile below changes no existing forward implementation
or ABI. Fix the objective, filtration, grid scales, admissible parameter mask, terminal contract and
cost accounting before generating proposals. Rounding randomness belongs to an existing conditional
transition; it introduces no additional utility time step, discount, risk clock or terminal reward.

#### Finite-sample RNE and a differentiable proposal

For finitely many fixed examples or history nodes, let the objective be
$H(Q_{\rm RN}(z_\theta(x_1)),\ldots,Q_{\rm RN}(z_\theta(x_N)))$, with fixed $H$. Suppose each
encoder output is continuous in $\theta$, and these quantized values are the only
parameter-dependent inputs to $H$. At a parameter point where none of the finitely many coordinates
lies on an RNE threshold, every coordinate has a positive margin to its nearest threshold.
Continuity and a finite intersection give a neighborhood with unchanged quantized outputs; the
empirical objective is constant there and its gradient is zero. A nonzero straight-through estimator
(STE) is therefore a proposal surrogate for this objective.

This statement does not cover parameter dependence through unquantized costs, transition laws,
decoder parameters or clocks. It also does not commute a derivative with a population expectation:
if $X$ is uniform on $(0,1)$, unit-grid RNE of $\theta-X+1/2$ has expectation $\theta$ for
$0<\theta<1$, although every fixed finite sample gives a step function. Population moving-boundary
terms need their own argument.

For a fixed history, fixed positive scales $\Delta_i$ and an open grid cell, write

$$
z_i=\Delta_i(k_i+p_i),\qquad k_i\in\mathbb Z,\quad 0<p_i<1,\qquad
B_i\mid{\cal H}\sim{\rm Bernoulli}(p_i),\qquad Q_i=\Delta_i(k_i+B_i).
$$

The bits are conditionally independent under this declared proposal law. Every corner used below
must have a defined admissible continuation. Let $F(b)$ be the conditional expectation of the
existing transition's cost plus continuation, holding its child values fixed. Costs already included
in $F$ are not charged again at an extra rounding node. With
$\pi_p(b)=\prod_i p_i^{b_i}(1-p_i)^{1-b_i}$,

$$
m(z)=\sum_{b\in\{0,1\}^d}\pi_p(b)F(b),\qquad
\left.\frac{\partial m}{\partial z_i}\right|_F
=\frac{\mathbb E_{B_{-i}}[F(1,B_{-i})-F(0,B_{-i})]}{\Delta_i}.
$$

To prove the identity, condition on $B_{-i}$: the inner expectation is
$p_iF(1,B_{-i})+(1-p_i)F(0,B_{-i})$, and $\partial p_i/\partial z_i=1/\Delta_i$. No derivative of
the hard corner map $F$ is needed. At grid-cell endpoints use the appropriate one-sided expression;
the two sides need not agree. Parameter-dependent scales, clipping, overflow, coupled feasibility
masks or a different rounding law require their own terms. The displayed identity holds $F$ and the
other coordinates' law fixed; direct parameter dependence of $F$ is added separately.

The sum over $2^d$ corners defines the estimand, not a required implementation. For a fixed active
mask, sample $I$ with probabilities $\rho_i>0$ known at the current $\theta$ and history, then draw
$B_{-I}$ from its correct conditional law. Evaluate both corners using that same realized $B_{-I}$.
The two-branch estimator

$$
\widehat{\nabla_z m}
=\frac{F(1,B_{-I})-F(0,B_{-I})}{\rho_I\Delta_I}\,e_I
$$

is conditionally unbiased for the corresponding masked gradient. Feed this seed through the
encoder's actual $z_\theta$ VJP; charge both branch evaluations and the VJP to the training resource
account, with measured shared work counted once. Alternatively, evaluate all coordinates with two
branches per coordinate. Correct marginal conditional laws are required when using common random
numbers. A recorded outcome from one action cannot stand in for both counterfactual branches without
an identified model or estimator. Exact finite-bit sampling probabilities, coordinate-selection
probabilities and their numerical errors are part of the estimator definition.

#### Recursive adjoint for shared encoder parameters

Use the following real-arithmetic Riccati profile on a fixed finite causal DAG:

$$
D_E(m)=4+(1-E)m,\qquad
\Phi_E(m)=\frac{4Em}{D_E(m)},\qquad -4\leq m\leq0,\quad E=e^\lambda\geq1.
$$

All evaluated conditional means and comparison segments must stay in this domain under the
registered costs and normalization. At each nonterminal node,

$$
m_v=\sum_wP_{vw}(\theta)\,[c_{vw}(\theta)+J_w(\theta)],\qquad
J_v=\Phi_{E_v}(m_v),\qquad J_w=g_w(\theta)\ \hbox{at terminals},
$$

where $P_{vw}\geq0$ and $\sum_wP_{vw}=1$. Edges represent complete existing transition outcomes,
including any routing/reset outcome; their costs and continuations are defined even when an edge
currently has zero probability. Histories may be unfolded without inserting an extra temporal
aggregation. Coefficients and $\lambda_v$ depend on the fixed history and $\theta$, not implicitly
on the child-utility argument. Assume differentiability at the parameter point of the admitted
coefficients, terminal values and encoder outputs within their current cells. Define

$$
\chi_v=\frac{\partial\Phi_{E_v}}{\partial m}(m_v)
       =\frac{16E_v}{D_{E_v}(m_v)^2},\qquad
\psi_v=\frac{\partial\Phi_{e^{\lambda_v}}}{\partial\lambda_v}(m_v)
       =\frac{4E_vm_v(4+m_v)}{D_{E_v}(m_v)^2}.
$$

In particular $1/E_v\leq\chi_v\leq E_v$. Let $b_v$ denote the partial parameter gradient of this
node with child values held fixed:

$$
b_v=\chi_v\sum_w
 \big[(\nabla_\theta P_{vw})(c_{vw}+J_w)+P_{vw}\nabla_\theta c_{vw}\big]
 +\psi_v\nabla_\theta\lambda_v.
$$

A quantized-encoder contribution to $b_v$ is
$\chi_v\,\mathbb E[F(1,B_{-i})-F(0,B_{-i})]\nabla_\theta z_i/\Delta_i$. It replaces that part of the
probability derivative in the displayed sum; it is not added a second time. Include any remaining
law, cost and clock derivatives. A terminal derivative is through the allowed state/output
dependence of the fixed terminal functional, never through a rewritten success measure.

Starting with $\mu_{\rm root}=1$ and all other entries zero, traverse the DAG in forward topological
order and accumulate

$$
\mu_w\mathrel{+}=\mu_v\chi_vP_{vw}.
$$

Then the complete shared-parameter derivative is

$$
\nabla_\theta J_{\rm root}
=\sum_{v\ {\rm nonterminal}}\mu_v b_v
 +\sum_{w\ {\rm terminal}}\mu_w\nabla_\theta g_w.
$$

Indeed differentiation gives $\nabla_\theta J_v=b_v+\chi_v\sum_wP_{vw}\nabla_\theta J_w$;
substitution along the finite DAG collects every path contribution in $\mu$. Multiple incoming edges
and every use of a shared parameter accumulate. These adjoints are not probability occupancies:
$\chi_v$ can exceed one. This calculation supplies the full derivative of the stated finite model;
optimizing isolated output heads omits their shared continuation contributions.

The paired estimator is locally unbiased with exact $F$ and the fixed stated conditional law.
Unbiased branch differences do not make a product of estimated critic values, $\chi$, and adjoints
unbiased, including estimates from the same random batch. In particular $\chi(\widehat m)$ is a
nonlinear plug-in even with an unbiased $\widehat m$. A frozen or cross-fitted critic defines a
documented proposal objective; record its bias and uncertainty separately from the exact
finite-model identity.

#### Exact mean coins and an unbiased sensitivity estimator

A nonlinear mean transform needs more than an unbiased estimate of its input. The following
construction evaluates the fixed-$E$ Riccati transform from a fresh bounded-sample oracle and
provides a nonnegative estimator of its mean derivative. It leaves the original conditional
law, clock, objective and cost placement fixed.

Let $X\in[-4,0]$, $m=\mathbb E X$, $p=-m/4$, and let $1\le E<\infty$ be known.
A fresh independent $X$ and continuous $U\sim{\rm Unif}[0,1]$ give the coin
$B=\mathbf 1\{U\le-X/4\}\sim{\rm Bern}(p)$. Continuous-to-coin reduction and Bernoulli
races are existing tools; see Dughmi, Hartline, Kleinberg and Niazadeh,
[Bernoulli Factories and Black-Box Reductions in Mechanism Design, STOC 2017,
Section 2.2, Lemma 2.4 and Section 3.1](https://www.cs.cornell.edu/~rdk/papers/stoc17-rad.pdf).
The Riccati identities and resource bounds below follow directly.

Each trial draws a fresh $B$. If $B=1$, return $Y=1$. Otherwise draw an independent
$A\sim{\rm Bern}(1/E)$; return $Y=0$ if $A=1$, and retry otherwise. Define

$$
r=(1-p)(1-1/E),\qquad s=1-r=p+(1-p)/E.
$$

Then $1/E\le s\le1$, and for every $t\ge1$,

$$
\Pr(T=t,Y=1)=r^{t-1}p,\qquad
\Pr(T=t,Y=0)=r^{t-1}(1-p)/E.
$$

Consequently $T$ is geometric on $\{1,2,\ldots\}$, independent of the final $Y$, and

$$
\mathbb E[-4Y]=-\frac{4p}{s}=\Phi_E(m),\qquad
\mathbb E T=\frac1s\le E.
$$

The expected numbers of $B$ and $A$ requests are $1/s$ and $(1-p)/s$, respectively.
This is expected oracle work. The stopping time has unbounded support when $r>0$.
Exact coins and fresh conditional independence are assumptions about the sampler;
a finite RNG, an approximate exponential for $E$, or a scripted callback does not establish them.

**Sensitivity and variance.** With the point derivative
$\chi_E(m)=16E/[4+(1-E)m]^2$, set $C=T(T+1)/(2E)$.
The geometric probability generating function $sz/(1-rz)$ yields

$$
\begin{aligned}
\mu_1&=1/s,&
\mu_2&=(1+r)/s^2,\\
\mu_3&=(1+4r+r^2)/s^3,&
\mu_4&=(1+11r+11r^2+r^3)/s^4.
\end{aligned}
$$

These also follow from the falling factorial moments
$\mathbb E(T)_j=j!r^{j-1}/s^j$ for $j\ge1$, with $r^0=1$.
Since $4+(1-E)m=4Es$,

$$
\mathbb E C=\frac1{Es^2}=\chi_E(m),\quad
\mathbb E C^2=\frac{1+4r+r^2}{E^2s^4},\quad
\frac{\operatorname{Var}C}{\chi_E(m)^2}=4r+r^2<5.
$$

For independent copies $T_1,T_2$, $C_2=T_1T_2/E$ has the same mean and relative variance
$2r+r^2$, using $2/s$ expected $B$ requests. The product of variance and expected $B$
requests for $C_2$ exceeds that for $C$ by $\chi_E(m)^2r^2/s$.
This compares those two estimators under the stated work proxy; it does not establish
optimality among all estimators or justify a hard production budget.
At $E=1$, $C=1$; at $p=1$, $C=1/E$; at $p=0$, $\mathbb EC=E$.
A score involving $1/p$ still requires its own open-support condition.

**The sample joins matter.** For $E=2$, $p=1/2$ and $X=-4B$,

$$
\chi_2(\mathbb EX)=8/9,\qquad
\mathbb E[\chi_2(X)]=5/4,
$$

so the plug-in bias is $13/36$. More generally,

$$
\partial_m^2\chi_E(m)
=\frac{96E(E-1)^2}{[4+(1-E)m]^4}\ge0.
$$

Thus an unbiased nondegenerate $\widehat m\in[-4,0]$ gives an upward-biased
$\chi_E(\widehat m)$ when $E>1$. This statement fixes $E$.
For $p\in(0,1)$, the local seed $S=-4B_{\rm first}/p$ has mean $m'(p)=-4$.
Reusing the first factory coin in that seed gives $B_{\rm first}=1\Rightarrow T=1$, hence

$$
\mathbb E[CS]=-4/E.
$$

At $E=2,p=1/2$ this is $-2$, whereas the correct derivative is $-32/9$:
the bias is $14/9$. With conditional independence at the same public state and an
integrable, correctly specified seed, $\mathbb E[CS]=\chi_E(m)\mathbb ES$.
The factory does not supply missing law, clock, reset or shared-parameter derivatives.
Changes in $E$ require the separate direct derivative already present in the full adjoint.
Reusing one $B$ for the entire retry loop instead gives $Y=B$, changing the example's
value from $-8/3$ to $-2$. Fresh samples from a fixed empirical law establish the
conditional empirical identity; they do not identify the physical generative law.

**Hard caps retain a censored result.** With a cap of $K\ge0$ complete trials, an unfinished
factory returns CENSORED and its actual prefix, with no numeric value or sensitivity.
Its censoring probability is $r^K$, including $r^0=1$ at $K=0$. On a positive-probability
tail, memorylessness gives $T=K+G$ with $G\sim{\rm Geom}(s)$. Therefore

$$
\mathbb E[C;T>K]
=\frac{r^K}{E}\left(\frac{K(K+1)}2+\frac K s+\frac1{s^2}\right).
$$

Zero-imputing $C$ loses this positive tail. Zero-imputing $-4Y$ produces
$\mathbb E[-4Y\mathbf1_{\{T\le K\}}]=\Phi_E(m)(1-r^K)$, an optimistic bias
$-\Phi_E(m)r^K$. Independence of $Y$ and $T$ does not remove the sensitivity tail.
With $a=K(K+1)$ and $b=2K+1$,

$$
\mathbb E[C^2;T>K]
=\frac{r^K}{4E^2}
\left(a^2+2ab\mu_1+(b^2+2a)\mu_2+2b\mu_3+\mu_4\right).
$$

The tails of $T$ and $T^2$ are $r^K(K+\mu_1)$ and
$r^K(K^2+2K\mu_1+\mu_2)$. These formulas also give zero for zero-probability tails,
without conditioning on an impossible event. Callback exceptions retain the same first
exception and completed prefix; an error is distinct from censoring.

A fixed query cap cannot generally retain exact unbiasedness. Suppose an algorithm has
only an unknown-$p$ Bernoulli oracle, uses at most $K$ queries, and has fixed code and
additional randomness independent of $p$. Pre-sample all $K$ coins, including unused ones.
For a real output absolutely integrable at one $p_0\in(0,1)$, its conditional mean $a_b$
given each word $b\in\{0,1\}^K$ is independent of $p$ and finite. Its mean is

$$
\sum_{b\in\{0,1\}^K}a_b\,p^{|b|}(1-p)^{K-|b|},
$$

a polynomial of degree at most $K$. For $E>1$, neither
$Ep/[1+(E-1)p]$ nor $E/[1+(E-1)p]^2$ is polynomial on an open interval.
Multiplication by the denominator gives a polynomial identity; substitution of
$p_*=-1/(E-1)$ then gives respectively $0=Ep_*$ or $0=E$, both impossible.
Thus no such fixed-cap algorithm is unbiased for all $p$ for the Riccati coin
or its sensitivity. At $E=1$ one coin gives the linear value and the sensitivity
is the constant one. A CENSORED result or conditioning on DONE is not an unconditional
numeric estimator; retrying until DONE removes the fixed total cap. Direct access
to $p$, an extra tail oracle, and explicit approximation are different computational models.

**Fixed-policy finite DAG extension.** For a finite public DAG with normalized conditional
kernels and bounded terminal utilities, suppose its service nodes have exactly the form

$$
J_v=\Phi_{E_v}\left(\sum_wP_{vw}J_w\right),\qquad
g_{\rm leaf}\in[-4,0].
$$

At a leaf draw $\operatorname{Bern}(-g/4)$. At each nonterminal trial sample $w$ from
the original complete conditional kernel and call a fresh child factory before the
local factory gate. Reverse induction gives $\mathbb E[-4Y_v]=J_v$. Shared code or
fixed laws may be reused; realized child coins may not be reused as independent trials.
A public policy coin outside a service flow remains an independent mixture node
with $E=1$; introducing a hidden source or another risk clock changes the model.

If one terminal oracle query costs one unit, expected leaf work satisfies

$$
L_{\rm leaf}=1,\qquad
L_v=\frac{\sum_wP_{vw}L_w}{s_v}
\le\max_{\text{paths from }v\text{ to a leaf}}\prod_{h\text{ on path}}E_h.
$$

Indeed the first trial's child cost $W$ may be correlated with its outcome, but the
fresh remainder after a retry has mean $L_v$, so $L_v=\mathbb EW+r_vL_v$.
No independence between $W$ and the current stopping event is needed. The bound can
grow multiplicatively with depth and is not a bound linear in the number of DAG nodes.

This construction requires repeatable access to the same conditional generative law.
It evaluates a fixed feasible policy. It does not turn physical actions into free
retries, replace environment transitions with a Head posterior, or solve a max-control
problem by sampling one policy. Added running costs or continuations must themselves
have a proved sampler within the stated utility range; a general $c+J_w$ is insufficient.
The original terminal net-cost and reset-cost placement remain in force.

**Executed bounded reference.** The exact source
[riccati_coin_reference.cjs](../../experiments/multimodal_output_portfolio/riccati_coin_reference.cjs)
and its retained
[actual result](../../experiments/multimodal_output_portfolio/riccati_coin_reference.actual.json)
cover $E\in\{1,3/2,2,4\}$ and $p\in\{0,1/4,1/2,3/4,1\}$: 20 profiles, each with
$K\in\{0,1,2,8,16\}$, giving 100 finite prefix/tail decompositions.
Independent hand values, quotient forward duals, geometric factorial moments,
direct prefix sums and analytic tails are compared. The fixed negative controls retain
the plug-in, correlated-seed and reused-coin errors. Eight scripted traces and five
expected rejection cases cover completion, censoring and the original callback error.

One V8 execution completed all 1,587 assertions, using 23,887 exact rationals,
75,166 GCD remainders, a maximum observed integer size of 139 bits and 52 callbacks.
The frozen caps were 100,000 rationals, 1,000,000 GCD remainders, 1,024 bits,
128 callbacks and 10 seconds. It made no random, model, optimizer, native or H calls.
These are exact reference identities and failure-semantics checks; the conditional
sampler assumptions, real costs, real encoder data, learned critic error and full
multimodal training results remain separate implementation obligations.

#### Clock credit and the complete fixed-policy gradient

The mean sensitivity above holds the clock and the conditional law fixed.
A shared encoder or control parameter can also change the complete transition
kernel, the clock, and terminal task utility. The following construction includes
all three derivatives in the same finite public-state DAG.

Fix differentiable normalized kernels \(P_{vw}(\theta)\), terminal utilities
\(g_w(\theta)\in[-4,0]\), and \(E_v(\theta)=e^{\kappa_v(\theta)}\ge1\).
The graph and positive support are fixed in a neighborhood of the parameter.
Write \(m_v=\sum_wP_{vw}J_w\) and \(J_v=\Phi_{E_v}(m_v)\).
These derivatives refer to the declared continuous model. The original
terminal net cost is included once in \(g\); its location is not changed.

**Bounded clock credit.** Put \(p=-m/4\), \(s=p+(1-p)/E\), and
\(q=p/s=-\Phi_E(m)/4\). Direct differentiation yields

$$
\partial_\kappa\Phi_E(m)=E\partial_E\Phi_E(m)=-4q(1-q).
$$

Generate two independent complete value factories with final outcomes
\(Y_1,Y_2\sim\operatorname{Bern}(q)\), and set
\(D=-2\,\mathbf1_{\{Y_1\ne Y_2\}}\). With \(h=q(1-q)\),

$$
\mathbb ED=-4h,\qquad \mathbb ED^2=8h\le2,\qquad
\operatorname{Var}(D)=8h-16h^2\le1.
$$

The output is bounded; the total sampling work remains random. At \(E=1\)
the clock derivative is the right derivative within the admitted domain.
The first factory's stopping time \(T_1\) is independent of its final \(Y_1\).
Independence of the second factory therefore gives

$$
C=\frac{T_1(T_1+1)}{2E}\ \perp\ D,\qquad
\mathbb EC=\chi,\qquad \mathbb EC^2\le6\chi^2\le6E^2.
$$

Here \(T_1\) counts top-level factory trials. It is not the recursive leaf-work
count, which can be correlated with the final outcome.

**Recursive gradient.** Let
\(\ell_{vw}=\nabla_\theta\log P_{vw}\) and \(k_v=\nabla_\theta\kappa_v\).
At a terminal use \(G_w=\nabla g_w\), or an integrable unbiased derivative oracle.
At a nonterminal, independently of both complete factories, draw \(W\sim P_v\).
Obtain a child gradient \(G_W\) and a fresh child value coin \(Z_W=-4Y_W\).
Then return

$$
S_v=G_W+Z_W\ell_{vW},\qquad
G_v=C_vS_v+D_vk_v.
$$

The seed \(S_v\) is independent of \((C_v,D_v)\). Conditional independence of
\(G_W\) and \(Z_W\) is required for the exact second-moment formula below;
linearity makes it unnecessary for the first-moment identity. Reverse induction
and \(\sum_w\nabla P_{vw}=0\) give

$$
\mathbb EG_v
=\chi_v\left[\sum_wP_{vw}\nabla J_w+
             \sum_w(\nabla P_{vw})J_w\right]
 -4q_v(1-q_v)\nabla\kappa_v
=\nabla J_v.
$$

This vector identity accumulates every use of a shared parameter, including a
shared terminal. Computing deterministic moments once per DAG node is valid;
reusing a sampled result as a fresh independent draw is a different algorithm.
The kernel must be the complete normalized conditional law. An actor score or a
task-head posterior does not supply a missing physical-law derivative.
Changing support needs a separate derivative representation.

**Integrability and variance.** In Euclidean norm, sufficient bounds for
\(M_v\ge\mathbb E\|G_v\|\) and \(V_v\ge\mathbb E\|G_v\|^2\) are

$$
\begin{aligned}
M_v&=E_v\sum_wP_{vw}M_w+
     4E_v\sum_wP_{vw}\|\ell_{vw}\|+\|k_v\|,\\
V_v&=24E_v^2\sum_wP_{vw}V_w+
     384E_v^2\sum_wP_{vw}\|\ell_{vw}\|^2+4\|k_v\|^2.
\end{aligned}
$$

For deterministic terminal derivatives use \(M_w=\|\nabla g_w\|\) and
\(V_w=\|\nabla g_w\|^2\). The first bound uses
\(\mathbb EC\le E\), \(|Z|\le4\), and \(\mathbb E|D|\le1\).
For the second, apply \(\|a+b\|^2\le2\|a\|^2+2\|b\|^2\) twice and use the
independence of \(C\) and \(S\), \(\mathbb EC^2\le6E^2\), and
\(\mathbb ED^2\le2\). A finite DAG with finite admitted scores and derivatives
then gives finite first and second moments by reverse induction.

For scalar parameters and conditionally independent child gradient/value calls,

$$
\begin{aligned}
\mathbb ES_v^2
 &=\sum_wP_{vw}\left[
     \mathbb EG_w^2+2\ell_{vw}(\mathbb EG_w)J_w+
     \ell_{vw}^2(-4J_w)\right],\\
\mathbb EG_v^2
 &=\mathbb EC_v^2\,\mathbb ES_v^2+
   2\chi_v(\mathbb ES_v)(\mathbb ED_v)\kappa'_v+
   (\mathbb ED_v^2)(\kappa'_v)^2.
\end{aligned}
$$

The cross term is present because both terms estimate derivatives of the same
utility. The formula uses \(Z_w^2=-4Z_w\), independence of \(S_v\) from the
two factories, and independence of \(C_v\) and \(D_v\).

**Explicit work and a biased finite-budget alternative.** Count each terminal
value or derivative oracle request as one. Expected value-factory work \(L\)
and gradient work \(H\) satisfy

$$
L_{\rm leaf}=H_{\rm leaf}=1,\qquad
L_v=\frac{\sum_wP_{vw}L_w}{s_v},\qquad
H_v=2L_v+\sum_wP_{vw}(H_w+L_w).
$$

Two complete value factories provide \(C,D\); the independent seed requires
one child derivative and one child value call. Kernel draws, gate draws,
arithmetic, storage, physical fees and elapsed time need additional accounting.
This \(H\) is a terminal-request expectation, not a total compute bound.

Let \(N\) be the uncapped algorithm's integer terminal-request count. Couple
an attempt stopped before request \(B+1\) to the same original draws.
For a separately declared zero-imputed approximation
\(G_B=G\,\mathbf1_{\{N\le B\}}\), Cauchy-Schwarz and Markov give

$$
\|\mathbb EG_B-\nabla J_{\rm root}\|^2
\le V_{\rm root}\Pr(N>B)
\le V_{\rm root}\min\!\left(1,\frac{H_{\rm root}}{B+1}\right).
$$

No independence of \(G\) and \(N\) is assumed. This approximation is biased;
conditioning on completed attempts would define another estimator.
The exact factory retains its existing CENSORED result with no numeric estimate.
This bound alone does not establish that a proposed finite step improves utility.

**Executed reference.** The immutable new source was independently reviewed
and evaluated once in V8:
[clock and DAG reference](../../experiments/multimodal_output_portfolio/riccati_clock_dag_reference.cjs)
and its [complete actual result](../../experiments/multimodal_output_portfolio/riccati_clock_dag_reference.actual.json).

The run passed 167 exact rational assertions across twelve clock profiles and
three six-node DAG parameter settings. It checked the clock mean and moments,
the mixed \(CD\) moment using a finite stopping-time prefix plus its analytic
tail, the complete gradient against independent forward-dual differentiation,
and scalar second moments against the sufficient bounds. Each parameter setting
detected omission of law, clock and terminal credit separately. Fifteen budget
rows are analytic censoring/bias bounds; no capped sampler was executed.

At the middle setting, the exact root gradient was
\(-131893928/272395805\). Omitting law credit gave
\(-63991964/272395805\); omitting clock credit gave
\(-36161596/272395805\); omitting terminal credit gave
\(-163634296/272395805\). These are counterexamples to dropping any of the
three terms, not estimates from repeated stochastic training.

The actual accounting retained 4,741 completed rational constructions,
49,135 integer operations, 88,500 integer comparisons, 27,421 GCD iterations,
and a maximum observed integer width of 381 bits. The single 125 ms V8
observation is provenance, not a performance comparison. No prior reference,
RNG, model, native program, optimizer or cloud job was invoked.

The theorem assumes fresh repeatable conditional draws and an exact known
\(\operatorname{Bern}(1/E)\) gate. It supplies a fixed feasible-policy gradient.
Real encoder learning additionally needs the corresponding parameter/tape
interface, complete-law and clock derivatives, data lineage, and a measured
finite update. Quantized deployment and unresolved maximum-policy ties retain
their separate analysis and acceptance requirements.

#### Optimal action envelopes and a range-preserving trainable surrogate

On a fixed finite public-state DAG with a complete per-node deterministic policy
class, the optimal value is the finite envelope of fixed-policy values.
Public-state coordinates must be measurable from information already available
to the controller. The graph, legal menus and conditional support are fixed in
the differentiated neighborhood.

At action ties the value has a Hadamard directional derivative: maximize the
complete law/clock/terminal directional credit over active actions. A mean of
active gradients is not the gradient of a differentiable optimal value; zero
in their convex hull can occur at a strict local minimum.

For fixed temperature tau, use normalized log-mean-exp over action values.
It preserves [-4,0]. Its error bound propagates child errors with E times the
declared transition probabilities. The deterministic action greedy in these
surrogate Q values has a true declared-model value between the surrogate and
the exact optimum. This is a computational approximation with an explicit
policy loss bound; its regularizer does not become an unrecorded physical fee.

The complete [proof and scope](../../experiments/multimodal_output_portfolio/optimal_control_envelope_v1/PROOF_ZH.md)
has two preserved independent review stages. The one original
[finite reference](../../experiments/multimodal_output_portfolio/optimal_control_envelope_v1/README.md)
passed 326 checks in 17 fixed cases, using 6,764 declared logical operations.
Exact rational policy enumeration matches Bellman values and directions while
P, E and terminal g share the same parameter. Nine normalized-LSE cases use a
fixed 1e-10 floating tolerance, not an interval proof. The retained examples
show that surrogate-greedy and exact-optimal policies can differ, and that a
near-active policy step can reduce the optimum if its initial gap is omitted.
Continuous-control attainment, actual controlled-law identification and
nonconvex neural global training remain separate tasks.

#### Stopping-time reuse and expected-work allocation

##### Independent information already produced by the value factories

Keep the fixed public-state DAG, complete normalized positive-support kernels,
clock and differentiability assumptions of the complete-gradient construction.
At a node write r=(1-p)(1-1/E), s=1-r, q=p/s and
chi=1/(E*s^2). For independent complete factories (T_i,Y_i), the original
joint masses factor as
P(T_i=t,Y_i=1)=r^(t-1)*p and
P(T_i=t,Y_i=0)=r^(t-1)*(1-p)/E.
Consequently the whole vector (T_1,...,T_n) is independent of
(Y_1,...,Y_n), not merely each marginal pair.

Let C_i=T_i(T_i+1)/(2E). Then E C_i=chi and
v_C=Var(C_i)=chi^2(4r+r^2).
Averaging Cbar_n=sum_i C_i/n preserves its mean and gives
Var(Cbar_n)=v_C/n.

The existing two-factory clock estimator D=-2*1{Y_1!=Y_2} already requires
both complete factories. Retaining T_2 and using Cbar_2 therefore adds no value,
gate or terminal-oracle draw. It adds ordinary arithmetic and retained state;
those costs must still be charged in an implementation.

The result requires independent fresh factories under the same public state.
No factory time is replaced by its correlated recursive leaf-work count.
The fixed n and m below are selected before this block's random draws.

##### Clock credit from all pairs in a fixed batch

For n>=2 put K=sum_i Y_i and

$
D_n=-\frac{4K(n-K)}{n(n-1)}.
$

This is the average of -2*1{Y_i!=Y_j} over unordered pairs. Writing
h=q(1-q), direct Bernoulli pair enumeration gives

$
\mathbb ED_n=-4h,\qquad
\operatorname{Var}(D_n)=\frac{16h(1-4h)}n+\frac{32h^2}{n(n-1)}.
$

For example, the half-disagreement kernel H_ij=1{Y_i!=Y_j}/2 has
Var(H_ij)=h/2-h^2 and covariance h(1-4h)/4 for two pairs sharing one index;
disjoint pairs are independent. Expanding the variance of the pair average
gives the displayed formula. This proof includes the endpoint q=0 or1.

D_n lies in [-4 floor(n^2/4)/(n(n-1)),0]. The bound concerns its output,
not a hard bound on factory work. Cbar_n is independent of D_n because
their full stopping-time and final-output vectors are independent.

Among estimators that depend only on these n final Bernoulli outputs and
independent auxiliary randomness whose law does not depend on q, the symmetric estimator D_n is the unique
unbiased function of K and is uniformly minimum-variance after conditioning
on K. To see uniqueness, an expectation identically zero on an interval has
all coefficients zero in the degree-n Bernstein basis
binom(n,k)q^k(1-q)^(n-k). Conditioning on K is parameter-free for iid
Bernoulli trials. This claim is limited to final-output information; it does
not optimize over all stopped transcripts, correlated schemes or physical
oracles.

For even n, compare to averaging n/2 independent original two-output clock
estimators. The all-pairs construction lowers variance by exactly

$
\frac{32h^2(n-2)}{n(n-1)},
$

with the same n factory calls. For n=2 the two constructions coincide.

##### Exact local covariance and allocation

Independently of the factory block, take m>=1 independent seed calls S_j
with mean a=E S and covariance Sigma_S. Each seed is the existing
G_W+Z_W ell_W, with its complete-law score and conditionally independent
child-gradient and child-value calls. Let Sbar_m be their average and let
k=grad kappa. The new vector gradient is

$
G_{n,m}=\bar C_n\bar S_m+D_n k.
$

Its mean remains chi*a-4h*k=grad J. Since Cbar_n is independent of D_n
and the whole seed block is independent of both,

$
\operatorname{Cov}(G_{n,m})
=\left(\chi^2+\frac{v_C}{n}\right)\frac{\Sigma_S}{m}
+\frac{v_C}{n}aa^\top+\operatorname{Var}(D_n)kk^\top.
$

There is no missing cross covariance: independence gives
E[Cbar_n*Sbar_m*D_n]=chi*a*E D_n, which cancels the product of means.
Finite second moments follow from the original finite-DAG bounds.

If L is expected work for one complete value factory and
A=sum_w P_vw(H_w+L_w) is expected seed terminal work, then

$
H_{n,m}=nL+mA.
$

This is expected terminal-request work. Fixed n,m and an expected-cost
constraint do not produce a hard almost-sure leaf cap. Source copying, local
arithmetic, storage, kernel/gate work, elapsed time and physical fees remain
separate measurements.

For fixed public-state moments and finite admitted n,m ranges, local trace
variance can be minimized by exact integer enumeration subject to the declared
expected-cost bound. For fixed n it is nonincreasing in m, so the largest feasible m
is sufficient unless a separate constraint changes the objective. The chosen
pair must not depend on the current block's uncorrected outputs or stopping
times. This is an estimator-allocation result, not the output-policy optimizer.

##### A full-DAG covariance improvement at unchanged oracle work

Use n=2,m=1 at every nonterminal, retaining both existing stopping times.
Compare with the parent algorithm that uses C_1 and the same D_2. Leaves,
all complete-law draws, clock parameters and the independent seed layout are
unchanged. Means coincide by the complete-gradient induction.

At a node suppose the improved children have covariance no greater in positive
semidefinite order. Conditional independence of each child G and fresh Z makes

  Delta_S=Sigma_S_old-Sigma_S_new
         =sum_w P_vw(Cov(G_w_old)-Cov(G_w_new)) >= 0.

All score/mean/cross-mean terms remain equal. Let A_new=chi^2+v_C/2.
Subtraction of the exact local covariance formulas gives

$
\operatorname{Cov}(G_{\rm old})-\operatorname{Cov}(G_{\rm new})
=A_{\rm new}\Delta_S+\frac{v_C}{2}
 (\Sigma_{S,\rm old}+aa^\top)\succeq0.
$

Reverse induction proves the positive-semidefinite covariance ordering at every
node, including the root. The original oracle-call tree can be coupled exactly:
both methods use the same two value factories and same seed calls at each node;
only the numerical combination of retained T_1,T_2 changes. Therefore terminal
and gate request counts agree path by path in that coupling. Ordinary arithmetic
counts need not agree.

Strict improvement is not universal: v_C=0 at r=0, and a zero seed can remove
the gain. With no child covariance change, the reduction is exactly
(v_C/2)*E[S*S^T]. A trace or coordinate variance claim must use the actual
corresponding matrix or scalar moment.

##### Nonnegative coefficient form

Define
$
\begin{aligned}
\alpha&=\chi^2\operatorname{tr}\Sigma_S,&
\beta&=v_C\operatorname{tr}\Sigma_S,\\
\gamma&=v_C\|a\|^2+16h(1-4h)\|k\|^2,&
\delta&=32h^2\|k\|^2.
\end{aligned}
$

Positive semidefiniteness of Sigma_S, v_C>=0 and 0<=h<=1/4 give four nonnegative
coefficients. Therefore
$
F(n,m)=\operatorname{tr}\operatorname{Cov}(G_{n,m})
=\frac{\alpha}{m}+\frac{\beta}{nm}+\frac{\gamma}{n}
 +\frac{\delta}{n(n-1)}.
$

For fixed n, F is nonincreasing in m. It is strictly decreasing when
alpha+beta/n>0. Zero coefficients are legitimate equality cases; a larger
count need not improve an already deterministic seed.

Let L>0 be the expected terminal requests of one value factory and A>0 those
of one complete seed draw. The declared constraint is Ln+Am<=B, with
B>=2L+A. L and A include recursively requested leaves under the fixed child
estimator. Ordinary arithmetic, allocation and pilot costs remain separate
and must be charged when using this rule in a runtime.

##### Continuous relaxation and unique scalar stationary point

In the continuous relaxation, n>=2 and m>=1. For every feasible n a minimizer
can be selected with m=(B-Ln)/A; if alpha+beta/n>0, every minimizer at that n
uses this m. The resulting domain is
 2<=n<=(B-A)/L.

Using 1/[n(B-Ln)]=1/(Bn)+L/[B(B-Ln)], the reduced objective is
$
F_B(n)=\frac{A(\alpha+\beta L/B)}{B-Ln}
+\frac{\gamma+A\beta/B}{n}
+\delta\left(\frac1{n-1}-\frac1n\right).
$

Differentiation gives
$
\begin{aligned}
F_B'(n)&=\frac{AL(\alpha+\beta L/B)}{(B-Ln)^2}
-\frac{\gamma+A\beta/B}{n^2}
+\delta\left(\frac1{n^2}-\frac1{(n-1)^2}\right),\\
F_B''(n)&=\frac{2AL^2(\alpha+\beta L/B)}{(B-Ln)^3}
+\frac{2(\gamma+A\beta/B)}{n^3}
+2\delta\left(\frac1{(n-1)^3}-\frac1{n^3}\right).
\end{aligned}
$

Every second-derivative term is nonnegative on the feasible interval because
B-Ln>=A>0 and n>=2. If at least one coefficient is positive and the interval
has positive length, F_B is strictly convex.
If all coefficients vanish, F_B is identically zero.
If B=2L+A the feasible interval contains only n=2, m=1.

In the strictly convex case the minimizer is:
- n=2 when F_B'(2)>=0;
- n=(B-A)/L when the derivative there is <=0;
- otherwise the unique interior zero of F_B', with m=(B-Ln)/A.

Monotonicity of F_B' permits a bracketed scalar solve. Rational parameters
allow exact derivative sign checks; bounded rational bisection produces a
declared interval, not an unlabelled exact irrational minimizer. The relaxed
minimum is a lower bound for the integer problem. Rounding the relaxed
minimizer to its two nearest integers is not justified because the floor in
the feasible integer m changes the reduced objective discontinuously.

##### Exact finite integer search

For each integer n in
 2,...,floor((B-A)/L),
define m(n)=floor((B-Ln)/A).
All such m(n) are at least one. For any feasible (n,m),
m<=m(n) and F(n,m(n))<=F(n,m). Hence an exact minimizer is obtained by
enumerating these n values and choosing the smallest F(n,m(n)).
With externally declared finite caps N,M, enumerate
2<=n<=min(N,floor((B-A)/L)) and use min(M,m(n)).
Equal-variance choices can have different work; the tie convention must be
declared. The reduction preserves the minimum variance value. Secondary minimum-work
or lexicographic selection over the original full grid must retain the relevant ties. A fixed lexicographic order is valid. A smaller m may attain the
same variance at lower cost when its coefficient is zero.

If the declared finite caps admit no pair, the result is INFEASIBLE.
This reduces an exhaustive rectangular count search to one dimension
without changing the integer feasible set's minimum. In the executed V2
reference the n=2..8, m=1..8 full grid and this maximum-feasible-m search agree
for all nine fixed budget views. That execution does not establish the
formula for arbitrary coefficients; the proof above does.

##### Using estimated coefficients

A pilot may estimate the coefficients and choose counts, then fresh value
factories and seeds can preserve the derivative mean conditionally on that
pilot. Estimated coefficients do not make the selected counts oracle-optimal.
Their estimation work and uncertainty belong in the declared objective and
budget. Replacing L and A by estimates alone does not guarantee the true expected
budget; admitted cost upper bounds or an independent cost assessment are needed. Reusing the same draws to choose stopping counts changes the sampling
law and requires a separate argument; it is outside this theorem.

##### Executed reference and retained first failure

The [stopping-time reuse reference](../../experiments/multimodal_output_portfolio/riccati_stopping_reuse_reference.cjs)
and its [complete result](../../experiments/multimodal_output_portfolio/riccati_stopping_reuse_reference.actual.json)
contain 25 clock profiles, 18 two-dimensional covariance cases, 3 DAGs,
3 zero-gain controls and 9 fixed allocation configurations.
All 931 exact rational checks passed. The 168 computed moment rows support all 504
budget views; rectangular enumeration and maximum-feasible-m reduction agree.

| DAG parameter | Parent root variance | Reuse root variance | Relative reduction |
| --- | ---: | ---: | ---: |
| -1/2 | 2.4346479999 | 1.7428384174 | 28.4152% |
| 0 | 2.2627423181 | 1.5630098520 | 30.9241% |
| 1/2 | 1.9860279494 | 1.3508569683 | 31.9820% |

These are rounded displays of exact stored fractions. Root gradients and expected
terminal-request work equal the parent quantities. For each setting, the fixed
n=2..8,m=1..8 grid selects (2,1),(4,2),(4,5) at budgets H,2H,4H, respectively,
where H is that setting's original gradient work.

The [first source and failed result](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d75d17c0c0929c491613c327cab777132498967/experiments/multimodal_output_portfolio)
remain in reachable parent history. Its original unique run stopped at integer
comparison 2,000,001 after completing 7 of 9 allocation views.
The successor caches repeated moment calculations within the same invocation.
All original scientific grids, arithmetic limits, output limits and time limits
remain unchanged, and all completed original prefixes match exactly.
The successor used 48,819 completed rational constructions, 638,427 integer
operations, 1,200,786 comparisons and 428,324 GCD iterations, with maximum observed
integer width 476 bits. The single 1,921 ms observation identifies this V8 run;
it is not a controlled implementation-speed comparison.

The fixed-query-cap impossibility and separate quantized-deployment analysis
remain applicable. These results compare finite-model gradient moments.
Real parameter interfaces, finite-step effects and learning curves require
their own measured integration.

#### Conditioning order and deployment can change the sign

Keep conditional averaging at the original node. With $E=2$ and $F=-4,0$ with equal probabilities,

$$
\Phi_2(\mathbb EF)=-8/3,\qquad \mathbb E[\Phi_2(F)]=-2.
$$

Moving the nonlinear aggregator inside the rounding expectation changes the objective. Applying
another $\Phi$ merely because a rounding bit was introduced also changes the temporal recursion.

SR improvement alone can reduce RNE deployment utility. Consider one existing root with $E=2$, two
equiprobable contexts, unit grid, a shared scalar parameter, and no additional time/cost node:

$$
z_1=49/100+\theta,\quad z_2=1/10+\theta;\qquad
F_1(0)=-3,\ F_1(1)=-4,\quad F_2(0)=-4,\ F_2(1)=0.
$$

For $\theta:0\longrightarrow1/50$, both SR coordinates remain in the same open grid cell. Exact
conditional means and root values are

| Profile | Mean before | Mean after | Root value before | Root value after | Root change |
|---|---:|---:|---:|---:|---:|
| SR | $-709/200$ | $-703/200$ | $-5672/1509$ | $-5624/1503$ | $12800/756009>0$ |
| RNE | $-7/2$ | $-4$ | $-56/15$ | $-4$ | $-4/15$ |

The RNE output in the first context changes from zero to one; the second remains zero. All branch
payoffs, conditional means and root values lie in $[-4,0]$; neither parameter point is a tie. This
is an exact counterexample to automatic transfer of SR improvement, rather than a reported encoder
experiment.

#### A transfer bound for RNE deployment

Compare SR and RNE at the same frozen $\theta$ on a common finite history DAG covering both
supports, with the same terminal functional and horizon. Define RNE continuation values also at
histories reached only under SR; a missing off-support continuation cannot be silently assigned
zero. Write $J_{\rm SR,v}=T_{\rm SR,v}(J_{\rm SR})$ and likewise for RNE. Suppose

$$
|T_{\rm SR,v}(J_{\rm RN})-T_{\rm RN,v}(J_{\rm RN})|\leq e_v,\qquad
|T_{\rm SR,v}(U)-T_{\rm SR,v}(V)|
 \leq\sum_wL_{vw}|U_w-V_w|,\quad L_{vw}\geq0,
$$

for the child-value comparison segment used in the recursion. In the above profile, where
$P_{\rm SR,vw}$, $c_{vw}$ and $\lambda_v$ are fixed with respect to the child-value argument and the
segment remains in $[-4,0]$, one valid choice is $L_{vw}=\overline E_vP_{\rm SR,vw}$ with
$\overline E_v\geq E_v$. The local error $e_v$ includes all admitted differences between the two
operators.

Set $a_{\rm root}=1$, initialize other entries to zero, and accumulate $a_w\mathrel{+}=a_vL_{vw}$ in
topological order. Then

$$
|J_{\rm SR,root}(\theta)-J_{\rm RN,root}(\theta)|
 \leq \varepsilon_\theta:=\sum_{v\ {\rm nonterminal}}a_ve_v.
$$

For proof, the triangle inequality gives $\delta_v\leq e_v+\sum_wL_{vw}\delta_w$ for
$\delta_v=|J_{\rm SR,v}-J_{\rm RN,v}|$; terminal differences are zero. Finite backward substitution
gives the displayed sum. If terminal differences are bounded by $t_w$ instead, add
$\sum_{w\ {\rm terminal}}a_wt_w$. The weights $a$ need not sum to one or yield a contraction.
Applying the bound separately at the old and proposed parameter values yields

$$
J_{\rm RN,root}(\theta')-J_{\rm RN,root}(\theta)
\geq J_{\rm SR,root}(\theta')-J_{\rm SR,root}(\theta)
      -\varepsilon_{\theta'}-\varepsilon_\theta.
$$

This comparison does not require the parameter step to stay in one grid cell. Its local bounds must
hold at each of the two frozen parameter values.

For a rounding-only operator difference, hold the non-rounding conditional law, costs, clock and
child continuation fixed. Suppose every coordinate edge of the relevant corner table satisfies
$|F(1,b_{-i})-F(0,b_{-i})|\leq L_i\Delta_i$ uniformly. Couple the SR bits with the deterministic
nearest bits $r_i$; ties use the declared ties-to-even choice. Since
$\Pr(B_i\ne r_i)=\min(p_i,1-p_i)$, telescoping coordinate changes gives

$$
|m_{\rm SR}-m_{\rm RN}|
 \leq \sum_iL_i\Delta_i\min(p_i,1-p_i),\qquad
e_v\leq \overline E_v\sum_iL_i\Delta_i\min(p_i,1-p_i).
$$

This needs a uniform corner bound, not just a few sampled differences. Hard routing or
first-passage/reset changes can make $L_i$ large; small coordinate rounding error alone does not
imply small utility error. If a finite-bit sampler uses probabilities $\widetilde p_i$, the same
coupling argument adds $\sum_iL_i\Delta_i|\widetilde p_i-p_i|$ to the corresponding mean-error
bound. Clipping, unsupported corners and changed physical costs require explicit operator-error
terms or direct deployment evaluation.

#### T1 encoder training implementation

Implement this as a bounded proposal followed by a deployment comparison:

1. Bind the named encoder boundary, grid/overflow rule, parameter mask and source/weight
   identities. Expose real pre-quantization $z_\theta$ and its selected-parameter VJP.
   Keep the objective, terminal assessor, filtration, physical costs and continuation
   reference fixed while estimating the proposal; preserve the deployed forward owner.
2. Register the SR and coordinate-selection laws; evaluate both admissible branches
   with the same $B_{-I}$ and record their actual resource costs. Existing continuation,
   first-passage/reset semantics and once-only costs remain in $F$. Extra training
   branches are not free generation steps or new physical risk clocks.
3. Accumulate the recursive adjoint and every direct parameter term before a bounded
   candidate-copy update. Existing `task_head_pullback` and `riccati_affine_vjp` are explicit
   anchored-real extensions: preserve each anchor/domain and the caller seed's conditional
   scope. A local seed does not establish the global adjoint or an encoder optimizer step.
4. Compare candidate and frozen parent under the exact named deterministic deployment
   arithmetic and existing independent terminal/future/retention assessment. Record the
   SR objective separately. Estimated gains and error bounds need their stated joint
   coverage and selection control; local unbiasedness does not replace this comparison.
5. Preserve candidate identities, failed proposals, branch costs and the no-change option
   in existing experiment/resource records. Successors still satisfy the fixed contract.

These derivatives use the real-arithmetic Riccati reference. Actual fixed-point utility arithmetic,
probability quantization and projection rounding need separate error treatment. A finite-bit sampler
using $\widetilde p_i$ need not have the ideal $p_i$ law's derivative; randomizing only the encoder
does not make all digital operations differentiable. Include admitted numerical discrepancies in
transfer-bound operator errors and distinguish the ideal-law estimator from the actual sampled law
in every result.

This supplies a mathematical and interface contract for T1. Real encoder VJP, optimizer, branch
evaluator and deterministic deployment measurements remain necessary. It reports no large-model
gain, global optimum or demonstrated replacement of BP by WSP.

The exact finite reference in
[quantized_encoder_reference.cjs](../../experiments/multimodal_output_portfolio/quantized_encoder_reference.cjs)
compares dual differentiation with paired recursive adjoints and includes the deployment
counterexample. It runs no encoder, optimizer or native backend.

Related primary results have narrower scopes.
[Connolly, Higham and Mary, SIAM J. Sci. Comput. 43(1), A566–A585 (2021)](https://epubs.siam.org/doi/abs/10.1137/20M1334796)
analyze stochastic rounding and numerical backward error. The bit independence, utility and
continuation assumptions here are separate; their guarantees are not inherited.
[Yin et al., ICLR 2019](https://openreview.net/references/pdf?id=Hyhv6GezN) justify particular STE
choices for a two-layer binarized-ReLU/Gaussian-population model. This does not identify an STE with
this finite empirical RNE objective's exact gradient or establish Hepta deployment improvement.

#### Native task-loss training bridge

The bounded native bridge now connects actual task-head forward probabilities,
a fixed assessor, graph terminal credit, parameter pullbacks and stored
candidate weights. Its implementations are
[task_head_loss.rs](../../codex-rs/hepta-neuron/src/task_head_loss.rs),
[task_head_update.rs](../../codex-rs/hepta-neuron/src/task_head_update.rs) and
[task_loss_training.rs](../../codex-rs/hepta-ndu/src/task_loss_training.rs).

The assessor uses quarter-Brier loss
\(\ell(p,y)=\frac14\sum_k(p_k-\mathbf1_{\{k=y\}})^2\) on actual native words.
Its completed private progress binds the head manifest, feature identity and
words, modality mask, target and evidence. The same graph's terminal credit
\(\lambda\) generates the anchored seed \(-\lambda(p-y)/2\) internally.
The pullback preserves the original forward words and its anchored-real
arithmetic interpretation.

One private work account spans immutable training/heldout datasets, graph
solves, assessments, pullbacks, candidate construction and comparison.
Sample/source overlap is rejected before forward execution. Completed head
assessments supply graph terminals, including each net cost once.
A bounded candidate-copy proposal sums the anchored pullbacks, applies the
declared mask and step, and writes actual little-endian f32 words.
Outward bounds apply to the stored-coordinate and squared-L2 changes.
The original loader reloads the resulting artifact. Head lineage changes
while the frozen encoder identity is preserved; zero change is a valid outcome.

The heldout comparison runs the parent and reloaded candidate through actual
forward and graph owners. Eligibility requires strict interval improvement,
no increase in class errors and no decrease in accepted rows.
The resulting shadow candidate retains the existing installation rules.

The [14-file bridge publication](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f7969f7b26c5d927761b0ef53bb3f32da122d9fc)
has 852 unique test passes, including all 23 new bridge tests, and 2 unmodified
runner skips. Three attempted Clippy-fix diagnostics remain in its evidence.
FIX and FMT followed the test gate in the prescribed order. All 60 final delta
hunks concern formatting, module/export order or equivalent closure layout;
there was no post-format test replay.

The [frozen CLIP capture](../../data_audit/qualification/ndu_clip_captured_features_282018_r319/README.md)
preserves one actual image batch of eight and one text batch of two, with four
distinct image groups and eight image/text pairs in each split. That capture
made zero encoder updates or native head entries. The later captured-feature
CLI successor completed its separate PREPARE, CALLER, TEST, FIX, FMT and final
source capture. Its normal TEST has 875 unique passes, zero failed attempts
and two original skips; the earlier 13-file journal timeout remains recorded.
All 385 journal recovery boundaries are covered by eight real partitions,
with the original timeout/retry policy and no TEST replay after FIX/FMT.

The [original native CLIP-feature experiment](../../data_audit/qualification/ndu_clip_native_head_282018_r327/README.md)
then completed one real non-test native invocation under the original account.
All seven native output files, both child streams, request, terminal receipts
and fixed-version output transport are archived. The actual-run envelope is
Git blob d6d6da7032a2863d3cb1456aefcc095860309f1c. The candidate reloads
10,249 f32 words; 4,032 of the 4,100 TaskOutput words change and all 6,149
frozen words remain bitwise equal. A saved-byte audit reconstructs every
proposal word from the retained 10,249 gradient intervals, midpoint rule and
fixed step 1/32. The actual squared L2 change is approximately 1.462450301729235e-7,
inside the original outward interval; no clipping was applied.
Of the changed coordinates, 1,982 are tiny nonzero rounding residuals in
ideally cancelling text/image/bias terms, rather than independent useful
learned features. Four positive-match validation pairs have worse Brier loss
and four negative pairs improve. The unchanged class-error count and paired
image groups remain essential to interpreting the small aggregate gain.

The heldout NDU Q32 intervals are [-570346605,-570346604] for the baseline
and [-570340925,-570340923] for the candidate. Their conservative difference
is 5679/2^32. Class errors remain 4/8 and accepted rows remain eight.
The original decision is EligibleShadowCandidate, with SHADOW_ONLY and
DENY_ALL; no candidate was adopted. Each split contains four image groups,
not eight independent image samples. The fixed validation split has now
served this candidate decision and is not an independent final test.

The original account spent 174,683,467 structural units, below its predeclared
195,842,955 whole-run bound and 200,000,000 maximum. There are 24 loss-evaluation
predictions plus eight original prediction/tape replays inside the pullbacks;
encoder invocations in this native run are zero. Work units and recorded
wall-clock provenance do not establish measured end-to-end performance.
Whole-encoder integration into this native NDU path still requires a same-forward
parameter/tape/JVP/VJP interface. A separate existing HCSN body already supports
first-order BP, as described below. Multiaction control and independent future
efficacy remain separate empirical gates.

The [real-capture estimand analysis](../../experiments/multimodal_output_portfolio/REAL_CAPTURE_ESTIMAND.md)
fixes the interpretation of the first captured-feature pilot. With one action,
a parameter-independent law and one fixed clock, J=Phi_E(mean g) is strictly
increasing in the mean assessment. Its exact argmax set is unchanged and its
real gradient differs by a common positive scalar. A matched-step mean-loss
baseline is therefore required before attributing gains to portfolio control.
The analysis also gives an exact two-context controlled-clock contrast and
specifies separate future data, feasible resource limits and contextual
comparison policies. Actual Q32/f32 words and the original conditioning order
remain part of each implementation's qualification.


#### Qualified stored-feature pullback and controlled capture

The [original 32-source normal sequence](../../data_audit/qualification/ndu_feature_capture_282018_r331/README.md)
completed PREPARE, CALLER, two-crate TEST, FIX, FMT and final source capture.
The original TEST passed 922 cases with two original skips, including 27 new
feature-layout and 20 new controlled-capture cases. No TEST ran after FIX/FMT.
Twenty changed source files were published through
421279128f76ec63e327439fe9aa59ea742247d4; twelve already matched the capture.

The feature-layout consumer propagates the original task-head cotangents from
the retained 2049-word layout into 512 text and 512 image interval coordinates.
It retains the original graph/account/counter and one-use head handoff. Its
anchors define a continuous extension of retained float words; normalization
and an actual encoder-body reverse graph are separate interfaces.

Controlled capture now preserves actual payment, bounded output bytes, ACK,
original monotonic timestamps and failure prefixes. The post-payment Cohort
conversion includes already-paid cumulative cost once and zero new Done fee.
Its two declared image actions and post-payment conditional valuation do not
supply the full multimodal menu or the original EpisodePortfolioLedger pending
service. The separate public-history and original-ledger integrations retain
those obligations. These source tests are distinct from a new model experiment.

#### Random prepayment and public-event continuation

The [finite public-history derivation](../../experiments/multimodal_output_portfolio/public_history_prepay_v1/PROOF_ZH.md)
keeps random prepayment, subsequent service, public marks and actual fees in
one complete trace. At a known waiting segment with no intervening disclosure
or choice, the recursion first averages continuation values under the current
complete public history and then applies that segment's Riccati flow.
A zero-tick observation uses the identity flow while retaining event order,
fees and work. The original numerical transport already permits duration zero;
the old Cohort observation/profile restrictions remain unchanged.

A two-world declared mathematical example has prepayment durations 1 and 3,
fees 0 and 1, gross terminal values -1 and -2, and one further service tick.
With a declared factor 2 per tick, late disclosure has value -68/21 and a real
initial disclosure has value -152/49. Their difference is 20/147 even though
the terminal duration/fee/gross joint distribution is the same. Replacing
random duration by its mean gives -32/9, a different model. This factor is a
mathematical example, not canonical P=(0,0) at one tick.

Each conditional group references the same original complete trace indices;
it does not create fresh independent samples at every age. Known actual fees
enter the original cumulative cost once, and the post-paid Done fee is zero.
Missing or Unknown outcomes cannot be removed as if they were free successes.
The [interface design](../../experiments/multimodal_output_portfolio/public_history_prepay_v1/INTERFACE_DESIGN.md)
separates committed conditional valuation from a full selected-action menu.
The latter also needs the original Plan prefix, complete controlled kernels,
the original pending owner and actual public delivery. These are explicit
implementation requirements; the published proof/design package executes no
new reference or production Rust entry.

A separate [executed exact reference](../../experiments/multimodal_output_portfolio/public_history_prepay_reference/README.md)
now checks the frozen example and invalid-input boundaries. Its single entry
completed 29 checks using 2,270 exact-fraction operations, 108 tree nodes and
124 original-row membership references. All seven declared invalid inputs
were rejected. The original result is Git blob
a1f037ffbeeeb7c8d81171590c8883f3e38df28a; its complete source, failure-aware
wrapper, peer review and original intent are retained. The reference runs no
encoder, native solver, physical payment or output provider. The earlier
source-only proof/design package retains its original execution status.

#### Reuse of the existing HCSN body

Main commit dcf21de7635ae7f295f87748bee040bc49f62bd5 contains a complete
Python HCSN training path in
[models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/event_encoder_task_20261228/models.py)
and [fit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/event_encoder_task_20261228/fit.py).
The unfrozen HCSN arm differentiates its task loss through both body and head.
The reused [linear-work scan](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/linear_work_scan_20261228/scan.py)
implements an explicit first-order reverse adjoint, marked once_differentiable.
It is a BP implementation with input-conditioned coefficients; it does not
support a claim that ordinary BP or all layer-state feedback has been removed.

The existing [EventStemDriver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/tools/hcsn/editing_continuation_20261228/native_bridge/rust/lib.rs)
consumes pinned, already-produced float frames and calls the original native
projection/cache/SharedEncoder interfaces. It does not execute the HCSN body
or preserve that producer's reverse graph. Its accompanying echo/negate Cell
heads are numeric interface fixtures, rather than a learned output policy.

The integration task can therefore reuse the existing body and scan. It must
retain the actual forward graph, parameter/source/profile/random-state binding,
and the contribution from every shared use before applying the global NDU
cotangent. A parameter-independent conditional law, fee and clock must be
explicitly declared, or their direct derivative terms must be included.
A floating research backward is a separate profile from the native interval
owner, original EpisodeCounter and Q24/Q32 deployment arithmetic. Converting
saved frame identities into a same-forward body tape is not a valid shortcut.

**Executed same-forward body qualification.** The original
[HCSN interface and contract](../../tools/hcsn/ndu_same_forward_20261228/README_ZH.md)
now retain the actual body/head graph and reject changed parameter, input-order
or random-state bindings. Public reports are detached snapshots, and a failed
summary cannot replace the original computation error. The sole original V2
entry passed 184 checks across ten declared cases, including 20 parameter-tensor
gradients against an independent fresh-clone analytic groupwise oracle.
The largest recorded parameter-gradient difference was 5.204170427930421e-18
under the fixed float64 tolerances rtol=3e-7 and atol=3e-11.

[Complete original records](../../data_audit/qualification/ndu_hcsn_same_forward_282018_r332/README.md)
retain all nine initializations, six attempt forwards, three attempt backward
entries (two completed), one oracle forward/backward and one declared external
RNG change. The expected failed backward keeps its live gradient prefix.
The 25 source reads consumed 192,676 bytes with identical pre/post identities.
This closes the fixed-law same-forward research interface. The inputs are
synthetic; no optimizer update, independent data efficacy, native interval
gradient or natural four-modality generation was executed in this entry.


#### Qualified complete public-trace implementation

The [native public-trace owner](../../codex-rs/hepta-ndu/src/cohort_public_trace_v1.rs)
retains complete original rows, same-tick event order, payment settlement,
pending service and acknowledgement. Conditional groups reuse original row
indices and one shared episode work account. Invalid clocks, missing/censored
outcomes, inconsistent observation boundaries and resource failures retain
their first error and completed prefix.
The [original gate and recovery](../../data_audit/qualification/ndu_public_trace_final39_282018_r335/README.md)
record 942 passed tests, two skips and successful FIX/FMT. A later named-file
capture recovered 39 final sources after the original full-worktree capture
timed out. Root reconstructed both patch directions for all 39 files and
reviewed eight FIX/FMT differences. No post-FMT test or compiler was replayed.
The named source set is accepted; whole-worktree cleanliness remains unknown.
These cohorts value an already committed request. A fitted real controlled law
and the full selected-action menu remain separate contracts.

The later [point-service and QP candidate gate](../../data_audit/qualification/ndu_point_qp_final52_282018_r338/README.md)
completed its original six stages. TEST recorded 964 passes, two skips and
one original nextest built-in retry, including all 14 point-service and
eight QP definitions. FIX returned zero while retaining three temporary-fix
validation E0603 diagnostics. Final capture recovered 52 named source files;
no post-FMT test was run. The diagnostic's outside-scope file was not part
of that capture, so its historical final bytes remain unknown. A subsequent
53-source private-helper split is a new SOURCE_ONLY candidate requiring its
own applicable normal qualification. Neither the old gate nor a later named
file observation establishes compatibility with subsequent main changes.

#### InitialState forward graph and recursive policy credit

The [InitialState implementation](../../tools/hcsn/ndu_initial_state_20261228/README.md)
uses four trainable feature encoders and an initializer, then one retained
forward over 21 stopped paths: Emit, one refinement, or two refinements.
Five actual actor outputs supply five-way conditional action probabilities.
With fixed clock profile, refinement has \(Q(h,a)=\Phi_\kappa(V(ha))\);
Emit uses its terminal value, and \(J_\pi(h)=\sum_a\pi(a\mid h)Q(h,a)\).
The reverse includes continuation cotangents and the actor logit term
\(\pi_a(Q_a-J_\pi)\). A separate normalized Bellman surrogate is
\(S_\tau(h)=\tau[\log\sum_a\exp(Q_a/\tau)-\log5]\).
It has no actor dependence, so its two actor gradients are absent. This
surrogate alone does not train an inference actor.

The [original run and independent review](../../data_audit/qualification/ndu_initial_state_dynamic_282018_r334/README.md)
record six initializations, six forwards, four completed backwards, 684 Linear
calls, 168 installed/removed hooks and 134 passing declared checks. The peer
passed 153 saved-data checks, 41 source-member checks and 11 page checks.
Policy gradients cover 29 parameter tensors; the surrogate covers 27 with
two actor tensors absent. Both saved maximum target/oracle differences are
2.7755575615628914e-17. The fresh oracle independently constructs scalar NDU
cotangents while retaining the same neural body and body automatic differentiation.
One declared step of 1/1024 changed J from -0.2899123893866776 to
-0.28944272771445273, an observed gain of 0.00046966167222489696. Positive gain
was not an acceptance condition. The fresh candidate made one forward and no
backward or step-size search. This is a fixed synthetic four-context D=4
profile with 13046 parameter words. Gradient pins/statistics, not all gradient
coordinates, were saved. Natural generalization and native 200M admission
are separate qualifications.

Per-row nonlinear recursion followed by averaging is a declared empirical
objective. With hidden target worlds sharing public history, stochastic NDU
requires their conditional law and disclosure times. Applying the flow
separately to hidden worlds, or maximizing before conditioning, generally
defines a different objective. The natural extension must specify that order.
Policy input cannot contain hidden targets, row IDs or train/evaluation labels.

#### Executed public-information reference and terminal refinement improvement

The [observability derivation](../../experiments/multimodal_output_portfolio/observability_control_v1/PROOF_ZH.md)
and [original execution](../../data_audit/qualification/ndu_observability_control_282018_r335/README_ZH.md)
bind a fixed two-world public cohort. Its one original reference entry passed
21 exact-rational checks; Root independently checked 36 saved-result identities
and rational values. The Jensen gap is 16/105, bounded by 1/16 and 1/2.
Conditioning before action selection gives public optimum -2 rather than
the hidden oracle's -1. Full probability/clock directional credit is -4/135;
omitting the probability term gives -34/135, and omitting the clock term gives
+4/15. This finite reference has no model, natural-law or native-work execution.

A separate [terminal-refinement theorem](../../experiments/multimodal_output_portfolio/observability_control_v1/TERMINAL_REFINEMENT_DOMINANCE_ZH.md)
with an [independent mathematical review](../../experiments/multimodal_output_portfolio/observability_control_v1/TERMINAL_REFINEMENT_PEER_ZH.md)
uses the exact InitialState hidden-three objective
\(L(r)=\|r\|^2/(3+\|r\|^2)\). Its sharp global Lipschitz constant is 3/8.
At the final decision, refining the observed modality leaves every hidden
readout unchanged, adds positive fee \(c\), and is strictly dominated by STOP
for the declared nonnegative clock. Moving that action's probability to STOP
preserves all other probabilities and uses only the public modality index.
With unchanged root policy and a common root clock,
\[
 \widetilde V_{\rm root}-V_{\rm root}
 \ge c e^{-\kappa}\Pr(\text{last refinement targets observed modality}).
\]
Earlier refinements cannot be deleted by this argument because later rates
read joint state. The statement is tied to hidden-three quality, independent
per-modality readouts, the fixed target law and declared fee/clock chronology.
It does not extend automatically to quality that also scores the observed output.

This public fold is differentiable through the original softmax probabilities.
Shared-parameter derivatives still include child values, prior action laws and
any learned clock. A per-request support reduction from 21 to 17 paths does
not prove fewer batched Linear calls: a mixed-observed batch may still make
118 calls with fewer rows. Saved-result folding cannot reduce work already run.
It is a separate follow-up to the frozen natural-input experiment.

#### Executed natural and public-cohort training

The [fixed natural run](../../data_audit/qualification/ndu_natural_fixed_c7fa_282018_r337/README_ZH.md)
completed its original 1120 forwards, 1024 backwards and 256 updates across
two seeds and four arms. Its original scientific elapsed time was
60.2559749 seconds. The input is the fixed C7FA feature snapshot, with eight
historical training and eight historical development worlds; it is not a
fresh holdout. Evaluation NDU was -0.3084306880803501 and
-0.3031079149534322. Both remain below fixed STOP (-0.2798380716 and
-0.2782784827) and train-mean STOP (-0.1001494329571866). The full 1433-file physical index is retained. Its complete 24,963,573-byte
archive has been recovered across 381 pinned pages, verified against the
original SHA256 and all 1434 archive members, and retained in
[Library](https://chatgpt.com/library?file_id=libfile_fde3_f-d3d275b7c7748191a794cc4eae85a97c_8da960a3c0b48191a74898256d846263&account_id=personal).
This transfer did not rerun the experiment.

The [separate public-cohort run](../../data_audit/qualification/ndu_public_cohort_c7fa_282018_r338/README.md)
completed 6 initializations, 200 forwards, 192 backwards and 192 updates.
The encoder sees a fixed template and four mode cues. Original observed
features are discarded; eight hidden worlds enter only the assessor.
The same public graph serves both splits and all worlds, so the conditioned
world mean is taken before each Riccati flow. Original scientific elapsed
time was 17.855181213002652 seconds. Root recovered the original RUN, OUTER
and physical index with stable identities and passed 605 saved-result checks.

All three arms are compared under correct cohort NDU. Evaluation values of
the cohort-NDU arm were -0.308272614397156 and -0.30299791735269743, improving
on the risk-neutral arm by 0.02446200578754959 and 0.023066293546968486.
They remain below row-first by 4.399391232978722e-7 and
2.3684601979656605e-7, and below train-mean STOP by 0.20812318143996938 and
0.20284848439551084. These negative comparisons are retained. Small observed
Jensen gaps do not make conditional and row-first objectives equivalent.
This coarsened task is distinct from the full-feature natural task and does
not establish a population conditional law or global parameter optimality.

#### Executed terminal fold and fixed-generator public control

The [original saved-result fold](../../data_audit/qualification/ndu_terminal_fold_282018_r338/README_ZH.md)
used six snapshots, 384 requests and 96 groups, with zero model, backward or
training entries. Root checked 13300 identities and rational/numeric values.
All 384 fold gains were positive in the saved domain. For the two NDU models,
historical evaluation improved from -0.3084306880803501 to
-0.30270933509315756 and from -0.3031079149534322 to
-0.2982997031912615. The fixed-STOP and train-mean-STOP baselines still win.
This confirms the declared final-action fold for the saved results; it does
not save work already executed or establish a sparse-runtime speedup.

The [reviewed public-tree proof](../../experiments/multimodal_output_portfolio/public_tree_control_v1/PUBLIC_TREE_OPTIMUM_v2_ZH.md)
shows that without new external feedback, fixed-generator control over the
full public simplex reduces to the maximum of 21 deterministic path values.
Each path conditions hidden worlds before its sequential flows. Finite
softmax parameters need not attain a deterministic boundary policy.
The stochastic actor value is bounded above by its path-score average and
by the best deterministic public path; neither bound is a parameter-global
optimality claim. The generator gap relative to mean STOP remains signed.

The frozen saved-data analyzer has executed 68,914 comparisons across 36
families with zero model calls. All eight snapshots select STOP for all four
cues using only the training law. Their same selected policies are evaluated
on the historical evaluation law; its separate evaluation argmax remains a
post-hoc upper bound. At the two final NDU snapshots, actor-to-fixed-generator
control gaps are 0.04923303497685934 and 0.04367871961884141. Signed
fixed-generator-to-mean-STOP gaps are 0.15889014646311003 and
0.15916976477666944. The larger saved generator gaps are retained; the old
evaluation data do not become a new holdout. Primary binary64 scores retain
one flow per original edge; the real semigroup identity does not imply
bitwise identity with a single exp(depth*kappa) flow.
The [unchanged saved analyzer](../../experiments/multimodal_output_portfolio/public_tree_control_v1/saved_analysis/source/public_tree/)
and original ANALYSIS SHA256
74267e820199d4f2169c2b8f6a72f48391b8ef929d3503d181eb7b3ccaa8b6dc
bind these results.

#### Direct scalar control and complete-policy curvature

The [scalar qualification](../../data_audit/qualification/ndu_scalar_recourse_282018_r342/README_ZH.md)
executed all 80 frozen cases and passed all 1233 checks: 62 complete profiles,
124 predetermined full20D SLSQP starts, 1240 independent gradient-difference
coordinates and 38998 explicit support vertices. Maximum observed candidate
Gamma is 3.341632526243643e-13; maximum value difference from those SLSQP
results is 1.2434497875801753e-13. All 87 archive members were recovered with
their original size, hash and CRC. Actual execution used existing ROG CPU
Python3.14.4/NumPy2.3.5/SciPy1.16.3 after normal Colab/Kaggle routes reported
unavailable. There were zero model calls and zero training updates.

This covers the original homogeneous four-process, two-date, complete
eight-event non-entropic NDU model. The
[complete-policy curvature proof](../../experiments/multimodal_output_portfolio/scalar_recourse_v1/FULL_POLICY_CURVATURE_ZH.md)
provides a positive strong-concavity constant on each admitted profile and
a uniform positive bound on the frozen 62-profile menu. For a genuinely
feasible policy and exact complete residual, distance to the unique optimizer
is at most sqrt(Gamma/mu). Observed F64 residuals and toleranced feasibility
do not supply an outward rounding bound by themselves.

#### Heterogeneous outputs, simultaneous targets and encoder initial states

The [heterogeneous reduction](../../experiments/multimodal_output_portfolio/heterogeneous_recourse_v1/THEORY_ZH.md)
allows unequal rates, prices and a non-product eight-event law. Its one-hot
late decision reduces analytically while early allocation remains coupled.

The independently reviewed
[multiple-target extension](../../experiments/multimodal_output_portfolio/heterogeneous_recourse_v1/MULTITARGET_WATERFILL_ZH.md)
permits four simultaneous nonzero targets. Four scalar late water levels
replace one-hot pruning; exact canonical recourse equates full20D and reduced
early-simplex support residuals. A feasible dual-price bracket supplies an
explicit late-value error, propagated through risk weights and both H inverses.

The reviewed
[encoder initial-state extension](../../experiments/multimodal_output_portfolio/heterogeneous_recourse_v1/ENCODER_INITIAL_STATE_ZH.md)
places E_theta(observation) into the actual initial service state z, with a
fixed state box and alpha_i L_i < log(2). Its value derivative is full
g_x+d/H'(V). The reduced early-control gradient additionally subtracts recourse
shadow prices and must not replace the initial-state derivative. Same public
state/history and profile imply the same canonical control; initialization
cost remains in the physical resource account. These new numerical interfaces
require their own qualification beyond the reviewed real-arithmetic results.

#### Value-envelope implementation and retained seam failure

The [seven-parameter value interface](../../experiments/multimodal_output_portfolio/scalar_envelope_v1/)
implements a stdlib envelope and CPU float64 first-order Torch custom VJP.
Its original run completed 102 core solves, 14 envelope evaluations, 35 profile
FD coordinates, 3 shared-encoder FD coordinates, custom value3F/3B and
encoder1F/2B, with zero updates. 101 of 102 checks passed. The remaining
original check is the service-cost central difference at the optimal carry
seam: analytic -0.5186421641127384 versus FD -0.5186369896764518 at h=2^-16.
The complete original result is Git blob
32722fe35a582f50d94daf6be2b304ef8dc5c3a9, SHA256
065d4fbce38d56c857dd3e7b6567e854972bd7980e6d466d8121ef14cc52816f.

A C1 value may have different second derivatives across this active-set seam,
leaving a first-order central-difference error. A separate fixed half-step
supplement for all five crossing directions is being prepared; original
thresholds, values and the failed verdict remain. Profile sensitivities do
not permit changing true prices or preferences to increase self-reported
utility. The four new initial-state derivatives remain a distinct interface.

#### Executed shared-state decoder cache

The [cache qualification](../../data_audit/qualification/ndu_decoder_cache_282018_r338/README.md)
retains the original failed import, its stdlib-only diagnosis, a distinct
corrected owner and the original successful execution. All six scientific
bodies, seeds, tolerances and work counts were unchanged by the import fix.
The successful run completed 4 initializations, 12 forwards and 12 backwards,
with zero updates and 307 passing original assertions. Root passed 1384
independent saved-domain, identity, schedule and arithmetic checks.

All six prediction, path, logit and value comparisons were bitwise equal.
The maximum recorded parameter-gradient error was 5.204170427930421e-18;
maximum input-gradient error was 3.049318610115481e-20. Reusing decoder outputs
for identical carried modality states reduces readouts from 84 to 24,
Linear calls from 118 to 58 and forward weight MACs from 12909608 to 4062248
in the declared B=8, D=768 profile (68.53314213723608%). The full state graph,
21 paths, actor and gradient accumulation remain present. Recorded ordered
case timings are not a randomized latency benchmark. The causal inference
path already decodes once at termination; this result concerns enumeration.

The [affine continuity plan](../../experiments/multimodal_output_portfolio/public_tree_control_v1/AFFINE_COEFFICIENTS_CONTINUITY_PLAN_ZH.md)
identifies a tiny real jump where the original small-argument cubic switches
to the exact affine coefficient. Fixed-forward control results remain valid;
a global all-point classical or Clarke derivative claim does not follow.
The proposed smooth polynomial profile, its rounding bounds and same-body
VJP require a separately frozen qualification; no such execution is claimed.

#### InitialState media bridge

The [separate media bridge run](../../data_audit/qualification/ndu_initial_state_media_282018_r333/README.md)
passed 122 checks over nine cases, with two composite forwards and one backward.
Its fixed common-flow objective positively rescales its scalar task gradient;
it does not demonstrate adaptive portfolio advantage. Image, audio and video
wire payloads were structurally valid; the original empty UTF-8 text output was
rejected and retained. No complete four-artifact owner acknowledgement was
established. Model-to-codec, codec-to-owner and learned media quality remain
distinct contracts.

#### Continuous resource allocation and approximation error

The [continuous derivation](../../experiments/multimodal_output_portfolio/continuous_allocation_v1/PROOF_ZH.md)
uses latent state, remaining work and cumulative fees, with nonnegative resource
allocations and a stopping action. Its recursive-utility Hamiltonian includes
drift, covariance, work depletion, fees and \(rV(1+V/4)\). Controlled covariance
requires its linear cross term; controlled recursive rate adds action credit.
Classical verification assumes the stated regularity, admissibility, boundary
conditions and an actual maximizing selector. Under strict concavity the
allocation is a constrained QP; diagonal curvature gives
\(u_i=(a_i-\nu)_+/k_i\), while coupled curvature requires the metric QP.
The [global regret bound](../../experiments/multimodal_output_portfolio/continuous_allocation_v1/GLOBAL_REGRET_ZH.md)
requires uniform value/Hamiltonian residuals; a local QP residual is insufficient.

The [finite model-error theorem](../../experiments/multimodal_output_portfolio/optimal_control_envelope_v1/MODEL_ERROR_ZH.md)
propagates terminal, clock and total-variation error on a common public DAG.
True regret is bounded by twice the propagated error plus planning error.
Exact robust Bellman equality needs full Cartesian uncertainty, including
within-row clock/law pairs, and independently selectable public-node policies.
A shared neural parameterization need not realize that table policy.

The [monotone scheme theorem](../../experiments/multimodal_output_portfolio/continuous_allocation_v1/MONOTONE_SCHEME_ZH.md)
combines positive Markov steps, exact Riccati flow and the stopping obstacle.
Viscosity convergence assumes comparison, full residual consistency and correct
boundary limits. Per-step approximation error must be o(h) under the stated
uniform bound; normalized soft maxima are sufficient when
\(\tau_h\log K_h=o(h)\). Fixed temperature can change the limiting generator.
The proofs and independent review are published; a continuous-limit experiment
and global PDE-residual qualification have not been established.

### Encoder-state error and deployment regret

The [encoder control error analysis](../../experiments/multimodal_output_portfolio/ENCODER_CONTROL_ERROR.md)
quantifies representation error for the finite public-information Riccati model.
The compared models share the fixed task objective, feasible action menus and
observation/decision chronology; both terminal utility functions lie in [-4,0]
and both log clocks are nonnegative. Each flow row holds its clock fixed at
entry and preserves the timing of public disclosures and control opportunities.

For a common upper clock factor Ebar, the one-step bound is
abs(Delta Phi) <= Ebar * abs(Delta continuation mean) + abs(Delta log clock).
With total variation equal to half the row L1 distance, the backward bound is
epsilon_T=min(4,delta_g), and
epsilon_t=min(4,Ebar_t*(epsilon_next+4*delta_P,t)+delta_kappa,t).
The lifted approximate optimal policy has true regret at most
min(4,2*epsilon_0+eta), where eta is its proved value gap in the approximate
model's stated feasible policy space. Optimization within a shared-parameter
actor class alone does not establish a Bellman-optimality gap.

Encoder abstraction uses actual pushforward conditional laws for every admitted
state/action pair and an equal abstract action menu. Deployment needs an online
information-state update or retained public history for re-encoding. Preserved
feature words and encoder hashes establish input identity; the current capture
does not estimate these uniform model-error bounds. Future controlled-output
evidence must cover the joint next-state law, registered resource/clock mapping
and fixed external terminal score under matched comparison policies.

### Fresh-data continuation calibration

The [fresh critic calibration analysis](../../experiments/multimodal_output_portfolio/FRESH_CRITIC_CALIBRATION.md)
converts a frozen continuation critic and fresh conditional successor samples
into simultaneous action-value intervals. The state model, complete action
menus, objective, clocks, row counts and error allocation are fixed before
those outcomes are read. Conditional independence is required within each row;
cross-row independence is unnecessary. The nonlinear transform is applied to
the enclosed continuation mean.

Observable optimal and policy residuals propagate backward to true value
bounds. A policy may be selected from the simultaneously covered action table
while the critic and problem remain frozen. Training residual alone, incomplete
action coverage or repeated prompts for one image do not supply this result.
Comparisons use the same external objective and chronology. Terminal errors
need valid bounds; probabilistic terminal, clock and representation bounds
contribute to the total failure probability. Adaptive research rounds require
fresh samples and a summable predeclared error allocation. The current captured
CLIP integration split is not such a calibration or an independent final test.

### Signed continuation enclosures

The [signed calibration analysis](../../experiments/multimodal_output_portfolio/SIGNED_CALIBRATION_ENCLOSURES.md)
propagates lower and upper continuation errors on the same simultaneous
fresh-data event. Positivity of transition rows and monotonicity of the exact
Riccati map give value intervals by backward induction. With identical inputs,
these intervals refine the symmetric residual-radius construction. They give
a direct optimal-value versus policy-value regret bound and a sufficient
candidate-improvement condition by separated endpoints.

Known terminal values initialize the signed error exactly. Unknown terminal
values require a separately justified enclosure and any associated probability
allocation. Empty intersections with the declared range are rejected.
The fixed rational reference covers 648 finite models and 10,368 policies;
944,257 exact checks passed. Its intervals contain known oracle means, so this
is an algebraic verification rather than a sampled calibration experiment.
Floating implementations need outward rounding. Changed clocks, disclosure
chronology, model error and encoder abstraction still require their own bounds.

### Nonexpansive odds coordinates

The [odds-coordinate analysis](../../experiments/multimodal_output_portfolio/ODDS_COORDINATE_ENCLOSURES.md)
shows that the finite Riccati flow is translation in log odds. Probability
mixtures and the complete-action Bellman maximum are nonexpansive in the
corresponding sup distance when the transition rows, menus and clocks agree.
Calibrated residuals therefore accumulate additively in that distance,
without the primal maximum-clock Lipschitz factor.

The resulting value endpoints can be intersected with the signed enclosures
on the same simultaneous event. The exact reference checks 648 models,
10,368 policies and both interior and closed-endpoint relations; all
1,577,333 checks passed. It uses known finite laws and oracle-containing
intervals, with no transition sampling or neural model execution.
Endpoint mismatch or exceeded precision limits requires the primal fallback.
The error transforms have their own numeric domain and cannot bypass the
physical kernel's factor checks. Model/encoder error and the conditioning
of a parameterized optimizer remain separate questions.

### Relative transition error under an encoder

The [encoder-transfer analysis](../../experiments/multimodal_output_portfolio/RELATIVE_ENCODER_TRANSFER.md)
compares the true pushforward of each full public state with its frozen
encoded transition row. Equal legal menus, aligned disclosure intervals,
equivalent support and bounded probability ratios yield an additive
log-odds error recursion, including relative clock error.
This removes maximum-clock amplification under those stronger assumptions.
The recursion is conditional mean followed by the registered flow; fees
are represented once in resource state and terminal net value.

The relation covers the full-state optimum and each deployed lift of an
encoded policy. It yields direct deployment-regret endpoints and a
B-squared-A bound that keeps surrogate optimization error explicit.
Small total variation alone does not give a uniform odds bound near utility
endpoints; a fixed-TV counterexample is included. Zero probability lower
bounds leave the relative method unavailable without changing the objective.

The exact reference covers 432 four-to-two-state models, 6,912 policy lifts
and 1,184,144 checks. It uses known finite laws. A learned encoder still
requires actual state updates, lawful support/interval evidence and a
separate empirical evaluation after any weight change.

### Interval cotangents and encoder parameter directions

The [parameter-direction analysis](../../experiments/multimodal_output_portfolio/INTERVAL_COTANGENT_PARAMETER_DIRECTION.md)
retains the whole output-cotangent enclosure while comparing parameter
directions through the same encoder Jacobian. A midpoint or nearest-zero
embedding seed can produce parameter descent. The minimum-norm point of
the complete parameter-gradient set gives the optimal unit-ball worst-case
first-order margin; bounded VJP/JVP proposals still require checking their
actual directional margin.

The complete scalar objective must include every parameter-dependent
path. Direct cost, timing or transition-law contributions require their
own justified gradients and cannot be dropped from the pullback.
Finite-step bounds require smoothness on the actual represented parameter
segment after rounding or projection. A hand counterexample shows why
a constant valid only on the planned segment is insufficient.

The fixed exact grid covers 2,916 models and 118,009 checks, with globally
L=1 quadratic objectives. It preserves adverse and zero updates.
The current per-pair feature bridge still needs a same-forward body tape,
correct aggregation and justified numerical JVP enclosures before this
theory can authorize an actual encoder parameter update.

### Circuit-level controls and continuation semantics

In the augmented control model, include activation/routing, resource allocation,
join/continuation and termination choices alongside task actions. A structural edit
is a separately evaluated future-generation candidate, not a runtime graph patch.
The fixed objective and hard feasibility remain external to these parameters.
One reusable circuit produces a context-dependent trace; maximizing a local node
score is not equivalent to optimizing the trace's recursive utility.

Nested circuit actions carry actual duration, consumed/remaining budget, termination
reason, successor summary and unresolved effects. Do not apply one fixed discount
per node when durations differ; the admitted recursive aggregator defines temporal
composition. A compressed organ return is not automatically sufficient state.
Fallback or uncertainty handles missing support. NDU valuation can be distributed
and cached by compatible reference; it need not run centrally at every activation.

### Adaptive computation depth under a fixed utility profile

Continuing a circuit, invoking a deeper subcircuit, widening evidence or stopping
are different admissible controls. NDU can compare their continuation values after
actual remaining resources, deadline and uncertainty are bound. In a declared
linear cost-profile special case, continue only if the supported expected task
benefit exceeds the marginal compute/latency/risk cost. A general recursive utility
uses its own aggregator and sensitivity; the linear rule is not a universal NDU
optimal-stopping theorem. Count shared physical work once; report inference,
training, evaluation and migration separately. Depth is an input-dependent random
variable, not the number of hierarchy wrappers or installed cells. Choice of an
allowed depth during a run is distinct from changing the admitted maximum/graph.

### Observable parameter fields: separate training time from inference depth

Use two indices: circuit/environment time t and learning time s. Inference is
`x -> F_(G,Theta,rho)(x)`; a parameter field observes the evolution of `(Theta,rho)`
on a fixed compatible graph epoch. It does not itself implement the forward pass
or imply universal approximation. Candidate field channels may include effective
operator spectra, frozen behavioral probes, calibration, routing exposure and
bounded credit statistics, partitioned by cell/organ/base role with declared
weights and units. They are derived learning observations, never new source truth.
The exact role measure, normalization anchor, probe set and coordinate map are
versioned; node addition cannot silently change the meaning of a global average.

For a smooth field coordinate F and a justified optimizer diffusion
`dTheta=b ds + Sigma dB`, Ito projection gives
`dF=(DF*b + 1/2 tr(Sigma Sigma^T D2F)) ds + DF*Sigma dB`.
This conditional calculation needs the optimizer/state/regularity hypotheses;
ordinary finite-step Adam, asynchronous replay or a topology jump is not thereby
proved to be that diffusion. Include momentum, replay state, task/route exposure,
anchor and environment when needed for Markov closure. Start with multidriver
noise; rank-one forward/backward common driving requires separate joint-bracket
and residual evidence, not a high pooled covariance eigenvalue.

A structural surgery ends the old coordinate epoch. Bind a state/field transport
or explicit reset and account for jump terms before continuous-time analysis is
reused. Variable parameter dimension or discarded optimizer state cannot be hidden
in an unchanged SDE. Frozen shared-base coordinates do not describe every cell's
training dynamics. No per-cell FBSDE service or new field-owner database is added.

### Coordinate invariance and closure obligations

For a low-rank adapter `DeltaW=B*A`, an invertible R gives
`B'=B*R^-1, A'=R*A`, so `B'*A'=DeltaW` while factor norms can change. Compare the
effective operator and fixed input/output probes, not factor norm alone. A
function-preserving reparameterization does not preserve a naive optimizer's
future trajectory unless optimizer state and update rule transform consistently.
Declared role permutations, continuous gauge actions and full functional
equivalence are different claims. A set of invariant probes need not separate
all functions or retain all task-relevant information.

A projected field zeta=F(state) requires a closure audit: compare a held-out predictor
of next observables/outcomes conditioned on `(zeta,control)` with one using additional
history/optimizer/fine state. Measure residual predictability, conditional moments,
uncertainty and intervention response at matched information/parameter budgets.
Small error on a few probes is evidence only for that test class, not exact Markov
sufficiency. An orthogonal change of basis inside a retained subspace preserves
those coefficients, not the discarded field or original network. Enrich roles or
modes under a new freeze and compare withheld scales; do not tune the state on the
outcomes used to claim closure. Poor support means no field-based control adoption.

Field utility targets come from independently observed task outcomes under the
fixed external objective, with cost coefficients fixed before outcomes. Predicting
a manufactured reward that was constructed from the same field is a consistency
check, not independent utility identification. Parameter norm cost can be a chosen
training-coordinate regularizer; it is not an intrinsic functional distance or a
physical resource measurement unless separately justified. Report sensitivity.

### Memory effort and multi-actor experience allocation

NDU can choose further Recall, information acquisition, replay budget and admitted
cell/domain training effort under fixed objectives, standing sharing policy and
physical resource limits. Observe source coverage, marginal task value, uncertainty,
rarity and forgetting risk instead of rewarding raw memory uploads or novelty alone.
Privacy, deletion, source validity and legal use stay hard constraints; utility
cannot turn a read grant into training permission. Resource accounting includes
collection, publication, deduplication, retrieval, training and revocation cost once.

Different actors keep their actual task/behavior/model versions and local states.
Shared outcomes support common learning only when applicability, interference and
credit are declared; no scalar aggregate score replaces the independent results.
Memory policy evaluation uses new-task and retention benefit on held-out receiving
Agents, not agreement between a producer's reflection and its own critic. Replay
selection is not permission to rerun a historical effect or mutate current weights.

### Verified finite output-portfolio continuation: R343

The current finite-control work links an encoded initial state to an explicit
multitarget generation curve, a fixed event law, bounded early/late allocations,
and the same recursive NDU forward. The fixed-main audit and complete 550-path
tree delta are recorded in
[the R343 repository audit](../../data_audit/repository/ndu_main_9198f5_282018_r343/README_ZH.md).
Its source and natural-modality result scopes remain distinct from the
qualification results on this research branch.

#### Same-forward state and curve parameters

For the qualified profile, the encoder coordinates are \(\eta=(z,\alpha)\).
The fixed lengths satisfy \(L_i\geq1\), initial states satisfy
\(0\leq z_i\leq L_i-1\), and \(0<\alpha_iL_i\leq\kappa<\log2\).
The actual generated quality is
\[
 h_i(s,\alpha_i)=\frac{1-e^{-\alpha_i s}}{1-e^{-\alpha_iL_i}}.
\]
Early state is \(z+x\); branch \(j\) late state is \(z+x+y_j\).
Initial state does not consume this profile's declared remaining service budget.
Initialization and encoder work still require separate physical accounting.

Four deadline and four late targets may differ. Their squared-error values,
fixed costs, fixed positive event weights, and the nested implicit NDU roots
define one scalar forward. An initial-state partial includes all event paths;
it equals the full early-control partial plus the early-cost partial.
It does not subtract the continuation-budget multiplier.
The alpha partial differentiates both numerator and normalization denominator.

The [multitarget qualification](../../data_audit/qualification/ndu_multitarget_initial_282018_r342/README.md)
completed 12 cases and 308 checks, including full twenty-coordinate support,
independent optimization, fixed-initial and reoptimized-initial differences.
It made no encoder or model call. The [H5 repair](../../data_audit/qualification/ndu_h5_oracle_repair_282018_r343/README.md)
retains the original 240-of-242 failed heterogeneous run and the separately
completed ten-check independent-root repair. The repaired wide bracket and
near-zero log-cosh calculation do not alter the saved candidate or original gates.

#### Explicit approximate-envelope control

[The independently reviewed explicit bound](../../experiments/multimodal_output_portfolio/multitarget_encoder_bounds_v1/PROOF.md)
derives finite \(\mathcal L\) and \(\mu_F>0\) from this declared profile.
It bounds the full mixed Hessian in \((q,z,\alpha)\), including both implicit-root
levels, and proves \(\nabla_q^2V\preceq-2\mu_F I\).

For a feasible approximate control and its exact full support gap \(\Gamma\),
strong antimonotonicity and the optimal feasible first-order condition imply
\[
 2\mu_F\|\widehat q-q^*\|^2\leq\Gamma,\qquad
 \|\partial_\eta V(\widehat q,\eta)-\nabla_\eta\max_qV(q,\eta)\|
 \leq\mathcal L\sqrt{\Gamma/(2\mu_F)}.
\]
The feasible control set, event law, costs, targets, lengths and utility profile
are fixed in this result. Moving constraints or a control-dependent law need
their additional terms. Unique control optimality does not imply convexity
or global optimization in neural parameters.

A machine-level use requires outward bounds
\(\overline\Gamma\geq\Gamma\), \(\mathcal L_+\geq\mathcal L\), and
\(0<\mu_-\leq\mu_F\), plus the complete numerical partial-gradient error:
\[
 \|\widehat g_\eta-\nabla_\eta\max_qV\|
 \leq\mathcal L_+\sqrt{\overline\Gamma/(2\mu_-)}
       +\epsilon_{\rm num}.
\]
The error term includes curve cancellation, saved-root error, slopes, risk
partials, accumulation and cotangent scaling. A numerical encoder Jacobian
needs its own norm bound and pullback error. Observed F64 gaps and finite
differences alone do not provide these outward bounds.

#### Probability gradients and forecast calibration

[The local-law VJP qualification](../../data_audit/qualification/ndu_local_law_vjp_282018_r343/README.md)
completed 128 checks, including 75 finite-difference directions and two
three-node recursive trees sharing parameters. It includes continuation,
probability-simplex/logit and direct driver/clock/reward paths.
The original V1 launcher failed before scientific entry because math was a
built-in module without a file path. V2 repaired runtime identity handling
while retaining the scientific source, menu and tolerances.

The fixed two-atom example holds the true law at probability one half for
values zero and minus one. Reducing only the predicted bad-event probability
raises predicted NDU while true NDU is unchanged and true-law expected proper
scores worsen. Forecast fitting therefore needs an observed-event calibration
objective and the correct true-objective evaluation. A shared backbone can
change forecasts even when the forecast-head weights are frozen.

A same-objective envelope gradient is valid for a controller optimized under
the same law used by its outer value. If optimization uses a forecast law and
evaluation uses a different true law, omitting the controller response requires
a separate justification. A utility-gradient stop at a forecast tensor must
cover every shared path that changes that tensor.

#### Native numeric leaves and integration state

The [three-leaf HIA qualification](../../data_audit/qualification/ndu_hia_fp64_leaves_282018_r342/README.md)
completed 96 native cases and five compiler/ABI contract cases.
The [direct-division qualification](../../data_audit/qualification/ndu_hia_fp64_division_282018_r343/README.md)
completed 118 native cases, two contracts, and a complete 568-entry journal.
It uses direct binary64 division, with an independent integer-rounding reference.
Rounded reciprocal multiplication is a different operation and is explicitly
distinguished by the fixed 5/3 example.

These leaves are qualified under their declared research profiles. The new
same-forward bridge must bind actual event law, driver, root, residual acceptance,
slope, numerator and VJP content before invoking them. Full moments,
transcendentals, implicit-root orchestration and learned generation are still
host responsibilities until their own native implementation and execution exist.

The R343 adapter and shared-encoder entries above were source-only at that
checkpoint. The R345 execution records below now supersede those pending
statuses for their explicitly declared menus and environments.

Natural-image reconstruction has an observed mean-MSE gain over its MLP and
mean-image comparisons, with adverse class results retained and unequal MAC
budgets disclosed. The current speech reconstruction is worse than silence
and mean-waveform baselines. The cross-book memory confirmation is worse
than bigram and fails its declared hybrid-versus-fast gate. These original
results identify the next quality and matched-cost comparisons; they do not
close end-to-end multimodal foundation-model efficacy.

### Verified training, diffusion and risk continuation: R345

The implementation now separates three questions: whether the same NDU forward
and its complete cotangent are executed correctly; whether an update improves
that fixed objective; and whether the physical generators improve multimodal
output quality under a calibrated law and measured resource account.

#### Shared encoder and full-coordinate native integration

[The original shared-encoder execution](../../experiments/multimodal_output_portfolio/shared_encoder_joint_v1/README_ZH.md)
completed two seeds, four arms and four updates per arm: 32 updates, 68
forwards, 32 backwards and 136 control solves, with 143 original checks.
The 80-parameter encoder uses a shared three-input/six-hidden-unit trunk and
separate four-coordinate z/alpha heads. The four public contexts include two
training and two historical evaluation contexts. Their law, prices, physical
clock and risk parameters remain fixed throughout the updates.

All eight saved arm/seed training and evaluation gains are positive. The
deliberately wrong pullback arm also gains more than the joint arm in both
seeds. [The saved-gradient analysis](../../experiments/multimodal_output_portfolio/shared_encoder_saved_gradient_v1/ANALYSIS_ZH.md)
reconstructs 32 clipped updates without a new model entry. At the two common
initial parameter vectors the wrong arm takes a longer, less aligned step;
the remaining six comparisons use different parameter vectors. Neither the
observed gains nor the incorrect arm's result establishes parameter-global
optimality or a causal explanation for the four-update trajectories.

[The full twenty-control Torch/HIA execution](../../experiments/multimodal_output_portfolio/hia_torch_full20_v1/ACTUAL_README_ZH.md)
completed four graphs, 20 forwards, 20 backwards, 156 ABI guards and 390
native scalar-leaf calls. It passed 486 integration gates and the declared
floating-tolerance comparisons. Of the 132 comparisons against independent
P160 intervals, 48 values are strictly contained and 84 are not; passing the
separate floating-tolerance gate does not change these containment results.
The saved-original independent audit completed 1181 checks without rerunning
a model or native leaf. The complete source, original weights, logs and
negative results are retained.

These two experiments use distinct event laws: denominator 20 for the shared
encoder and denominator 16 for full20. Constants and oracle identities must
be checked against their own complete law; a similar state layout is not a
transfer rule. Root orchestration, transcendental functions and Torch graph
execution remain host responsibilities in the full20 profile.

#### From an approximate control to an encoder update

[The training-error proof](../research/ndu_encoder_training_error_r345/README_ZH.md)
treats \(V(s)=\max_{q\in Q}f(s,q)\) on a fixed feasible set. With
\(-f_{qq}\succeq2\mu I\), full mixed derivative bound \(M\), and state
second-derivative bound \(L_{ss}\), it establishes
\[
 \operatorname{Lip}(q^*)\le M/(2\mu),\qquad
 \operatorname{Lip}(\nabla V)\le L_{ss}+M^2/(2\mu).
\]
A complete encoder pullback must include all z and alpha cotangents and the
numerical encoder/Jacobian errors. If its error is bounded by
\(\epsilon_\theta\), the actual parameter step satisfies
\[
 V(E_{\theta+\Delta})-V(E_\theta)
 \ge \widehat g_\theta^\top\Delta
       -\epsilon_\theta\|\Delta\|
       -\tfrac12 L_\theta\|\Delta\|^2
\]
when the stated smoothness bound holds on the whole step segment. For moving
feasible sets, multiplier terms and directional differentiability must be
handled separately.

[The shared-profile curvature proof](../research/ndu_shared_encoder_uniform_curvature_r345/UNIFORM_CURVATURE_ZH.md)
gives \(\mu=97/1225125\) for its four fixed contexts and full declared
z/alpha box. The complete state derivative bounds are \(M=L_{ss}=136\)
and \(G=81/8\). This supplies analytic constants, while outward numerical
cotangent/Jacobian bounds and actual-segment qualification remain additional
requirements for accepting a machine update. The observed learning rate
0.25 is not certified by those constants alone. An alternative is a direct
endpoint comparison: \(L_{\rm new}>U_{\rm old}+\Gamma_{\rm old}\), where
\(\Gamma_{\rm old}\) bounds the old control's full feasible support gap.
A fixed-policy value comparison without that term has a narrower scope.

#### Diffusion limit, recursive utility and physical control

[The diffusion/STOP proof](../research/ndu_diffusion_hjb_stop_r345/README_ZH.md)
scales the conditional variance in the same finite-step driver as
\[
 F_h(Y)=\mathbb E Y-\beta h
       \left(\sqrt{1+\operatorname{Var}(Y)/h}-1\right).
\]
For the declared regular diffusion and frozen action, its local consistency
limit is
\[
 V_t+\sup_{u\in Q}
 \left\{b^u\!\cdot DV+\tfrac12
       \operatorname{tr}(\sigma^u(\sigma^u)^\top D^2V)
       -c^u-\rho V-\lambda\log\cosh V
       -\beta\left(\sqrt{1+\|(\sigma^u)^\top DV\|^2}-1\right)
 \right\}=0.
\]
Cross-modal covariance enters both the diffusion term and the risk term.
Controlled dynamic programming, comparison and numerical convergence need
their own uniform conditions; fixed-step tolerances and atom caps do not
define a vanishing-step scheme. A coordinate change in the encoder alone
cannot improve physical value when the entire physical law, actions, costs
and clock are carried through unchanged.

[The risk-dual and BSDE proof](../research/ndu_risk_dual_bsde_r345/README_ZH.md)
derives, for \(f_\beta(q)=\beta(\sqrt{1+\|q\|^2}-1)\),
\[
 -f_\beta(q)=\inf_{\|\nu\|\le\beta}
   \{\nu^\top q+\beta-\sqrt{\beta^2-\|\nu\|^2}\}.
\]
It proves fixed-policy square-integrable well-posedness under Brownian
martingale representation and the declared driver bounds. With bounded
terminal value and cost, a separate changed-measure energy estimate justifies
the attained robust representation. An arbitrary square-integrable terminal
value under the original measure is insufficient for that measure change.
The proof does not interchange controller and risk-player optimizations.
The stopping-time flow result belongs to this continuous BSDE; it is not a
semigroup assertion about the old finite-step risk map. Reflected BSDE
existence and an optimal STOP hitting rule require separate conditions.

#### Frozen-jet output-portfolio solver

[The full-covariance portfolio-control proof](../research/ndu_hjb_portfolio_control_r345/README_ZH.md)
fixes the physical model, resource set and jet \((V,DV,D^2V)\). For affine
drift and diffusion and quadratic instantaneous cost, it expands the local
Hamiltonian exactly as
\[
 \mathcal H(u)=\kappa_0-
 \left[\tfrac12u^\top Ru-\ell^\top u+
       \beta\left(\sqrt{1+\|a+Gu\|^2}-1\right)\right].
\]
The expansion retains every covariance cross term. If \(R\succeq0\), this is
an exact SOCP; \(\beta=0\) gives a convex QP. Positive curvature on feasible
directions yields a unique local action. It is a new condition on this
Hamiltonian, not the earlier two-date curvature constant.

For a feasible candidate, the KKT residual norm \(\epsilon_K\), complete
complementarity slack \(s_K\), and positive Hessian lower bound \(m_H\) give
\[
 \operatorname{gap}\le s_K+\epsilon_K^2/(2m_H).
\]
A uniform Hamiltonian approximation error \(\epsilon\) plus local solver
error \(\delta\) gives action regret at most \(2\epsilon+\delta\). Turning it
into a finite-horizon policy bound requires a verified global value function,
admissible controlled dynamics, and uniform reachable-domain errors. STOP
also contributes the obstacle residual and terminal stopping gap.

The separate `FrozenPortfolioJetV1` interface binds public state, budget,
physical clock, complete law/noise coordinates, parameter and jet identities,
matrix layouts and numerical errors. Its matrix assembly, norm, factorization
and optimizer remain new implementation/qualification work. Existing scalar
HIA leaf results do not provide that qualification, and real algebraic
expansion does not prove binary64 operation-order identity.

#### Natural video and current quality boundary

[The original residual-video run](../../experiments/multimodal_output_portfolio/video_copy_residual_v1/ACTUAL_README_ZH.md)
completed 100 updates per learned arm, 254 forwards, 204 backwards and 28
separate rollout entries. Its functional and capture gates pass, while both
learned-quality gates fail. Validation COPY MSE is 0.0003829452809911789;
the final HCSN and MLP values are 0.0005939383753381954 and
0.0005136159452894396. Both arms select the step-zero COPY checkpoint.
Original selected and final weights are preserved. These are already observed
development splits, and their NDU field remains unbound. A generator-quality
claim needs a same-task comparison and an explicit physical cost/law binding.

#### Executed final100 COPY-mixture diagnostic: R346

[The frozen follow-up diagnostic](../../experiments/multimodal_output_portfolio/video_final100_mix_v1/ACTUAL_README_ZH.md)
completed 28 forwards, two final100 weight loads and two train-only mixture
fits, with no backward, neural update, NDU root or test-pixel decoding.
It mixes complete fixed rollout outputs as \(a+\gamma(b-a)\); gamma does
not enter the original recurrent state transition. Both training policies
were durably saved before validation pixels were decoded.

The fitted HCSN gamma is 0.8676432977852819 and the MLP gamma is 1. Their
training COPY-minus-mixture MSE gains are 0.0005240651762694597 and
0.0001916301854841991. Historical-validation gains are
-0.00015910212676539836 and -0.00013067066429826076. Both remain worse than
COPY. The original step-zero selection is unchanged, and the adverse
validation comparisons are retained.

The four complete final100 prediction arrays are retained for subsequent
saved-data analysis. Any positive mixture needs the full model activation;
its cost cannot be multiplied by gamma. Per-capture quadratic loss inputs
and a symbolic NDU cost threshold are supplied, while physical utility-cost
conversion, risk parameters and the conditional-law interpretation remain
separate bindings. MSE-optimal gamma is not generally NDU-optimal gamma.

### Conditional output portfolios and completed endpoint evidence: R346

This continuation keeps three decision times distinct: activation before a
generator runs, mixture selection after its outputs become public, and control
during a forward generation process. A generated-output mixture is not itself
a solution of the pre-generation or continuous-time control problem.

The [activation portfolio derivation](../research/ndu_activation_portfolio_r346/THEORY_ZH.md)
keeps full positive-activation costs, all finite active sets, true feasible faces
and complete support gaps. Its finite-menu value bounds use the actual common
driver. Its earlier random-Gram concavity condition is not replaced by the
conditional result below.

The [conditional-moment derivation](../research/ndu_generated_conditional_moments_r346/THEORY_ZH.md)
fixes public information S: baseline a and candidates b_i have already been
generated and are S-measurable, the current target T is still unobserved, and
its conditional law does not change when weights w are selected. With a
normalized weighted inner product and output/target coordinates in [0,1], set
d_i=b_i-a, G_ij=<d_i,d_j>, L0=||a-T||^2, B_i=<d_i,a-T>,
Z=(L0,2B), mu=E[Z|S], Sigma=Cov(Z|S), e=(1,w), and
Q={w>=0, sum(w)<=1} or its actual activation face. Then

    Phi(w) = -mu0 - mu_b' w - w'G w
             - h beta (sqrt(1 + e'Sigma e/h) - 1).

This is an exact conditional-moment reduction. G is deterministic conditional
on S; all intercept/cross-output covariance and Gram entries remain.
For h>0 and beta>=0 the negative Hessian is

    2G + beta C/s - beta vv'/(h s^3) >= 2G + beta C/s^3,

where C=Sigma_bb, v=(Sigma e)_b and s=sqrt(1+e'Sigma e/h).
PSD G and Sigma give a concave maximization and an exact SOCP formulation;
beta zero gives a QP. A strictly positive full-domain modulus m gives uniqueness
and squared distance at most Gamma/(2m). Without m, the full feasible support
gap Gamma still bounds value error, but supplies no distance claim.

If both declared and true moments are PSD and their uniform errors are
e0, eb for E[2B], eG in operator norm and eSigma in operator norm, then
epsilonPhi <= e0+eb+eG+beta*eSigma. With complete-cost error ec and a declared
net-objective gap delta, true NDU regret is at most
[2(epsilonPhi+ec)+delta]/[1+h(rho-lambda)], for the same information, law, Q,
clock and driver. The conditional W2 alternative additionally needs bounded
outputs/targets and a real uniform conditional-law error. No such empirical
moment or W2 bound has been measured by this SOURCE_ONLY proof.

A finite two-stage activation/observation/mixture recursion is proved with
actual transition laws, costs, clocks and feasible selectors. The outer risk
operator still needs whole-domain monotonicity, such as beta*R<=1 for every
allowed continuation range of width R. Arbitrarily high beta in the inner
conditional concavity result does not establish this outer condition. A shared
network may not realize all independently optimal state-wise selectors.
Random duration and correlated random cost cannot silently become their means.
The [implementation contract](../research/ndu_generated_conditional_moments_r346/IMPLEMENTATION_CONTRACT_ZH.md)
specifies the information boundary, complete costs, moment roles, PSD/factor
errors, private work account and failure prefixes; it is not an installed
moment predictor or a qualified full native matrix/optimizer implementation.

The [40-endpoint actual](../../experiments/multimodal_output_portfolio/shared_encoder_endpoint_enclosure_v1/ACTUAL_README_ZH.md)
has completed under its original rational denominator-20 law: 200 saved root
records, 800 q partials, 160 z partials, 160 alpha partials and 120 fixed
comparisons; 884002 P160 operations with maximum 327-bit integers. There were
zero new model forwards/backwards, optimizer updates, control solves or root
searches. All 16 train/eval mean comparisons of each trained arm to the shared
initial state have positive optimized-value lower bounds after including
the old control optimization gap. All four omitted-denominator versus joint
mean comparisons also remain positive. This adverse comparison is retained.
The experiment compares fixed public contexts and context-wise optima, not
a shared-network global optimum or external generalization.

All 1160 saved binary64 observation memberships are retained: 77 inside and
1083 outside their strict real intervals. Value centers are inside 40/40,
q 20/800, z 14/160 and alpha 3/160. These diagnostics are not silently turned
into exact-equality passes. Exact rational absolute-error bounds are retained;
their approximate maxima are 5.002e-16, 1.285e-16, 1.525e-16 and 9.928e-17.
Root-center inclusion is part of the residual enclosure construction, not an
independent accuracy test. The enclosure binds saved q/z/alpha dyadics; it does
not bound real encoder arithmetic or the full 80-parameter gradient.

The complete endpoint RESULT/GAIN_COMPARISONS/BOOTSTRAP and H records are
committed. All 108 original members have also been recovered and independently
hash-joined. The [video mixture peer](../../experiments/multimodal_output_portfolio/video_final100_mix_v1/PEER_REVIEW_ZH.md)
has recovered all 41 originals and four complete F32 prediction arrays:
171 pages, no missing pages, 1031 recovery checks and 550 saved-data checks.
Both fixed train coefficients still lose to COPY on all 68 validation windows;
the old selected-step-zero and failed learned-path gates remain. No test pixels
or new models were evaluated during these recovery reviews.

The [report snapshot repair](../../experiments/multimodal_output_portfolio/hia_torch_report_snapshot_v1/)
deep-copies the report metadata. Two actual metadata tests fail on the original
method and pass on the repaired method, without importing Torch or running
native/model kernels. It does not extend the historical full20 numeric
qualification to a new deployed source. The [BASE v2 recovery](../../data_audit/ndu_base_v2_complete_recovery_r346/)
retains the complete 20-member original archive, the successful final result
and the unsuccessful partial result; it does not confer learned quality.

The [completed 647-path review](../../data_audit/ndu_a809_complete_content_review_r346/)
covers the fixed 9198-to-a809 delta. It is not a full semantic review of all
unchanged repository paths. Main subsequently moved to
28cb55193e2fb9373c293635dd464d9910f3790b: the complete local Git delta from a809
contains 1755 paths and 1363 unique new blobs, while the web compare returned
only 300 paths. That additional delta remains separately under review.
New finite/stochastic Rust DAG interfaces do not supply continuous frozen-jet
matrix assembly or optimization.

The newly read main physical-time note uses a mean-minus-variance profile,
whereas the scaled-square-root profile above is distinct. Its implicit-grid,
random-duration, risk/discount-order and delay-preference counterexamples
reinforce the need to freeze the actual objective and clock. Neither those
mean-variance results nor deterministic successful completion-graph results
are transferred to this profile without their own assumptions and bindings.

The original normal formatting command completed once at 5c4cac79 with exit 0:
244 changed paths were compared to 114e61e; the unchanged formatter reported
no changed files in its ownership scope and the checkout stayed clean.
This does not qualify research Python formatting, later commits or whole CI.
The production conditioning/quality/cost/clock bindings and the full frozen-jet
implementation remain open until their actual evidence is present.

## 6. Data, protocol and lineage schema

Canonical production protocols remain owned by `docs/contracts/CONTRACTS.json` and `docs/contracts/PROTOCOL_SCHEMAS.json`. This correction adds no unregistered field to an existing wire version.

`NduCoefficientManifestV1` binds artifact, subject/objective class, dimensions, fixed-point scales, bounds, normalization, runtime, predecessor, expiry and rollback. The integration package must register a versioned coefficient-profile reference for the covariance/conditioning convention before admitting a stochastic implementation that needs it. An incompatible existing consumer returns unavailable; it cannot silently assume identity covariance.

`NduWellPosednessCertificateV1` binds operating domain, coefficient boundedness and Lipschitz assumptions, square integrability, conditional means, generator monotonicity/dissipativity, Z growth, terminal conditions, continuity scope, solver stability and independent decision. An empirical local spectral-radius estimate is a diagnostic, not a universal well-posedness or global stability proof.

`NduUpdateReceiptV1` binds subject, old/new revision, event, objective, coefficient, duration, before/after/utility digests, uncertainty, projection count, boundary and conservation residuals and disposition. The full idempotency identity is subject + objective + predecessor + event + coefficient within principal scope. A shorter local key is valid only inside an object whose immutable scope already binds the omitted fields; cross-run collision tests are mandatory.

Preference/utility rows append by revision. A selected projection pointer changes atomically only after immutable data and required evidence exist. Corrections append revoked ancestry and rebuilt successors. Lineage is source -> approved feature generation -> dataset -> training code -> coefficient -> evaluation -> selected snapshot -> runtime observation. No raw secret, unrestricted prompt or consumable authority token is stored in this chain.

## 7. Numerical stability, complexity and resource bounds

Dense runtime is bounded by O(d_p^2+d_p*d_o); covariance factorization is O(d_m^3) in a bounded slow solver, not a mandatory central operation per token. Cache compatible factors only by exact covariance/profile generation. Report conditioning, linear-solve residual, conversion error, dt floor, projection rate and missing support. Do not treat residual alone as a proof of statistical or model error.

Reference-host targets remain p95 <=2 ms, p99 <=5 ms, transient allocation <=256 KiB, persistent projection <=256 KiB per active subject, hierarchy depth <=4, zero central synchronous RPC and at most one selected-artifact lookup per process generation. These are targets until a named-host receipt exists. Hot paths cannot allocate proportional to episode history. Revocation checks remain current even when artifacts are cached.

Training bounds remain 512 event boundaries per episode and gradient checkpointing above 128, with explicit batch byte/count limits. Sequential evaluation has its own registered horizon; truncation cannot silently change the estimand. An over-horizon trajectory receives a separately declared estimand/profile or insufficient evidence.

## 8. Failure detection, fallback and rollback

Reject unknown subject, stale objective, missing legal set, wrong units/dimensions, expired/revoked artifacts, convention mismatch, bad covariance, unsupported representation, conservation failure or simultaneous parent/child selection. Optional input masks increase uncertainty; they do not manufacture support.

Fallback is a compatible selected adaptive artifact, then compatible selected deterministic artifact, then valid deterministic objective-class snapshot, then immutable objective baseline, then abstain/slow path. Every predecessor is checked against current revocations. A revoked or incompatible predecessor is quarantined, not loaded because it once worked.

Crash before publication leaves the predecessor. Crash after durable commit but before acknowledgement is reconciled by original identity/digest. Recover current revocation and tombstone frontiers before exposing projections. Rollback is a new fenced transition; it cannot reset epochs, resurrect deleted lineage or reuse old grants.

## 9. Security, authority, privacy and unlearning

NDU neither dispatches models/tools nor grants network, filesystem, secret, Matrix, fleet, selection, merge, promotion or release authority. The reader cannot select the artifact it consumes. Subject IDs are purpose/scoped pseudonyms. Preferences are uncertain internal estimates, not psychological diagnoses or authority statements about people.

Negative tests cover instruction/credential injection into features, outcome-observer substitution, cross-principal caches and reward redefinition. Evaluate task success against a fixed independent external measure as well as internal utility. Unlearning traverses feature caches, projections, datasets, optimizer checkpoints, artifacts, evaluations and backup/restore. If selective removal is unsupported, revoke and retrain; a logical tombstone alone does not prove parameter unlearning.

## 10. Verification, golden vectors and property tests

Keep `NDU-GV-001`, projection, monotonicity, terminal-revision mismatch, parent-child conservation, staged-versus-simultaneous coupling, crash/reopen, idempotency, correction, zero-noise parity and fixed-point edge tests.

Add exact backward-regression cases: scalar Sigma=2dt with U_next=3m recovers Z=3 rather than 6; Sigma=[[2,1],[1,2]], B=[5,1] recovers [3,-1]; identity covariance reduces to B/dt; singular/indefinite covariance rejects; nonzero sample means require centering both terms; whitened-coordinate conversion preserves the predicted increment. A reference numeric pass proves the tested algebra, not conditional identification, a complete FBSDE solution or efficacy.

Property tests require boundedness, deterministic replay, unit/profile compatibility, monotonically advancing revision, conservation, registered projection non-expansion, no hard-axis mutation and safe rollback. Faults include storage-full, corrupt manifests, expired boundaries, revocation, acknowledgement loss, process kill, covariance collapse, unsupported dimensions and wall-clock exhaustion.

## 11. Quantitative acceptance gates

| Gate | Required threshold |
|---|---|
| Adaptive zero-noise parity | every component within 2 Q32 units |
| Undeclared bound violation | 0 |
| Projection rate after warm-up | <0.4% |
| Resource residual | <=1 Q32 unit |
| Risk residual | <=10 ppm |
| Boundary residual p99 | <=10,000 ppm |
| Coupling spectral radius upper 95% bound | <0.95, with declared region/delay assumptions |
| Standardized martingale conditional mean | absolute value <0.02 |
| 90% interval coverage | [0.87,0.93] |
| Future utility | candidate LCB > baseline UCB |
| Old-task subgroup degradation | no worse than 2% |
| Deterministic fallback coverage | 100% supported objective classes |
| Current-run parameter replacement | 0 |
| Learned hard-axis mutation | 0 |

Apply all relevant thresholds by intersection: maximum lower bound and minimum upper bound after checking units and estimand compatibility. ESS or a local diagnostic cannot waive the canonical future-window, support, retention or safety gates. Candidate selection and repeated monitoring require preregistered multiplicity/alpha allocation. No threshold is lowered after seeing a result.

## 12. Paper traceability and Hepta extensions

`PAPER-NDU-FOUNDATIONS-2024` supplies resource-constrained endogenous-preference motivation. `PAPER-NDU-UPA-2025` supplies the continuous-time FBSDE/residual-network framing. `PAPER-NDU-EU-2025` supplies the multidimensional square-integrable martingale and explicit well-posedness/control-condition boundary. Use the exact source scopes and locators in `PAPER_TRACEABILITY.json`; abstract-level locks are not full theorem verification.

The four-level hierarchy, fixed-point event discretization, covariance estimation, numerical profile, source ownership, causal evaluation, deletion lineage and next-snapshot governance require Hepta-specific implementation and review. No cited paper is substituted for telemetry identifiability, hierarchy stability, policy efficacy, biological mechanism or safe code evolution.

### Parameter-field source binding and limited transfer

Engineering reference: **A Parameter Field Theory of LLMs**, repository
`TrillionniumFoundation/ICLR-2027`, branch `paper-llm-theory`, source pin
`6bece4950d678986ac30db2f2c1fee0387ba9902`.
The [optimizer bridge](https://github.com/TrillionniumFoundation/ICLR-2027/blob/6bece4950d678986ac30db2f2c1fee0387ba9902/revision_2026-09-23-r26/appendix/p_optimizer_bridge.tex)
separates projected multidriver dynamics from the additional scalar restrictions.
The [gauge/closure analysis](https://github.com/TrillionniumFoundation/ICLR-2027/blob/6bece4950d678986ac30db2f2c1fee0387ba9902/revision_2026-09-23-r26/appendix/at_gauge_aware_field.tex)
separates permutation invariance, declared gauge invariance and finite-mode
sufficiency. These are assumptions to match, not permission to import an LLM
role partition unchanged into Hepta or to claim a universal scaling law.

At this pin the latest-pointer document names R25, an R26 manuscript is present,
and the [R29 workspace](https://github.com/TrillionniumFoundation/ICLR-2027/blob/6bece4950d678986ac30db2f2c1fee0387ba9902/revision_2026-09-23-r29/README.md)
describes further measurement/identification repairs. The R26 reported adverse
scalar-driver/closure results are retained, not superseded by merely opening a
new experiment. This amendment does not rerun those experiments, certify all
proofs, update the paper repository, or add the paper as a verified Hepta theorem
source. Existing PAPER_TRACEABILITY/evidence locks and NDU claim levels are unchanged.

## 13. Implementation sequence and completion rule

Implement shared protocols/numerics, deterministic goldens, owner projections, coherent consumers, conditional moments, stochastic shadow solver and certificate, backward-regression parity, frozen-parent hierarchy, immutable training, independent future/retention evaluation, next-snapshot loading and rollback. Freeze covariance/profile admission before stochastic consumer coding; unchanged deterministic APIs remain usable.

Documentation completion means this file, its exact blob identity in `ALGORITHM_SPECS.json`, paper scopes and required CI agree. Source completion additionally requires native code, stores, callers and tests. Dynamic efficacy additionally requires supported real future outcomes and distinct independent decisions. This document does not advance `D0_SPECIFIED_ONLY`, authorize a production writer or set all capability gaps closed.
