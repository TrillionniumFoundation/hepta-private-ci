# Budgeted joint multimodal generation under Neural Differential Utility

Research derivation, 2026-12-14. Repository baseline:
`7f467abbd6d64bf4c939010d2f0863499f3fd09c`.

## 1. Answer and relation to the existing implementation

The proposed training and inference principle is mathematically coherent as a **resource-constrained control problem over a joint conditional generation process**. The controllable portfolio consists of computation, neuron/expert activation, refinement, synchronization, and stopping decisions. A terminal joint output, or a stream of jointly evaluated outputs, supplies the task outcome. Merton's formulation motivates dynamic programming and marginal resource valuation; its asset-return formula requires additional assumptions that generation does not automatically satisfy [R1].

This work uses the existing NDU specification's meanings. In particular, `P` denotes an endogenous preference state, `U` recursive utility, and `Z` utility sensitivity to an identified martingale driver. A semantic encoder embedding is a new generation state `X`, **not a substitute definition of `P`**. NDU subjects remain system/domain/agent/episode; a modality or neuron is not another subject type.

At the baseline above, the repository already contains:

| Existing surface | Implemented role relevant here | Additional object needed for dynamic generation |
| --- | --- | --- |
| [`NDU_FBSDE_SPEC.md`](../../../docs/learning/NDU_FBSDE_SPEC.md) | Augmented action/parameter control, recursive utility, conditional `Z Sigma = B`, two clocks, training and inference separation | A concrete joint generation transition law and a qualified control solver |
| [`modality_portfolio.rs`](../../../codex-rs/hepta-ndu/src/modality_portfolio.rs) | MP1 compares externally supplied action values, reserves decoder work, and records refinement/output acknowledgements under a fixed profile | Values derived from a supported continuation model, and measured generation transitions |
| [`generation_rollout.rs`](../../../codex-rs/hepta-ndu/src/generation_rollout.rs) | Completed joint-rollout evidence is mapped into the existing NDU evaluator; exact requested modality set and frozen identities are bound | A controller producing those rollouts and an independent source of outcome measurements |
| [`CONTINUATION_NATIVE.md`](../v6/CONTINUATION_NATIVE.md) | Four standardized linear continuation heads with a zero STOP entry, verified on a retained fixture | A declared value/advantage convention, calibration, future outcomes, and policy evaluation |

The proofs below concern explicitly stated control models. They do not reclassify an existing transport adapter or a finite numerical fixture as a trained multimodal foundation model. They add concrete optimality and implementation criteria to the earlier design.

## 2. Define the state, objective, and controllable process

Let `C` be the observed input bundle, including text, audio, images, video, timestamps, and a missing-modality mask. Define

\[
 h=E_\theta(C),\qquad X_0=H_\theta(h,M_{\rm out},\xi_0),\qquad
 S_k=(X_k,D_k,P_k,B_k,T_k,H_k;h,J,\theta_{\rm selected}).
\]

`D` contains discrete tokens, completion flags, and alignment state; `B` is the remaining resource vector; `T` is elapsed physical/logical time; `H` contains additional history required for the Markov assumption. `J` is the fixed objective and required output contract. A distributional generator needs randomness in the initial state, subsequent diffusion, or token sampling. A deterministic initial state under a deterministic ODE produces one deterministic output for that condition. A compressed embedding is not automatically sufficient state.

An action can choose a neuron/expert, refine one or several latent components, acquire additional approved observations, synchronize modalities, set a bounded sampling control, or emit. The transition

\[
 (S_{k+1},c_k,\Delta t_k)\sim K_\theta(\cdot\mid S_k,a_k)
\]

must describe the **joint** successor. A text action can change future audio/video quality through shared context; independent modality transitions are a special assumption. Completed outputs are `Y=D_theta(S_tau)`, where `tau` is the stopping event. A representative external outcome is

\[
 G_J(P_\tau,Y)=\sum_m\alpha_m q_m(Y_m,C)
 +q_{\rm coherence}(Y,C)-q_{\rm failure}(Y,J).
\]

The displayed decomposition is optional. The complete `G_J` need not be additive, differentiable, or known exactly. In the repository's bounded numeric transport, its registered normalization must map into the declared utility range. The metric definition and its weights stay fixed while a candidate is optimized; a learned critic estimates this target from external outcomes.

Requested modalities are constraints. An audio-only answer does not fulfill a request for synchronized audio and video merely because it has higher utility per compute. Missing, optional, and required modalities are separate states. Abstention remains a feasible disposition with its own declared value, not a successful joint generation.

Resource coordinates require different accounting laws. MACs, energy, and bytes transferred may be additive; peak memory is a maximum/occupancy constraint; parallel wall time is determined by the critical path. Pending jobs and reserved capacity belong in state when concurrency matters. Controller, critic, encoding, decoding, and synchronization work all consume resources.

## 3. An exact finite model suitable for an independent oracle

First register the expected-return special case of NDU. Let there be at most `H` continuation events, finite states/actions, a known joint transition kernel, nonnegative resource charges `c`, and a bounded terminal emission value `g`. Let `ell` be an optional declared utility penalty; `g` includes any terminalization utility penalty once. A hard resource constraint remains separate from these penalties.

Let `e(s)` be a valid upper bound on the cost of a legal terminal action from `s`. A continuation is admitted only when, for every successor in its supported transition law,

\[
 c(s,a,s')+e(s')\le b
\]

componentwise. Emission is admitted only when its required outputs are available and its actual charge is bounded by `e(s) <= b`. If these conditions do not hold, use the separately defined failure/abstention terminal condition. This conservative admission profile can exclude other physically feasible strategies; the optimum below is over its admitted policies. For stochastic unbounded costs, the hard guarantee requires bounded/preemptible execution; an expectation bound cannot replace it.

The Bellman recursion is

\[
 V_H(s,b)=g(s,b),\qquad
 V_k(s,b)=\max\left\{g(s,b),\max_{a\in A_k(s,b)}
 \left[-\ell(s,a)+\sum_{s'}K(s'\mid s,a)
 V_{k+1}(s',b-c(s,a,s'))\right]\right\}.
\]

Here `g(s,b)` is eligible only when a legal joint emission is affordable. A state with no admitted terminal or continuation action has value bottom (`-infinity` mathematically, `None` in the implementation). The terminal boundary applies to feasible states; no zero-valued abstention is added implicitly. The implementation additionally requires the current state to retain an immediate emission reserve before considering continuation.

The state includes duration if it affects terminal value or the deadline. A discounted profile uses its registered duration-dependent discount, rather than one identical discount per neuron activation.

**Proposition 1: exact finite optimality and budget feasibility.** Under the preceding assumptions, backward induction returns the supremum expected return among the admitted history-adapted policies; a deterministic Markov policy attains it. Every executed trajectory respects the modeled resource budget and retains a terminal reserve.

**Proof.** At `H`, the terminal value is exact. Suppose `V_(k+1)` is the attainable optimal continuation value. Conditional on the first action and successor, no policy can earn more than that value; taking the displayed expectation and maximum therefore upper-bounds every policy. Choosing an attaining action and the already constructed successor policies achieves this bound. Finite action sets ensure an argmax exists. This proves optimality by induction. Independently, if `b >= e(s)` and an admitted action occurs, then `b' = b-c >= e(s') >= 0` for every supported successor. Induction preserves this reserve through the entire path, and terminalization costs at most the reserve. Randomizing actions cannot increase a finite maximum. The result requires the declared state to be sufficient; state aliases can invalidate the transition law. QED.

An expected-cost counterexample is immediate: with budget 1, an action costing 0 or 2 with equal probability meets the expected budget but exceeds it on half the trajectories. Measured costs that exceed their declared upper bounds are model failures and must be recorded as such.

**Proposition 2: zero STOP is an advantage convention, not a universal value.** Let `Q_emit(s)=g(s)` and let `Q_a(s)` be the continuation values on the same utility scale. Subtracting `g(s)` from **every** action preserves the argmax and gives `A_emit(s)=0` and `A_a(s)=Q_a(s)-g(s)`. Setting only the STOP entry to zero while retaining absolute continuation values can change the decision.

**Proof.** A common state-dependent additive constant cancels in all action comparisons. For the second statement, take `g=0.8` and `Q_continue=0.7`: the correct decision is emit, while comparison with an unnormalized zero STOP continues. QED. This is an interface requirement to check in the V6 head's training labels, not an assertion that its existing fixture uses the wrong convention.

**Proposition 3: a useful critic approximation bound.** Suppose an approximate action-value table satisfies `|Q_hat_k-Q*_k| <= epsilon_k` uniformly over reachable feasible actions, including emit. Its feasible greedy policy has value loss at most `2 sum_(j=k)^(H-1) epsilon_j` at event `k`, with exact terminal value.

**Proof.** For an optimal action `a*` and the selected `ahat`, insert the two approximation errors around `Q_hat(a*) <= Q_hat(ahat)` to obtain `Q*(a*)-Q*(ahat) <= 2 epsilon_k`. After selecting `ahat`, the remaining loss is the expected successor loss. Induct on the remaining horizon. QED. An empirical MSE or a small Bellman residual is not this uniform error assumption; numerical, statistical, representation, and transition-model errors must be separated.

**Joint-output counterexample.** Two modalities have states `(i,j)` in `{0,1}^2`, terminal value `g(i,j)=i*j`, unit work per refinement, budget 2, and utility penalty 0.1 per step. Each single refinement has negative immediate net value, so a myopic policy stops at value 0. The two-step policy has value 0.8. Its advantage is complementary generation, not diversification of interchangeable assets.

**Joint-law counterexample.** Let each of two outputs be a fair bit. One generator always emits equal bits; another always emits opposite bits. Their marginals are identical, but the joint consistency reward `1{Y1=Y2}` is respectively 1 and 0. Independent marginal losses cannot identify the dependence required by the task.

## 4. General recursive NDU and hybrid continuous dynamics

For the full recursive profile, replace ordinary conditional expectation by the registered monotone conditional aggregator:

\[
 U_H=G_J(S_H),\qquad U_k=\mathcal R_{J,k}
 (S_k,a_k,\operatorname{Law}(U_{k+1}\mid\mathcal F_k)).
\]

Backward optimization remains valid for finite states if these aggregators are dynamically consistent, monotone in the continuation random variable, and policies can be pasted after each state without violating additional cross-history constraints. The same induction applies: replace each successor continuation by its larger optimal value, use monotonicity, and select an attaining action. A static terminal mean-variance or static CVaR objective does not acquire ordinary Bellman recursion simply by being called NDU. It needs the corresponding state augmentation, precommitment formulation, or time-consistent dynamic risk construction [R8]. Vector-valued utility additionally needs a fixed scalarization or a set-valued Pareto recursion.

For an analytical continuous model, stack continuous generation and preference coordinates into `z=(x,p)` and retain discrete state `d` and budget `b`. A controlled generator can be

\[
 \mathcal L^a v = F^a\!\cdot\nabla_zv
 +\tfrac12\operatorname{tr}(\Sigma^a\Sigma^{a\top}D_z^2v)
 -c^a\!\cdot\nabla_bv
 +\sum_e\lambda_e^a\,[v(J_e(s))-v(s)].
\]

`J_e` includes token updates, state changes, and their resource debits. The covariance has cross blocks between generation and preference coordinates and between modalities. Text can use a discrete autoregressive process or a qualified CTMC; converting a token to an embedding does not make token sampling a Brownian diffusion. Generator Matching and discrete flow matching provide published constructions relevant to this mixed process [R4, R5].

For a scalar recursive utility with Brownian and compensated jump drivers,

\[
 dU_t=-f_J(t,S_t,a_t,U_t,Z_t,K_t)dt
 +Z_t\,dW_t+\sum_e K_{t,e}\,d\widetilde N_{t,e},
 \qquad U_T=G_J(S_T),
\]

the smooth Markov candidate has `Z = grad_z(V)^T Sigma^a` and `K_e = V(J_e(s))-V(s)`. Its HJB is

\[
 0=\partial_tV+\sup_{a\in A(t,s)}
 \{\mathcal L^aV+f_J(t,s,a,V,Z^a,K^a)\},\qquad V(T,s)=G_J(s).
\]

**Conditional verification.** Suppose an admissible selector attains the supremum, a sufficiently regular integrable solution `V` satisfies the terminal/resource boundary conditions, and the scalar BSDEs are well posed and obey comparison for the chosen jump driver. Then `V` dominates the value of every admissible policy, and the selector attains `V`.

**Proof.** Under any policy, Ito's formula gives drift `partial_t V + L^a V`. The HJB makes it `-f_J-delta`, with `delta >= 0`. The resulting BSDE for `V(t,S_t)` has the same terminal value and a nonnegative added driver relative to the policy's BSDE. Comparison gives domination. For the maximizing selector, `delta=0`, so uniqueness gives equality. QED. Existence of such a smooth solution, comparison, a sufficient filtration, and a usable selector are hypotheses; a small neural PDE residual does not prove them. A viscosity/nonsmooth theory or additional orthogonal martingale is needed outside this scope.

The repository's general-driver regression remains `Z Sigma_increment = B_crossmoment`. The Brownian expression above is a special coordinate convention, not a replacement for the registered conditional-covariance convention.

### An explicit entropic driver for continuous and token-jump generation

For one fixed admissible policy and constant `eta>0`, define

\[
 U_t=-\eta^{-1}\log E_t\exp\left[-\eta\left(
 \int_t^T r_s\,ds+G(S_T)\right)\right].
\]

Assume the exponential terminal variable is integrable, the relevant martingale
has the stated representation, the continuous driver satisfies
`d<M>_t=Q_t dt`, and compensated counting processes have predictable intensities
`lambda_(t,e)`. Index simultaneous correlated changes as joint marks `e`; do not
treat a joint event as independent single-modality jumps. With
`dU=-f dt+Z dM+sum K_e dNtilde_e`, the exact special-case driver is

\[
 f_t=r_t-\frac{\eta}{2}Z_tQ_tZ_t^\top
 -\frac1\eta\sum_e\lambda_{t,e}
 \left(e^{-\eta K_{t,e}}-1+\eta K_{t,e}\right).
\]

**Derivation.** Put `A_t=integral_0^t r_s ds`. The definition makes
`exp[-eta(U_t+A_t)] = E_t exp[-eta(A_T+G)]` a true martingale. Ito's formula with
jumps gives its relative drift as
`eta(f-r) + eta^2 ZQZ^T/2 + sum lambda_e(exp(-eta K_e)-1+eta K_e)`.
Setting that drift to zero yields the displayed driver. This uses the actual
exponential conditional expectation; cancelling a local drift alone would not
establish the required true-martingale property. An additional orthogonal driver
requires its own contribution.

In the Markov HJB, `K_e=V(J_e(s))-V(s)`. Combining this driver with the jump part
`sum lambda_e K_e` of the ordinary generator leaves
`-sum lambda_e(exp(-eta K_e)-1)/eta`, so the compensator must not be counted twice.
For small `eta K_e`, the risk correction has leading term
`eta sum lambda_e K_e^2/2`; its per-time error is bounded by
`eta^2 sum lambda_e |K_e|^3 exp(eta |K_e|)/6` by Taylor's theorem. A covariance-only
approximation therefore loses higher jump cumulants. This is a concrete nonlinear
profile for hybrid generation under explicit representation/integrability
conditions, not a derivation or implementation of arbitrary learned NDU.

## 5. Exactly what transfers from Merton

For the financial model `dW=[rW+W pi^T m-c]dt+W pi^T sigma dWiener`, the unconstrained smooth HJB's allocation term is

\[
 W V_W\pi^Tm+\tfrac12W^2 V_{WW}\pi^T\Sigma\pi.
\]

With invertible covariance and `V_WW<0`, its first-order condition gives

\[
 \pi^*=-\frac{V_W}{WV_{WW}}\Sigma^{-1}m.
\]

CRRA and constant opportunities yield the familiar coefficient `1/gamma`; allocation constraints and stochastic opportunities require their own terms [R1]. A compute budget instead obeys depletion, `dB=-c dt`. It is not a self-financing wealth process; output quality is not a transferable positive asset price. Thus `inverse_covariance * predicted_quality` is not derived by this analogy.

**Proposition 4: time allocation and exposure mixtures have different covariance laws.** Suppose the controller allocates infinitesimal time fractions `w_j >= 0`, `sum w_j=1`, to Markov generators `L_j`. Then the relaxed generator is `L^w=sum_j w_j L_j`. For independent diffusion channels this corresponds to drift `sum w_j b_j` and noise blocks `sqrt(w_j) sigma_j`, hence covariance `sum w_j sigma_j sigma_j^T`. Its HJB is linear in `w` before effort regularization. In contrast, an explicitly modeled simultaneous exposure `sigma(w)=sum w_j sigma_j` produces covariance `sum_(j,l) w_j w_l sigma_j sigma_l^T` and a quadratic Hamiltonian.

**Proof.** A first-order transition during `dt` uses each generator for fraction `w_j dt`, so conditional expected increments of every test function add as `sum w_j L_j v dt`. Independent time-changed Brownian increments have variance proportional to elapsed time. Directly multiplying the exposure matrix by its transpose proves the second formula. QED. A scheduler must state which physical mechanism it implements before using a portfolio covariance penalty. Correlation of historical quality scores is neither matrix by definition.

Let `L_j^gen` denote the generation-only operator, excluding resource depletion. If `q_j = L_j^gen V - c_j dot grad_b V` and a fixed entropy term is chosen, the local optimization `max_w sum w_j q_j - beta KL(w||w0)` has `w_j proportional to w0_j exp(q_j/beta)` over feasible choices. Without such curvature or constraints, a linear Hamiltonian attains an extreme point. Diminishing returns, parallel capacity, switching costs, and nonlinear joint dynamics can all produce nontrivial allocations, but they must enter the model.

**Proposition 5: adaptive mixing need not preserve a generator's target distribution.** Two two-state CTMC generators have bidirectional rates 1 and 2, respectively. Each preserves the uniform distribution. Choosing the first generator at state 0 and the second at state 1 gives rates `0 -> 1 = 1`, `1 -> 0 = 2`. At the uniform initial distribution, the derivative of the probability of state 0 is `-1/2+1=1/2`; the new stationary law is `(2/3,1/3)`.

This proves that state-dependent NDU selection can change the generated law even when every component separately has the same target law. For fixed state-independent time weights, a common prescribed marginal path is preserved when every component generator advances that same path and the weights sum to one. General adaptive weights do not satisfy that argument. Utility alignment therefore needs an explicit distributional/trust-region objective and independent quality evaluation.

## 6. A solvable KL-control special case, with the attainable-control condition

Fix an input and an exact initial state. Let `P0` be a reference **joint generative path law**, `R(tau)` a bounded external return including declared costs, `F_B` the set of feasible paths, and `beta>0`. Assume `P0(F_B)>0`. If the controller may choose any path law `Q << P0` supported on `F_B`, then

\[
 \sup_Q \{E_Q[R]-\beta\operatorname{KL}(Q\Vert P_0)\}
 =\beta\log Z_B,\qquad
 Z_B=E_{P_0}[1_{F_B}e^{R/\beta}],\qquad
 \frac{dQ^*}{dP_0}=\frac{1_{F_B}e^{R/\beta}}{Z_B}.
\]

**Proof.** For feasible `Q`, substitute the density of `Q*` into the log density ratio to obtain
`E_Q R-beta KL(Q||P0)=beta log Z_B-beta KL(Q||Q*)`.
Nonnegativity of KL proves the bound and equality condition. QED. With a fixed random initial distribution, normalization must be conditional on each initial state; global tilting would otherwise alter that distribution. If the reference has no feasible support, this finite-KL construction is unavailable.

This gives a rigorous target for a controllable generation process and connects to linearly solvable control and generative stochastic control [R2, R3, R7]. It does **not** allow a policy to change uncontrollable external outcomes, hardware failures, or a fixed environment's transition law. Restricting `Q` to implementable neuron policies can make the bound unattainable. For a fully controlled generative Markov kernel, backward partition functions yield a Doob-type transition tilt; additional nonlinear NDU terms generally destroy this closed form.

For an action policy with fixed transition kernel, the applicable policy-KL recursion instead is

\[
 Q_k(s,a)=r(s,a)+E[V_{k+1}(S')\mid s,a],\qquad
 V_k(s)=\beta\log\sum_a\pi_0(a\mid s)e^{Q_k(s,a)/\beta},\qquad
 \pi_k^*(a\mid s)=\pi_0(a\mid s)e^{(Q_k(s,a)-V_k(s))/\beta}.
\]

Budgets are part of `s`; use a declared reference normalized on feasible actions. Derivation is the same finite-distribution KL identity applied to actions. `E[V_next]` inside the action exponential cannot be replaced by `log E[exp(V_next/beta)]` without changing which randomness is controlled. A numerical oracle should test this distinction.

The KL temperature is a deviation penalty, not automatically downside risk aversion. A risk-averse entropic continuation is `rho_eta(X)=-log E[exp(-eta X)]/eta` for `eta>0`. In a Brownian setting its recursive driver contains `-eta ||Z||^2/2`; the positive-sign Gibbs tilt above solves a different optimization. Tail constraints or a calibrated dynamic risk profile can be added explicitly.

## 7. Training the generator and training the allocation policy

There are two optimization clocks. Generation time changes `X`, discrete outputs, memory, and resources with the selected parameter snapshot fixed. Learning time changes candidate parameters, controller, and value approximator. Inference-time adaptation of resource allocation can improve a frozen generator; that evidence alone does not establish a new learning rule for its weights.

**Representation and generation fitting.** Train the input encoders, shared conditional representation, modality heads, and interaction layers on joint data. Text cross-entropy, continuous flow/diffusion regression, and discrete generator matching are usable components. Their conditioning and masking must represent the intended joint law, rather than unrelated marginal models. Transfusion is a published example combining discrete language and continuous image generation in one model [R6]; it establishes a relevant architecture, not four-modality Hepta readiness. Stochastic interpolants supply a broader flow/diffusion construction [R9].

**Control fitting.** For frozen generator parameters, obtain transition and terminal outcomes with a declared behavior policy. Fit `V/Q` against the registered recursion and train the controller on those values. Conditional features must be available at the decision boundary. A terminal evaluator may use later target observations as labels; the online controller cannot consume them. Source/episode splits, independent observers, and fixed reference critics prevent a controller from being evaluated on its own training targets.

**Generator fine-tuning.** For the expected-return case, a differentiable path density can be factorized as

\[
 p_{\theta,\phi}(\tau\mid C)=p_\theta(S_0\mid C)
 \prod_k\pi_\phi(a_k\mid S_k)K_\theta(S_{k+1}\mid S_k,a_k).
\]

With fixed external return `R(tau)` and reference law `p_ref`, the likelihood-ratio gradient of `E[R-beta log(p/p_ref)]` is

\[
 E_p\left[\left(R-\beta\log\frac p{p_{\rm ref}}-b(C)\right)
 \nabla_{\theta,\phi}\log p_{\theta,\phi}(\tau\mid C)\right].
\]

The extra constant `-beta` from differentiating the KL integrand cancels because `E_p grad log p=0`. The baseline is independent of the sampled trajectory conditional on `C`. This formula requires common support, differentiation under the integral, and frozen target/reference definitions. Uncontrollable kernels contribute no parameter score. Deterministic ODE transitions need a valid density/change-of-variables model or a pathwise derivative; assigning them an arbitrary transition log probability is invalid. Diffusion policy-gradient fine-tuning has established precedents [R10].

For differentiable continuous simulation, pathwise gradients or qualified adjoints can replace score estimators. They must include coupling and the finite solver actually used. Discrete routes use an appropriate score estimator, exact summation, or explicitly biased relaxation. For general recursive NDU, differentiate the registered recursion itself: if `u_k=F_k(theta,u_(k+1))`, then `D_k=partial_theta F_k+(partial_u F_k)D_(k+1)`, including dependence of conditional laws and any fitted `Z` solve. An ordinary sum of discounted rewards is not a general substitute. NDU's stochastic `Z` is not a Transformer weight gradient.

Candidate updates can combine supervised generation loss, external NDU improvement, and a fixed distributional regularizer. Selecting weights solely to maximize a jointly trainable critic is ill posed unless that critic remains constrained by independent outcome supervision. Published constrained policy optimization is relevant to expected behavioral constraints [R11]; its guarantee does not replace the pathwise reserve proof for physical budgets.

**Endpoint non-identification.** Knowing initial and terminal states does not identify a unique drift or neural parameter field. Even the scalar ODE `dx/dt=a(t)` with `x(0)=x0` and `x(T)=y` permits every `a(t)=(y-x0)/T+h(t)` with `integral h=0`. Additional action, path, distributional, and regularity conditions select among these dynamics; neural parameter symmetries can remain even after the input-output function is identified. Thus solving a boundary-value or utility problem still requires a fitted dynamics/representation model and cannot infer all large-model weights from endpoint pairs alone.

## 8. Integration into Hepta Neuron and the useful role of HIA

The natural implementation has the encoder and modality operators as admitted neuron/cell components; a shared joint-state representation carries conditioning and synchronization; NDU supplies continuation valuation; the controller chooses feasible activations; completed outputs are independently measured and passed through the existing rollout adapter. A fixed reference/oracle identifies the mathematical profile used by each continuation table. The runtime records actual resource use, state transitions, and the selected model revision.

Two interfaces deserve explicit versioned semantics: `(joint state, remaining budget, completion mask, duration, model/objective reference) -> feasible action values`, and `(selected action, predecessor state) -> measured joint successor and actual cost`. The offline completed-rollout adapter remains the endpoint evaluation boundary. An ex-post best observed candidate score is not a prediction that an online controller could have known before generation.

HIA can usefully implement the bounded value evaluator, feasibility/reserve arithmetic, common latent operators, and eventually fused tensor/backward kernels. The mathematical objective is independent of implementation language. A HIA port should first match the finite oracle and exact resource accounting, then be evaluated for end-to-end latency and numerical error under a fixed model. Training a large model additionally needs validated tensor kernels, gradient/optimizer support, device execution, batching, checkpointing, and distributed collectives; an efficient scalar controller does not supply those components.

The existing Q32 recursion also requires an explicit training convention. Exact rounding and projection are not the same differentiable map as a floating-point surrogate: rounding is piecewise constant, and clipping has nondifferentiable boundaries. A float training model, a declared biased straight-through estimate, or discrete parameter optimization can each be defined, but none is silently the exact derivative of the executed fixed-point program. Qualification must measure the resulting decision/value discrepancy at the chosen numeric precision.

The inference cost is
`encoder + controller/critic + selected neuron transitions + synchronization + decoder`.
Compare this total with equal-budget baselines. A sophisticated solver that improves its modeled objective but consumes the saved generation time is not a compute improvement. A cheap distilled policy can approximate a verified slower controller; Proposition 3 gives one conditional error accounting rule, not a measured guarantee.

## 9. Concrete experiments that can discriminate the proposal

| Stage | What to test | Required comparison/evidence |
| --- | --- | --- |
| Finite control | Complementarity, STOP normalization, stochastic transitions, nonlinear risk, mandatory modalities, and different remaining budgets | Independent exhaustive-policy enumeration against Bellman, plus pathwise accounting |
| Numerical control | HJB/BSDE or KL special case under stated dynamics | Analytic/tabular solution, covariance convention checks, control-support check, and measured residuals |
| Actual joint generation | Trained operators generating requested outputs from held-out input bundles | Fixed allocation, immediate greedy, joint controller, and a coupling ablation at equal total compute |
| Weight learning | Controller-only improvement versus actual generator/adaptor updates | Same initial checkpoint, training data, and full training/evaluation budget; independently measured future and retention outcomes |
| System integration | State/reference consistency and actual resource charging in the runtime | Original observations, exact model/source/objective identities, and replay of numerical decisions |

Keep failures and unfavorable outcomes. Report per-modality quality, joint coherence, required-output fulfillment, calibrated risk, latency distribution, peak memory, and total work separately. Confidence intervals must respect common source episodes and paired inputs; a mass of correlated frames is not a mass of independent evaluation cases. Measured controller costs, training, and evaluation effort should be available alongside modeled MACs. Test set reuse for repeated controller selection changes the inference problem and needs a declared sequential/multiplicity design.

A finite oracle can close an algebra/algorithm blocker. A measured improvement in actual generated outputs closes a narrower empirical hypothesis. A full-modality foundation model requires data coverage, stable weight learning, actual text/audio/image/video operators, interaction evaluation, scaling evidence, and runtime support. Those are distinct completion criteria.

## References

The external references below are published primary sources. Their results are used for the stated background connection; the numbered propositions above are derived in this document under their own explicit assumptions.

- **R1.** Robert C. Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3, 373–413. [DOI](https://doi.org/10.1016/0022-0531(71)90038-X); [journal-paper scan](https://www.sfu.ca/~kkasa/Merton_71.pdf). The budget equation and dynamic-programming formulation are the analogy, not an identification of modalities with assets.
- **R2.** Emanuel Todorov (2006), *Linearly-solvable Markov decision problems*, NIPS 19. [Proceedings](https://proceedings.neurips.cc/paper/2006/hash/d806ca13ca3449af72a1ea5aedbed26a-Abstract.html). KL control costs permit analytic transitions and a transformed linear recursion in the specified class.
- **R3.** Belinda Tzen and Maxim Raginsky (2019), *Theoretical guarantees for sampling and inference in generative models with latent diffusions*, COLT, PMLR 99, 3084–3114. [Proceedings](https://proceedings.mlr.press/v99/tzen19a.html). Provides a stochastic-control formulation for sampling/inference and guarantees under its model hypotheses.
- **R4.** Peter Holderrieth et al. (2025), *Generator Matching: Generative modeling with arbitrary Markov processes*, ICLR. [Proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/819aaee144cb40e887a4aa9e781b1547-Abstract-Conference.html). Studies arbitrary Markov generators, including jump and multimodal constructions.
- **R5.** Neta Shaul et al. (2025), *Flow Matching with General Discrete Paths: A Kinetic-Optimal Perspective*, ICLR. [Proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29cd7f8331d13ede6dc6d6ef3dfacb70-Abstract-Conference.html). Uses CTMC dynamics for discrete generation; it does not make arbitrary token embeddings continuous diffusions.
- **R6.** Chunting Zhou et al. (2025), *Transfusion: Predict the Next Token and Diffuse Images with One Multi-Modal Model*, ICLR. [Proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html). Demonstrates one mixed discrete/continuous model for text and images.
- **R7.** Valentin De Bortoli, James Thornton, Jeremy Heng, and Arnaud Doucet (2021), *Diffusion Schrödinger Bridge with Applications to Score-Based Generative Modeling*, NeurIPS 34. [Proceedings](https://proceedings.neurips.cc/paper_files/paper/2021/hash/940392f5f32a7ade1cc201767cf83e31-Abstract.html). Supplies a generative bridge construction between distributions.
- **R8.** Aviv Tamar, Yinlam Chow, Mohammad Ghavamzadeh, and Shie Mannor (2015), *Policy Gradient for Coherent Risk Measures*, NIPS 28. [Proceedings](https://proceedings.neurips.cc/paper/2015/hash/024d7f84fff11dd7e8d9c510137a2381-Abstract.html). Separates static and time-consistent dynamic risk objectives and their estimators.
- **R9.** Michael Albergo, Nicholas M. Boffi, and Eric Vanden-Eijnden (2025), *Stochastic Interpolants: A Unifying Framework for Flows and Diffusions*, JMLR 26(209), 1–80. [Journal](https://jmlr.org/papers/v26/23-1605.html). Unifies continuous flow/diffusion constructions and explains their distinct likelihood-control conditions.
- **R10.** Ying Fan et al. (2023), *DPOK: Reinforcement Learning for Fine-tuning Text-to-Image Diffusion Models*, NeurIPS 36. [Proceedings](https://proceedings.neurips.cc/paper_files/paper/2023/hash/fc65fab891d83433bd3c8d966edde311-Abstract.html). Formulates diffusion fine-tuning as an RL problem with policy-gradient updates.
- **R11.** Joshua Achiam, David Held, Aviv Tamar, and Pieter Abbeel (2017), *Constrained Policy Optimization*, ICML, PMLR 70, 22–31. [Proceedings](https://proceedings.mlr.press/v70/achiam17a.html). Relevant to learned policies under expected behavioral constraints.
- **R12.** Peter Holderrieth et al. (2026), *GLASS Flows: Efficient Inference for Reward Alignment of Flow and Diffusion Models*, ICLR. [Proceedings](https://proceedings.iclr.cc/paper_files/paper/2026/hash/ad6ac52e02e14e0f2ddc0d4587ab47f1-Abstract-Conference.html). A current comparator for efficiently sampling stochastic transitions with pretrained flow models; its text-to-image evidence does not settle joint four-modality NDU control.

Repository NDU source traceability is separately recorded in `docs/learning/PAPER_TRACEABILITY.json`; at the inspected baseline, the three named NDU source locks are abstract-level SSRN records. This document uses the actual repository specification and the derivations above, and does not promote those locks to full-paper theorem verification.
