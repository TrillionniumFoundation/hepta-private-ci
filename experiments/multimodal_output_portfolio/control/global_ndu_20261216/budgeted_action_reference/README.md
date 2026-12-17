# Budgeted four-neuron action policy: candidate engineering protocol

## Frozen candidate and status

The reference source is budgeted_four_neuron.py, Git blob
39a098712a83959c9484a92588299a60b7d1aa37 (391 lines, 19,931 bytes),
SHA-256 40afaba6fc920efe85ea7682b0252a7c4f8d949425994f7f11cd4cc0c9ee2fcb.
The predeclared inputs are fixtures.json, blob
52fbc425165c81c91a213c2ae9b6fb0bf3778cad.

The source has passed an actual AST parse. No Torch import, rollout, replay,
backward, optimization, RNG, or scientific trial has executed for this candidate.
The earlier fixed three-step graph is a different frozen source and cannot
supply a passing receipt for this candidate. A new gate requires separate review.

The implementation imports the initial-gap bridge 9934243e291e1d5f78091b75c786f09694052bb7,
which pins the NumPy kernel 607ec103d97a4abb6fa4805a658b5abbfb5fc996.
It supplies CPU/F64 first-order score paths; it is not native HIA or GPU code.
The [mathematical protocol](LEARNED_ACTION_STOP_ZH.md) states the common-history,
finite-horizon, stochastic-policy-class, and differentiation conditions.

## Observed-state features and parameters

The canonical channel order is TEXT, AUDIO, IMAGE, VIDEO; STOP is the fifth
categorical action. These names route four scalar-neuron fixtures. The four
terminal heads are a joint-quality surrogate, not natural media decoders.

There is one fixed two-coordinate prompt and an explicit 147-element parameter
tensor. The deterministic fixture initializer uses
(((17*i+11)%53)-26)/1000, i=0,...,146, and calls no RNG.

| Half-open parameter slice | Role |
| --- | --- |
| 0:4, 4:6 | Two-coordinate encoder matrix and bias |
| 6:14, 14:18 | Four barrier projections and biases |
| 18:26, 26:30 | Four initial-gap projections and biases |
| 30:34 | Per-channel drift inputs |
| 34:38 | Per-channel volatility inputs |
| 38:42 | Per-channel interval-duration inputs |
| 42:122, 122:127 | 16-by-5 categorical policy matrix and biases |
| 127:143, 143:147 | Four terminal-head matrices and biases |

The encoder computes each b_j once. It remains the same parameterized tensor
across all visits to channel j. Initial g_j retains its encoder graph. After
a visit, only that channel's g_j becomes the detached observed U; other gaps
are unchanged. last_count stores the most recently observed N, not a cumulative
sum. Only the selected channel evolves; there is no passive evolution of the
others during its interval.

The sixteen policy features are encoded coordinates, tanh of four gaps,
tanh of four physical voltages b_j-g_j, tanh of four last counts, the remaining
work fraction after the policy charge, and the step fraction. These are
declared observed-state features. Their sufficiency for a general control
problem, external task, or full model is not established.

## Work budget, prices, fees, and actual calls

Default logical costs are c_init=2, c_policy=1, c_decoder=2, and channel
refinement costs (2,3,3,4). B0=14 and H=4. Fixed prices are separately stored
and default to 0.01 per declared work unit for every component; fees are their
cost-price products. The default gamma=0.9 belongs only to this declared profile.

The budget is a deployment-work model for each complete trajectory. It is not
measured FLOPs, wall time, energy, or a demonstrated backend cost bound.
The actual reference caches the deterministic encoder once across M replicas;
each replica's deployment budget still charges its own c_init. Modeled
deployment calls and actual Python reference calls are reported separately.
Actual encoder, policy, physical-parameter, reset-sampling, reset-density,
state-update, decoder, and scalar-head-output calls have separate counters.

B0<c_init+c_decoder is rejected before encoder evaluation. Otherwise initialize

    spent=c_init; reserved=c_decoder; remaining=B0-c_init-c_decoder.

At every evaluated boundary, spent+reserved+remaining=B0. Before a policy call,
stop forcibly if H has been reached or if no c_policy+c_j fits in remaining.
A forced terminal evaluates no policy and contributes no invented STOP score.
Otherwise debit c_policy first, then allow only channel costs fitting the new
remaining balance; STOP remains legal. Refinement debits c_j separately.
The decoder reserve transfers into spent exactly once at termination, without
another debit from remaining.

Thus an explicit learned STOP does incur its real policy call and policy fee.
At every evaluated policy there is at least one affordable refinement, so its
legal categorical support has K between two and five actions.

## Timing and scalar return

Let tau be the number of completed refinements. A decision at k=tau either
refines and advances k to k+1, or chooses STOP and terminates at the same k.
Physical durations are bounded learned kernel inputs; their sum is a diagnostic.
They neither advance unselected neurons nor define the logical budget or gamma.

The declared net return is

    -fee_init
    + sum_over_decisions gamma^k * (-fee_policy - 1_refine*fee_j)
    + gamma^tau * (G_terminal - fee_decoder).

The terminal surrogate is 0.55*mean(four_heads)+0.45*product(four_heads), in [0,1].
A conservative common root range is
[-fee_init-H*(fee_policy+max_j fee_j)-fee_decoder, 1].
Fees and prices are fixed and nonnegative. They are not learned from these paths.
The root utility center and eta must be fixed consistently when comparing policies.

## Joint-law gradient and fixed-history replay

Each evaluated categorical choice contributes its selected log-softmax through
the complete parameter graph. This includes an explicit STOP. Only a selected
refinement contributes its conditional reset log density; no reset term is
duplicated across heads. Forced termination has no additional choice factor.

Samples count/U and action decisions are detached. Physical payoff paths retain
b-U in Torch. The conditional reset's direct n=0 barrier partial at fixed
(g,mu,sigma,t) is zero, but the full barrier/encoder gradient need not be zero:
policy, drift, duration and payoff paths can still depend on it.

rollout consumes detached supplied action-uniform, normal and positive Exp bases.
_choose uses exact rational comparisons against the sum-normalized represented
F64 probability weights. That protects the categorical threshold arithmetic.
The log-softmax and reset score are numerical approximations to the declared
real-valued law. They are not exact derivatives of a quantized sampling program.
Floating-point error needs separate accounting; no uniform numerical error
bound is established here.

replay recomputes every state, policy, physical parameter, density and payoff at
fixed canonical action/N/U histories. It does not reuse a forward's log density.
It rejects illegal masks, missing decisions and any action after a STOP or
forced terminal. freeze_histories exports only fixed action/N/U data.
detached_trace exports all live graph-bearing trace fields as JSON-safe values,
without pickling a Torch graph.

The trace retains policy logits and probabilities, selected policy log density,
reset physical tensors and log density, state snapshots, discounts, fees, and
all ledger transitions. It permits an independent policy softmax-Jacobian
pullback plus reset-score/Jacobian pullback and the ordinary payoff path.

An additional proposed check is a likelihood-ratio finite difference at theta0:

    mean(exp(logp_theta(path)-logp_theta0(path)) * u_eta(R_theta(path)-center)).

All complete action/N/U histories stay fixed during the perturbation. Its
derivative at theta0 matches the corresponding score-plus-path construction.
Ordinary sample-forward finite differences or resampled categorical differences
are not the oracle for that derivative. The fixed histories remain engineering
fixtures, not an IID sample or an expectation/quality validation.

## Independent static STOP baseline

static_stop initializes and decodes directly at tau=0. It bypasses the policy
loop and has zero policy/physical/reset calls, zero joint log density,
spent=c_init+c_decoder, reserve=0, and the remaining unused budget.

For the default profile and the same theta/input, learned replay [STOP] has raw
return smaller by the fixed positive policy fee. Their raw payoff path gradients
are equal. Their full law terms differ. For eta>0 their transformed-utility path
weights also differ, so equal raw payoff derivatives must not be confused with
equal derivatives of the transformed utility.

This deterministic baseline is a different policy class. A learned STOP path
with a selected log probability and policy charge cannot stand in for it.

## Restricted policy class

Logits are 1.5*tanh(raw). For K legal actions, any one action has probability at
most exp(3)/(exp(3)+K-1) in the declared real-valued policy class. A one-step
unique-best action with utility gap at least Delta therefore admits an example
whose class regret is at least Delta*(K-1)/(exp(3)+K-1). For unit gap this is
approximately 0.16607477 at K=5 and 0.04742587 at K=2.

These are class-restriction examples, not measured regret of this fixture.
No global deterministic-policy optimality or sufficient-state claim follows.
A policy-only update can freeze all parameters outside 42:127; updating the
encoder, physical process or decoder changes the environment and requires a
different policy-improvement argument.

## Predeclared engineering coverage and pending work

The fixtures fix eight full replay histories, two supplied-base profiles,
the static STOP comparison, parameter initialization and proposed tolerances.
The six nontrivial histories are STOP; T,STOP; T,T,T with budget termination;
A,I with budget termination; V,STOP; and four T refinements with B20/H4.
H=0 and B0=init+decoder are separately covered. B20 leaves four units after
four T steps, enough for another policy+T, so it isolates the horizon guard.
The default B14/H4 can afford at most three refinements and cannot isolate H.

Planned checks cover all ledger transitions and call counters, mask legality,
reserve consumption, terminal time, shared barriers and initial/visited gaps,
forward/frozen replay agreement, score/path reconstruction and fixed-history
likelihood-ratio finite differences. Legal zero gradients are allowed, including
unvisited or frozen paths; no all-147-nonzero assertion is proposed.

The fixed bases are not RNG draws, and no candidate behavior has been measured
yet. A new pinned CPU gate, including source identity and complete failures,
must be frozen and approved before execution. The older three-step receipt
does not close this candidate's runtime gate.
