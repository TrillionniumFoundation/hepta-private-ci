# Composing a parameter edit with finite-policy value and typed NDU evidence

This is a source-bound research derivation. It proposes no change to an existing
admission rule, no new model, and no production activation. The linear
performance-difference identity is established prior work, not a new discovery.
The contribution here is to state exactly how it can and cannot be composed
with the retained Hepta parameter, policy-law, and Q32 recursive-utility paths.
The accompanying small exact examples qualify mathematical distinctions; they
do not constitute another real-model or market experiment.

## 1. A finite graph and a declared value law

Let S contain every decision state in a finite directed acyclic graph. Include
history, time, charges, legal-action mask, and every variable needed by the
policy and transition law in the state identity. A topological order must put
every successor after its parent. Let H be a bound on the number of visited
decision states, so every policy transition matrix satisfies P^H = 0.

For a deterministic policy pi, write

    V_pi = r_pi + P_pi V_pi,
    G_pi = (I - P_pi)^-1 = I + P_pi + ... + P_pi^(H-1).

Terminal-action rewards and any terminal-successor contributions belong in
r_pi. For a continuation with branch e, probability p_e, immediate fee f_e
and child t(e), the retained native policy law evaluates

    Q(s,a) = sum_e p_e [V(t(e)) - f_e].

Thus r(s,a) includes -sum_e p_e f_e. A fee may be moved outside the sum only
when its equality across branches and the relevant row normalization have
been proved. In the current source, f_e is the represented F64 subtraction
`successor.charges - state.charges`, interpreted as that exact word.

Under a normalized stochastic law, P is substochastic after terminal outcomes
are folded into r, and G has an expected-visit interpretation. Under the old
raw-word law, a row may not sum to one. The same finite positive-matrix algebra
can still hold, but G is then a weighted-path sum, not automatically a Markov
occupancy. Renormalizing an old raw-law artifact changes the experiment.

When the declared linear objective has edge discounts d_e, use the effective
continuation matrix P(s,t) = sum_{e:s->t} p_e d_e and the correspondingly
discounted terminal contributions. Then G describes discounted visits. The
unweighted transition matrix must not be substituted merely because both have
the same graph support.

The currently pinned native owner closes the legal graph with strictly
increasing tick at most six, evaluates all legal continuation branches, and
separates raw from normalized branch and terminal laws. Its normalized law
also differs from the unchanged raw-table policy feature encoder. A certificate
must bind both laws, rather than assuming they are the same object.

## 2. Exact improvement uses the new policy's occupancy

For old policy 0 and proposed policy 1, define

    a = r_1 + P_1 V_0 - V_0,       Delta = V_1 - V_0.

Subtracting the two value equations gives

    Delta = a + P_1 Delta = G_1 a.                         (1)

For a declared initial distribution mu, set d_i^T = mu^T G_i. Then

    mu^T Delta = d_1^T a.                                 (2)

In general d_0^T a is a surrogate, not the actual gain. Both occupancies must
be retained if a root/cohort objective is analyzed. A state unreachable from
the selected root under policy 1 may still be an expressly protected
counterfactual state. It cannot be silently removed from retention checks.

The following implications are different:

- a(s) >= 0 at every state is sufficient for Delta(s) >= 0, since G_1 >= 0.
- It is not necessary: a negative local advantage can be compensated by
  improved continuation values.
- Delta(s) >= 0 everywhere is sufficient for nonnegative gain under every
  nonnegative mu. It does not imply a *strict* gain at every root.
- A positive mu^T Delta does not imply that every Delta(s) is nonnegative.
- Requiring all-state noninferiority is a stronger contract than improving a
  single fixed root, not a mathematical prerequisite for that root's gain.

The pinned owner already implements the less restrictive direct-Delta
condition, not an erroneous a >= 0 rule. It intersects a coupled Delta
recursion with independently evaluated V_1 - V_0 bands, permits compensated
negative one-step advantages, and refuses negative or unresolved statewise
lower bounds. All requested worlds must pass before its uniform mean-root
gain is tested. This work does not weaken that rule.

For the old Q147 record, the two root improvements and the reported 3+8 inner
or 9+9 outer regressing states therefore describe compatible facts. The
retained native rejection is consistent with its all-state contract. Those
are previously reported raw-law results; they are not recomputed or converted
to the new normalized law here.

## 3. Outward witnesses and incomplete information

Suppose candidate and baseline quantities are enclosed by intervals. A lower
witness l can be checked backward by

    l(s) <= lower[a(s) + sum_t P_1(s,t) l(t)].              (3)

Terminal rows have no successor term. Since coefficients are nonnegative and
the graph is acyclic, induction proves l(s) <= Delta(s). A corresponding
upper witness follows with the opposite directed inequality. Multiplication
must account for signs: when l(t) is negative, the lower product uses the
upper probability endpoint. Merely multiplying all lower endpoints is wrong.
Intervals over dependent quantities remain conservative enclosures; their
width must not be described as a statistical confidence interval.

One can alternatively certify a residual e = Delta_hat - a - P_1 Delta_hat
and use Delta = Delta_hat - G_1 e. A bound on G_1 must be justified by a
normalized horizon/occupancy argument or a positive raw-law path bound.
There is no license to substitute a discount contraction into an undiscounted
finite model. Empty intersections or unproved signs remain inconclusive.

For uncertain initial weights mu in a declared set M, a safe cohort lower
bound is min_{mu in M} mu^T l. Weights chosen after observing gains invalidate
the claim that this is the original objective. If only some states are
explicitly protected, that must be a separately named contract; all other
statewise changes and both occupancies still need disclosure. No such new
contract is enabled in this work.

## 4. Linking the action program to actual parameter words

For fixed features and an affine score head, an action assignment defines
linear score inequalities in the head coefficients. Native tie ordering is
part of the constraints: winning against an earlier index requires strict
separation, whereas equality with a later index can be legal. A robust declared
margin is sufficient, but need not characterize every legal machine action.

For the current B49 sigmoid head, the retained compiler uses measured adjacent
native sigmoid boundary words. It is not enough to replace those boundaries
with an ideal real-valued logit formula. The selected 49-word edit is required
to preserve 4,275 other network words; its full serialized forward path and
all 792 native actions are independently qualified.

For a chosen action program alpha, a useful inner problem is

    e*(alpha) = min ||d||_1
        subject to A_alpha d <= b_alpha,
                   ||d||_infinity <= M,
                   all protected parameter equalities.

Every y >= 0 gives the certified lower bound

    e*(alpha) >= -b_alpha^T y
                 - M sum_j max(0, |(A_alpha^T y)_j| - 1).  (4)

This is an exact weak-duality bound with a necessary box residual penalty,
not a floating solver status. The fixed B49 safety candidate has a separate
actual independent audit of this bound. Its near-minimal L1 norm establishes
neither minimum number of changed words nor the best policy value.

An Agent can combine action search with these certificates: a relaxed finite
linear-MDP oracle gives an upper value for a partially assigned action program;
parameter feasibility or norm lower witnesses can reject incompatible action
branches. A valid upper bound on net value, below the best admitted candidate's
lower bound, permits branch pruning. But an optimal unconstrained action at
every state need not be realizable by one shared head. Enumerating parameter
cells can be exponential. This derivation does not claim that a global neural
optimum has been found or that a nonlinear encoder is an affine head.

L1 units are parameter units. They cannot be subtracted from reward as compute
cost without an explicit, calibrated objective defining that conversion.
The actual final machine trace, legal-action masks, objective identity,
checkpoint identity, and source identity remain mandatory even for a perfect
real-arithmetic solution.

## 5. Costs are part of a typed objective

For an authenticated one-time edit cost c in the same units as gain, the net
cohort gain is mu^T Delta - c. If c <= c_upper and l is a gain lower bound,
acceptance can use mu^T l - c_upper > tau for the declared threshold tau.
Missing cost evidence is not a zero cost measurement.

All-root net retention would require Delta(s) - c >= 0 at every declared root.
The actual B49 candidate has exactly zero IID-root gross improvement. Thus
any positive one-time charge defeats an *all-root net noninferiority* claim
for that root, even though its uniform two-root mean gross gain is positive.
The observed native run used declared cost zero. It does not independently
calibrate a physical compute charge.

Per-step inference/observation costs belong in r and accumulate under the
corresponding policy's occupancy. The difference is d_1^T k_1 - d_0^T k_0,
not a single arbitrary constant. A one-time charge amortized over M episodes
is c/M for a mean objective only when M and the deployment horizon were
declared independently of the observed improvement. If the intended research
objective includes failed searches, validation, or Agent calls, those costs
also belong in its accounting. No current cloud price or fabricated USD
calibration is inserted into this proof.

The typed Laya bridge distinguishes negative mean multiclass Brier from mean
realized net USD divided by 100, and binds their measurement and coefficient
identities. The ordinary training Huber loss is not the realized USD reward.
The former is a diagnostic objective; neither its improvement nor a fixed
synthetic policy-law gain is evidence of future market returns.

## 6. The actual recursive NDU is not generally a linear MDP value

The pinned native routine evaluates one authenticated immutable path, with
1..512 events, by

    q_k = clip(r_k + RN_Q32(d_k q_(k+1)), L, U),
    0 <= d_k <= 1.                                         (5)

The terminal and each instant must be in [L,U]. Multiplication uses signed
nearest/ties-to-even Q32; addition/projection use i128. Its receipt binds
objective, units, coefficients, episode, preference/event identities and
terminal-outcome reference. The host still has to authenticate those inputs.
The pure routine returns DENY_ALL and does not activate an artifact.

Projection is nonlinear. In general

    E[clip(r + d X)] != clip(r + d E[X]).                   (6)

Consequently evaluating a scalar expectation at each MDP node and clipping
that expectation is not equivalent to averaging native path receipts. Neither
(1) nor a standard optimal-policy Bellman proof automatically covers (5).
One successful realized-path receipt is also not a theorem about all paths.

There are three legitimate bridges, with distinct costs and scopes:

1. **Prove inactive projection on every relevant path.** The real recursion is
   then linear. Typed discounts and edge rewards must match the policy law,
   and machine/input error still requires a bound. Inactive projection only
   on observed sample paths does not establish this condition.
2. **Propagate the complete future utility distribution for a fixed policy.**
   On a finite event DAG, let D_s be the conditional distribution of future
   Q32 utility and T_e(u) the exact event map in (5). Then

       D_s = sum_e p_e (T_e # D_child(e)).                 (7)

   The symbol # denotes push-forward of a distribution by T_e. Fold terminal
   distributions and failures into the graph explicitly. Equal raw utility
   words may be merged. For exact rational probabilities and finite support,
   this is an exact finite calculation; state count can grow exponentially.
   If probabilities are intervals, normalized-law and outward mass accounting
   are additional work. A fixed-policy distribution recursion does not prove
   that maximizing its local mean yields the globally best policy after
   earlier nonlinear projections. Appropriate history/functional state or
   explicit global enumeration is then needed.
3. **Use a justified path coupling and monotonicity.** Q32 ties-to-even,
   multiplication by nonnegative discounts, addition and clipping are
   monotone. With aligned identical discounts/bounds, pathwise larger instant
   and terminal utilities give a nondecreasing receipt. Editing policy actions
   generally changes path laws; a valid coupling with correct marginals must
   be demonstrated, not assumed from matching random seeds.

These bridges concern finite, source-bound objectives. They do not implement
a stochastic FBSDE, establish preference identifiability, authenticate a
market law, or solve general nonlinear NDU control.

## 7. A machine-error bound that survives clipping

Compare (5) to the real-valued *clipped* recurrence on the exact same represented
r_k, d_k, L, U and terminal. Let h = 2^-32 be one Q32 unit, and let epsilon_k
bound the absolute difference. Because projection is 1-Lipschitz and the
rounding error of one valid Q32 product is at most h/2,

    epsilon_n = 0,
    epsilon_k <= d_k epsilon_(k+1) + h/2.                  (8)

Thus epsilon_0 <= n h/2 for n <= 512. The refined product-of-discounts sum
is tighter. For two policies, subtract their separate error bounds from a
real-valued gain lower bound. Input conversion from external reals into Q32
requires an additional error term; it is not covered by holding represented
inputs fixed. This bound is deterministic arithmetic error, not model error.

Equation (8) does **not** justify replacing the clipped recurrence by an
unclipped linear one. It only connects actual rounded and ideal clipped
recursions. A simple half-ulp example makes this limit explicit in the
synthetic qualification.

## 8. Required evidence for a composed admission claim

A reviewable result needs distinct linked evidence for:

- immutable original/candidate parameter bytes and the authorized editable
  domain, including exact serialization and protected words;
- the complete declared state graph, kernel/reward/fee law, feature law,
  legal-action/tie semantics, and actual old/new actions;
- statewise Delta bands, both policy occupancies where applicable, and the
  fixed root/cohort weights with all requested states accounted for;
- typed utility semantics and either a valid linear bridge or the actual
  finite path/distribution computation;
- authenticated cost bounds in matching units, including their placement;
- the existing native quality gate, immutable candidate publication, inverse
  artifact and any separately qualified live-pointer protocol.

The B49 evidence currently covers a real isolated parameter/artifact change
and its restoration, plus fixed-law statewise gross value and declared-cost
cohort value. It does not demonstrate a live production pointer switch or an
independently priced NDU/market improvement. These boundaries remain visible
instead of being collapsed into one "accepted" boolean.

## Sources and novelty boundary

- Pinned native `policy.rs`, `policy_normalized.rs`, `policy_interval.rs`, B49
  plan/qualification: full local source identities in B49_SOURCE_PINS.json.
- Pinned `hepta-ndu` recursive.rs/fixed.rs and Laya TYPED_UTILITY.md: full
  identities in NDU_SOURCE_PINS.json.
- Schulman et al., *Trust Region Policy Optimization* (2015), performance
  difference and distinction between new-policy occupancy and a local
  old-policy surrogate: https://proceedings.mlr.press/v37/schulman15.pdf .
- Hansson and Wahlberg, *Occupation-Weighted Performance Bounds for Rollout
  Policies in Stochastic Shortest Path Problems*, arXiv:2605.22965v2,
  revised 2026-09-30: https://arxiv.org/abs/2605.22965 . Its proper-policy,
  nonnegative-cost SSP conditions must not be silently transferred to Hepta's
  signed rewards; the finite DAG above supplies its own termination argument.
- The B49 L1 follow-up and independent arithmetic audit are retained at
  `wsp_belief_l1_bound_20261204/` and `wsp_research/b49_l1_independent_v1/`.

Equations (1), (2), finite fundamental matrices, Lagrangian lower bounds and
push-forward distribution arithmetic are established mathematical tools. This
note's task-specific work is their exact scope/identity composition and the
identification of missing bridges, not a claim to invent those tools.

## Six-module application boundary

| Hepta mechanism | Evidence required before a local edit implies policy value |
|---|---|
| State representation | Complete history/feature/state identity and no conflicting desired actions on indistinguishable features; a lossless action-cell constraint is not evidence of a lossless encoder. |
| First-Passage / Reset | Correct event probabilities, durations and charges under the intended boundary/reset law; a coefficient edit changes the kernel and requires reevaluation of P/r, not only the policy. Finite tick termination does not prove an infinite renewal process proper. |
| Call / Put channels | Exact channel signs, native tie semantics and terminal payoff law; a score swap requires complete actions/value verification. |
| Belief | The fixed hidden representation, posterior/score semantics and native sigmoid boundary words; B49 certifies one fixed 792-state action envelope. |
| Continuation Q | All branch fees inside the declared weighting and complete future Delta; local Q fit or root superiority alone does not establish statewise retention. |
| NDU control | Units, cost placement, discount and preference trajectory, plus an explicit bridge to clipped Q32 path utility or its distribution. |
