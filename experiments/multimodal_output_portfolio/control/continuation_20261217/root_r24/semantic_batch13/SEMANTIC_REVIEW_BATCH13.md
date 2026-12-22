# Fixed22e9 semantic audit batch13: reflected control, exact training derivatives and the remaining NDU bridge

## Result and evidence boundary

The six previously unreviewed mathematical/scope documents are substantively reviewed against the actual reflected fields, network, retained reverse pass, fixed pilot and saved summaries. The exact analytic finite-grid claims reviewed here are consistent with their stated hypotheses. The actual source implements a coupled all166-parameter finite-horizon reverse pass, not just a stationary scalar sensitivity or a linear-head-only experiment. It does not implement the user's end-to-end multimodal encoder → action-dependent output process → shared-parameter global-NDU training chain.

The new checker 2517e35664ec5afa437501748f5e007a28f708a7 independently passes202 checks:43 input/source/saved-summary bindings,68 outward rational field checks and91 exact polynomial/stencil identities. Result7aa9fa6cab69ef6cc80e46718213af5bcae63621 contains all rational endpoints and check names. Input map0f214d6b99110e0815bf2cb04774d4d2d5cf5e19 binds16 actual original paths. Ten complete shallow Git trees, not capped compare output, bind those paths to commit22e9f7df460818ba9aaeadd0e08961ca1e81abda/tree092e11e2f82905aa9703c3b098e97b69be7d5b0f; the tree checker performs713 checks.

No native process, Rust/Python compiler, model forward, training, numerical optimizer or H call was executed by this batch. No source, protocol, historical result or Git ref was changed. The original CSV/gradient/checkpoint archive underlying COMPARISON_SCOPE was not newly fetched or replayed here. Source and aggregate-summary facts below are explicitly separate from that deeper artifact-validation task.

Coverage increases3712→3718, adding only six documents, not all16 supporting inputs. The fixed chain-derived denominator remains15206, with11488 paths not established as semantically reviewed. Complete changed inventory remains782:354 reviewed,428 pending. Recognized changed executable sources remain156/156; that subdenominator excludes unchanged, unreviewed source. No full-repository closure is asserted.

## 1. The reflected continuous model and the two local channels

REFLECTING_UPPER_PROFILE uses backward Neumann f'(L)=0 at the upper reflecting wall. The corresponding forward condition is zero relative probability flux, not p_y(L)=0 when drift is nonzero. The moving-frame drift is mu-v. The finite-volume wrapper really returns the old top-loss mass to the top active bin and fixes the escape state to zero; merely renaming the old escape ledger would not have been equivalent.

The Call exponential coefficients and discounted-hit coefficients are different. For Call,
A=(1-exp(k_minus L))/(exp(k_plus L)-exp(k_minus L)), B=1-A.
Then C'=Q/r[1-A exp(k_plus y)-B exp(k_minus y)] vanishes at both endpoints. Its integrated ODE has the constant term -D C''(0), so I=(Qb+D C''(0))/r has the documented sign and scale. C increases strictly on the interior but is concave near the upper wall; a global convexity assumption would be false.

For the discounted first-hit transform,
h(y)=[k_plus exp(k_minus y)-k_minus exp((k_minus-k_plus)L+k_plus y)]/[k_plus-k_minus exp((k_minus-k_plus)L)].
Its positive exponential coefficient differs from A; the new exact checker verifies disjoint coefficient enclosures and both relevant endpoint identities. No Call bound below substitutes the wrong hit coefficient.

Risk is the specific constructed channel psi=2h-h² with (r-L_operator)psi=r h²+2D(h')², amplitude(1-delta)/(1-delta psi(g)), and the declared running source/hit cost. It is not itself a vanilla put, global portfolio variance, CVaR, or an independently verified optimal stopping objective. Its zero endpoint slopes do not identify it with the NDU risk term.

The displayed mean hitting time, stationary density, flux jump and renewal rate are consistent: m solves the reflected Poisson problem; optional stopping first proves finite mean before identifying it with E[T]; the constant-boundary cycle has mean tau+m(g) and rate1/(tau+m(g)). The density has flux -j below reset and0 above, derivative jump-j/D, active mass j*m(g), age mass j*tau. The three reported scalar table rows are independently enclosed to within5e-15 by rational arithmetic. These are closed-form scalar evaluations, not new trajectories.

For deterministic population-law feedback, the stated moving-boundary marginal PDE closes with a deterministic release point. For a boundary adapted to the same particle noise, the document correctly requires conditional drift and a joint release measure instead; its mass-conservation and uniform conditional hitting-tail argument do not produce iid cycles or a stationary coupled-network law. The bounded-drift Gaussian-tail comparison remains valid at successive stopping times. This distinction matters if future outputs and latent states share stochastic noise.

## 2. What the stationary optimality and inverse-cost proofs actually establish

STATIONARY_VERIFICATION fixes the physical upper wall, reset point, drift, diffusion, discount, delay and compatible positive per-intervention cost. The candidate is constant below b, smooth-pasted at b, and reflected at H. In the continuation region it solves the payoff equation; below b its generator residual has the correct nonpositive sign. The lower spatial derivative matches, and the upper local-time term vanishes. The mandatory positive delay excludes finite-time intervention accumulation and bounds the discounted intervention count. The document's reflected-path growth estimate gives integrable discounted running payoff; bounded value/gradient give the required martingale and terminal limits. Hence optional sampling supplies the upper bound for the specified full admissible policy class and the barrier policy attains it.

This is a genuine verification result for that stationary single-cell Call control problem. It is not a proof that the learned moving boundary, the Risk channel, classification logits or a global NDU portfolio are optimal.

BOUNDARY_COST_SENSITIVITY keeps x,H fixed while differentiating b. The continuation derivative W solves the homogeneous equation with upper Neumann condition, so W=a_H h_b. Differentiated smooth pasting gives
a_H=-V_b''(b+)/h_b'(b)>0.
Consequently I_H'=a_H, K_H'=-a_H(1-delta h_b(R))<0,
db/dK=-1/[a_H(1-delta h_b(R))],
and dV/dK=-h_b(x)/(1-delta h_b(R)) in continuation. The last formula agrees with minus the discounted geometric sum of future intervention counts. The compact-interval conditioning statement is properly local and depends on its physical constants and interval.

GLOBAL_COST_RANGE then gives the decreasing bijection b<R onto(K_min,infinity), with K_min=(delta-1)I_H(R), and the fixed-H asymptote as b→minus infinity. If R>=0, I_H(R)>0, so all positive costs are included. The sign and asymptotic coefficient are consistent with the unrestricted reflected diffusion value.

The native network instead keeps L fixed, moving the physical upper wall with b. Its I_b=Q/r and K_b=-(1-delta)Q/r-delta C'(R-b) are different derivatives. Replacing the native derivative with db/dK from the fixed-H family without differentiating L, grid geometry and C(L) would change the model and omit terms. The reviewed documents explicitly avoid this error; no corrective source patch is warranted.

## 3. Exact finite-horizon differentiability and the real source transpose

The nominal exact model has40 active bins,8 age bins,8 cells,166 trainable parameters and5N input scalars. Boundary update is a convex combination because rho*dt=3/160. Its speed is bounded by3/5, yielding nonnegative drift-diffusion rates. The reflected outgoing maxima are77/2,25,47/2 at bottom/interior/top, with minimum stay83/160. The called absorbing primitive still checks its stricter97/2 maximum and63/160 minimum; both hold for the declared nominal range.

The cubic B3 weights form a partition, match through order2 at support changes and have a sharp derivative l1 norm3/2 with respect to the local coordinate. The checker proves the polynomial identities and knot traces exactly. Dividing by dx gives30. This supports the exact real model's C2 composition for each fixed finite horizon; classification argmax is excluded.

The reverse code binds its retained primal to the same immutable Network and input slice. Each controller reads the same old boundary/state, including lower-to-upper coupling. The reverse routes credit to that old frame, adds mean and final readout cotangents, accounts for both softplus gain derivatives, and pulls back the initial B3 distribution as well as its initial boundary. It does not substitute only stationary K'(b) or j'(b).

The new formal checker differentiates a sparse-polynomial reflected one-cell primal and independently writes the source-shaped absorbing-plus-return transpose. All50 input components (old boundary,40 active masses,8 age masses,independent velocity) agree identically for arbitrary symbolic states and output cotangents. The primal scalar has248 monomials; the50 adjoint components total408. This is stronger than a sampled finite-difference agreement for that algebra, while remaining a source-level exact-real check rather than Rust execution. Deliberately omitting the returned top cotangent or reset-to-velocity derivative fails the corresponding identity. Total mass has exactly the residual a0*(sum(reset_weights)-1), which vanishes under the verified partition identity.

The low-level law_pullback contract is a valid recorded transition, not arbitrary unrelated next/state arguments. Linearization enforces that contract by construction. Its validation of next is not claimed to recompute the transition, and no invented bug is filed from ignoring this precondition.

## 4. Rigorous field constants and limits of the gradient bound

All acceptance arithmetic uses BigInt intervals on denominator10^80. Every multiply/divide rounds outward. sqrt(5) is bounded by exact integer-square comparisons. exp for the bounded positive arguments uses256 Taylor terms plus a positive geometric bound on the omitted tail; negative arguments use interval reciprocals. No floating exp/sqrt participates in acceptance.

The resulting enclosures establish D_min in(.09082893660339,.09082893660341), A_max in(.53694975767733,.53694975767736), P_psi in(.46891427230204,.46891427230207), and:
B_Call<.461507, B_Risk<2.772062.
The lower h bound and -h'<=kappa*h give the Risk estimate using z=exp(-kappa*gmax)>1/2. For Call, the different positive mixture A exp(k_plus g)+B exp(k_minus g) is at least exp(-kappa g) and at most1; this gives the age-boundary derivative estimate without conflating channels. Endpoint monotonicity bounds |Vreset|<.454, |I|<.782 and C(L)>2.102, hence every age Call coefficient has magnitude<.589.

The document's explicit comparison matrix propagates boundary and law-tangent norms over finitely many steps. Its entries depend on actual gains, self/cross weights, inputs and release mass. It is not generally contractive; using a worst-case reset constant30 can substantially overestimate growth. That constant also diverges under spatial refinement. No uniform-in-horizon gradient stability, continuum gradient convergence or training-speed result follows from finite-horizon C2.

The actual validator tolerates tiny negative masses and endpoint/total-mass numerical error. These nominal invariant-domain proofs are not silently extended to arbitrary tolerance-admitted F64 states.

## 5. Analytic fields are distinct from the sealed branch program

The actual helper uses P24(z)=sum(n=2..24)z^n/n! for |z|<=1/2 and exp(z)-1-z outside. At the allowed reset b*=-1/20-sqrt(5)/8, approximately-.3295084971874737, the negative-root argument crosses-1/2. The exact real expressions do not join continuously there. Pairing the negative alternating tail gives a strictly positive rational lower bound on the mismatch; the checker records it. This does not assert that an actual libm/F64 evaluation exposes a jump of that tiny magnitude.

The reviewed TRAINABILITY document already states that the literal branch program is not globally C2. The reverse intentionally uses analytic field derivatives evaluated numerically along its retained approximate primal. It does not differentiate floating rounding. The independently enclosed Taylor-only bounds are below3.88e-33 for a Call observation,1.83e-31 for its boundary partial and8.30e-30 for its second boundary partial. They exclude rounded constants, IEEE/libm effects and full-network feedback amplification. At the switch, one-sided error bounds do not create a derivative.

Accordingly, no gratuitous smoothing patch or new qualification run is proposed. A future smooth blend would be a new version with blend-derivative terms and its own qualification. The current doc/source scope is internally honest.

## 6. Saved pilot scope and consequences for the original research goal

The actual pilot source performs24 updates of32 examples with SGD0.01 on all166 coordinates. Its affine modular index schedule has768 distinct fit examples; the256-row fit evaluation panel is the first256 training examples. Each eight-step external feature sequence is repeated tenfold into80 time steps. The saved summary agrees with768 retained forwards/VJPs,61440 reverse steps and3502 evaluation forwards. It reports all76 body and90 head coordinates changed, fixed terminal selection, fit CE .8309671709835369→.8280917655270145 with195→194 correct, and development CE .8831609065662771→.8798503950820749 with1135→1138 correct. This batch verifies source, schedule, aggregate identities and arithmetic, not the original gradient files or four prediction CSVs.

The old fixed-snapshot CE expression has the already identified common-offset cancellation issue. CE01 was qualified and published later on main; this audit does not rewrite historical results, double-count that fix or claim large offsets occurred in this pilot.

COMPARISON_SCOPE correctly calls this a warm-start single-profile pilot on exposed development data. It does not turn all166 updates into a fair comparison against an older upper32-only editing arm with different profile/sample reuse. Its proposed shared32-coordinate search protocol is prospective, not an additional executed experiment. The current-anchor ridge argument is a valid conditional zero-edit consistency result when the ideal forced trajectory and inverse drive reproduce the current trajectory; it does not guarantee a nonzero edit decreases free-rollout CE.

For the user’s architecture question, the reviewed implementation supplies useful differentiable law/controller machinery and a real all166 training path. What remains is the separate integration contract: raw multimodal codecs and shared latent state, actions that actually alter output-generation transitions, a frozen global NDU definition and risk/units over the complete root mixture, an owner-derived objective/feedback producer, and parameter updates plus candidate admission evaluated on that same process. These open items were documented in prior core and pooled-root audits. The local stationary Call theorem and constructed Risk feature do not close them. No new model capability or impossibility conclusion is inferred from this record audit.
