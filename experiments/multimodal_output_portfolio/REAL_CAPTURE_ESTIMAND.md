# Estimand of the first real-encoder pilot

## Fixed experiment

The captured-feature candidate has eight training pairs and eight validation
pairs, one legal assessment action, one fixed root-to-terminal duration,
fixed preferences, zero nominal fee and immutable empirical transition counts.
It tests real encoder-to-native-head integration and a once-used validation
decision. The following reduction determines what its utility comparison
can identify.

## Proposition: one-action fixed-clock equivalence

Let g_i(theta) be terminal assessments in [-4,0], with probabilities p_i
fixed independently of theta and summing to one. Let E>=1 be a fixed clock
coefficient. Write

\[
m(\theta)=\sum_i p_i g_i(\theta),\qquad
J(\theta)=\Phi_E(m(\theta)),\qquad
\Phi_E(m)=\frac{4Em}{4+(1-E)m}.
\]

The denominator d=4+(1-E)m is at least 4. Therefore

\[
\Phi_E'(m)=\frac{16E}{[4+(1-E)m]^2}>0.
\]

Consequences and proof:

1. For any two feasible heads, J(theta_1)>J(theta_0) exactly when
   m(theta_1)>m(theta_0). Their argmax sets over the same feasible head set
   coincide, even if that set is nonconvex. This follows from strict
   monotonicity, without an existence assertion for an optimizer.
2. Wherever m is differentiable, grad J=Phi_E'(m) grad m. Stationary points
   coincide and terminal cotangents are p_i Phi_E'(m). These identities
   follow directly from the chain rule.
3. At a common base theta_0, consider plain ascent theta+=eta M grad
   with the same fixed linear preconditioner M and trainable mask. Setting
   eta_mean=eta_NDU Phi_E'(m(theta_0)) makes the real-arithmetic proposed
   vectors identical. A common projection then receives the same vector.
   Substitution proves the claim. Gradient-dependent normalization, clipping
   or separately evolved optimizer states require their own analysis.

For g_i=-ell_i, this is mean-loss minimization. In the frozen pilot ell_i is
quarter-Brier loss on the same empirical pairs. Comparing equal numerical
learning rates without accounting for the displayed scalar can identify a
step-scale difference rather than a portfolio-control advantage.

The actual Q32 evaluator and anchored f32 pullback retain their separate
numeric profiles. Rounding can create ties or interval uncertainty; the
real-arithmetic statement is not an unmeasured bit-identity assertion.
A numerical equal-step comparison must retain actual seeds, summation order,
projection and stored words. The implemented updater selects the midpoint of
each retained gradient interval, applies the fixed step, converts the proposal
to f32, and checks the mask and coordinate/L2 bounds. It does not require the
whole gradient interval to round to one f32 word or establish robust descent.
The separate task-loss assessor requires a uniquely admitted rounded Q32
terminal value; that admission rule is not the parameter-update rule.

## How dynamic control changes the problem

Controlled duration or authorized preference dynamics can make E depend on
control/parameters within the registered dynamics and immutable objective.
A controlled transition law adds probability derivatives. Different
continuation branches, pending completions, cross-output assessments and
coupled remaining budgets can change rankings or future feasible choices.
Each extension keeps the declared filtration and charges its physical costs
once. Policy mixing before a service flow and outcome mixing inside the
nonlinear aggregator must retain their respective conditioning order.

A minimal exact contrast uses two observed contexts of equal probability.
Both actions are feasible. Positive clock durations log(2)/kappa and
log(4)/kappa produce E_A=2 and E_B=4 for fixed kappa>0.

| Context | Mean A | E_A | Phi_A | Mean B | E_B | Phi_B |
|---|---:|---:|---:|---:|---:|---:|
| 1 | -1/2 | 2 | -8/9 | -3/8 | 4 | -48/41 |
| 2 | -1/2 | 2 | -8/9 | -1/8 | 4 | -16/35 |

All terminal means lie in [-1/2,0], the binary quarter-Brier assessment range.
The mean-assessment rule chooses B in both contexts. The clock-aware rule
chooses A in context 1 and B in context 2. A preceding public mixture node,
outside these completed action flows, gives

\[
J_{\rm adaptive}=-212/315,\quad
J_{\rm fixed\,A}=-8/9,\quad
J_{\rm fixed\,B}=-1168/1435.
\]

The adaptive gain over the best fixed action is exactly 52/369. Any common
outer strictly increasing Phi preserves the ordering. These fractions follow
by direct substitution and averaging. They describe a deterministic finite
reference, not a measured CLIP result or calibrated physical latency.
They establish that available context plus a controlled clock can change the
preferred action. They do not require interior portfolio weights or claim
a diversification theorem.

## Requirements frozen before a subsequent portfolio comparison

The current raw selection, producer recipe and single update remain fixed.
The current validation split supports its declared candidate decision once.
A further portfolio experiment freezes its own new evaluation split and
resource policy before inspecting that split.

Compare the shared frozen-encoder/task-head baseline, mean-assessment
training with matched step scale, the best feasible fixed allocation found
on training data, equal allocation, and contextual global-NDU control.
Report encoder, continuation estimation, search, verification and final
output work individually and in the full process total, under matched
feasible resource constraints.

At least two legal actions must offer a consequential difference in
duration, conditional outcomes or future budget usage. Runtime features must
precede the action. Record observed durations and support; do not infer costs
from post-selection quality. Simultaneous output choices require a joint law
and fixed cross-output assessor. Marginal feature scores alone do not define
that portfolio payoff.

Evaluate task quality, cross-output consistency, measured resources,
completion times and fixed external utility. Paired uncertainty estimates
must preserve image/episode groups and account for selection. The first
eight validation pairs cannot by themselves establish full-modality
optimality or a training-speed advantage.

## Classical background and current implementation

Merton's continuous-time formulation motivates the control/resource analogy.
Duffie and Epstein's stochastic differential utility provides recursive-utility
background and a smooth-Markov HJB connection under its assumptions. Neither
paper supplies the dynamics or sufficiency of a learned multimodal state.
The proposition above follows from this repository's particular aggregator.

- Merton, Journal of Economic Theory 3 (1971), 373-413:
  https://www.sfu.ca/~kkasa/Merton_71.pdf
- Duffie and Epstein, Econometrica 60 (1992), 353-394:
  https://people.bu.edu/lepstein/files-research/SDU1992.pdf
- Unified implementation: ../../docs/learning/NDU_FBSDE_SPEC.md
- Frozen captured-feature source: Git blob 197f47b832aea79f04cd32e3af1ddde8e9a823a3.
- Producer source review: Git blob 0389587155da403f18c80a9a9fd71f1794e53ab8.

No reference, model, encoder, optimizer, native binary or deployment action
was executed to prepare this mathematical note.
