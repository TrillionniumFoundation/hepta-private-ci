# Hepta continuous boundary dynamics

This directory is the stable home for the new HCSN research continuation.
It is based on main `494689d10dde0883f9140b9ed6c42f1c97833fac` and explicitly
reuses the published QVI, full-law temporal network, and fast-age FIFO work
at `a5522589982f1095925d4029b3dc20fbdf97f6a5`. New derivations and experiments
are distinguished from inherited material in their respective reports.

The proposed network communicates a continuous endogenous boundary and
retains the active probability law, deterministic refractory queue, and
typed boundary flux. It is inspired by free-boundary valuation methods;
neither a financial equity value nor a default probability is assumed to be
a ready-made neuron with repeatable spikes.

## Mathematical results and reproducibility

| Question | Derivation and executed checks |
|---|---|
| What transfers from finance? | [Mapping audit](mathematics/HE_XIONG_MAPPING_AUDIT.zh-CN.md) separates the original He-Xiong debt/equity problem from the added reset-QVI neuron. |
| Does every renewal differentiate? | [Full-renewal sensitivity](mathematics/FULL_RENEWAL_SENSITIVITY.md) and [moving-boundary results](mathematics/MOVING_BOUNDARY_RESULTS.json) include changing reset geometry and every later birth measure. |
| Do actual finite-volume gradients converge? | [Full-feedback adjoint](mathematics/fv_adjoint/FULL_FEEDBACK_ADJOINT.md), [constant-boundary analysis](mathematics/fv_adjoint/CONSTANT_BOUNDARY_ADJOINT.md), and [nonautonomous cohorts](mathematics/fv_adjoint/NONAUTONOMOUS_COHORT.md) treat the implemented half-cell absorption, B3 deposition and exact FIFO. |
| Was the entire hidden derivative exercised? | [Qualification](mathematics/fv_adjoint/FULL_NETWORK_QUALIFICATION.md) and [raw results](mathematics/fv_adjoint/FULL_NETWORK_RESULTS.json) cover all 76 hidden parameters, 15 fixed-duration input amplitudes, repeated renewals and five grid levels. Differences versus the finest finite grid are not certified continuum error bounds. |
| Is there regenerative threshold structure? | [Stationary and dynamic response](mathematics/stationary/STATIONARY_AND_DYNAMIC_RESPONSE.md) gives exact stationary laws, folds, full-law frequency response and a genuine unstable middle branch. |
| Can two analytic moments replace the whole state? | [Finite-observation obstruction](mathematics/stationary/FINITE_OBSERVATION_LIMIT.md) and its [explicit counterexample](mathematics/stationary/NONCLOSURE_RESULTS.json) show why arbitrary hitting flow and exact refractory delay require additional state. |
| Are the two outer scalar branches stable in the complete state? | [Full-law linear stability](mathematics/outer_stability/FULL_LAW_LINEAR_STABILITY.md) gives weighted exponential decay of the entire linearized active and age law at two specified half-line equilibria, supported by whole-half-plane interval certificates. |
| Does nonlinear local attraction follow? | [Local nonlinear stability](mathematics/outer_stability/LOCAL_NONLINEAR_STABILITY.md) proves it for those two scalar half-line equilibria through an eventual differentiable full-state map after the refractory delay. The weighted-density neighborhood and unquantified local basin are explicit. |
| Does that mechanism survive task training? | [Selected-model mechanism analysis](mathematics/stationary/TRAINED_REGIME.md) proves that all 24 cells of the selected anchored models have unique half-line stationary boundaries for every constant drive; their task gain cannot be credited to the constructed static bistability. |
| How is finite upper escape bounded? | [Discrete escape certificate](mathematics/stationary/DISCRETE_ESCAPE_BOUND.md) uses the actual finite-volume/B3/FIFO chain and an adaptive exponential barrier; the bound is separate from rounding, discretization and task error. |
| Does the long delay observer remain numerically controlled? | [Long-cache package](mathematics/long_cache/) retains the failed unrebased experiment, the periodic-rebase analysis and collected long-horizon qualifications. The original trained implementation already contained periodic rebasing. |

The finite-horizon derivative theorems require the stated positive diffusion,
reset gap, release-compatible fields, fixed parameters and canonical refinement.
They do not prove global optimization, uniform-time nonlinear stability, or
a statistical/training-time advantage. The proofs are research derivations
with independent internal review, not externally peer-reviewed results.

The [core manifest](mathematics/CORE_THEORY_MANIFEST.json) fixes sources and
inherited prerequisites. Each numerical qualification runs from its own
directory with Python, NumPy and SciPy; interval stationary checks also use
mpmath. The direct Volterra reference has quadratic time-grid cost. The
full-network finest-grid derivative experiment has substantially greater
time/memory cost than the short coarse demonstration; its exact runtime and
stored-state size are retained in the result JSON.

## Completed task training

The [three-seed experiment](experiments/primary_training/README.zh-CN.md)
contains fifteen completed small-model fits, all selected models and
development predictions, original scientific sources, and the retained
timeout/resume history. Anchored Hepta reaches 91.639% mean development
accuracy; the 172-parameter MLP reaches 93.802% and trains faster.
The [twelve additional tiny SNN/Transformer fits](experiments/tiny_comparators/README.zh-CN.md)
use the same data split and optimizer schedule, while explicitly retaining
their architecture, causality, surrogate-gradient and compute differences.
The [six matched anchored controls](experiments/matched_anchor_controls/RESULTS.zh-CN.md)
are also complete: fixed local pricing reaches 91.616%, versus Hepta
91.639%. This does not support attributing the improvement to the explicit
pricing feedback. [Nine sealed VP models](experiments/sealed_vp/README.md)
include six no-BP variants and three BP variable-projection comparators.
The [complete weight-learning research package](experiments/weight_research/README.zh-CN.md)
retains all candidates, causal-realizability obstructions, noisy trajectory
compilation tests and measured costs. Forward-only search does not establish
a general end-to-end speed advantage over BP in this experiment.
These are development-set results, not held-out-writer or multimodal claims.

An [equivalent batched reference evaluation](experiments/anchored_batching/README.zh-CN.md)
reduces one measured anchored forward/backward kernel from .9043 to .4615
seconds on T4. It was qualified after the original fits and is not a
retrospective claim about their end-to-end training time.

## Repository scope and completion boundaries

[Current-main inventory](audit/CURRENT_MAIN_SUMMARY.json) covers the complete
11,575-entry main tree, including 6,567 Rust and 398 Python files. The audit
physically reads and checks all 11,575 tracked objects against their Git blob
identities ([record](audit/ENTIRE_MAIN_CONTENT_VERIFICATION.json)); it also uses
whole-tree search plus focused semantic review of the
neuron, training, artifact, inference and research paths. It does not claim
to have read every line of unrelated or vendored code, or every historical
branch.

The main repository already contains a non-BP PFT candidate contract. The
old `HCSNPD01` phase reader remains a different model family from the new
eight-cell full-law QVI network. Existing contract declarations, mathematical
theorems, numerical checks, real task training, and production activation
are separate completion criteria. No universal advantage over SNNs,
Transformers or multimodal encoders is asserted by the material here.

## Typed native implementation and actual gates

The new [HCSNQ001 core](../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) and
[owner-validated consumer](../../codex-rs/hepta-agentd/src/hcsn_qvi_model.rs)
are additive implementations in the actual crates. Permanent regressions
cover every state coordinate, real selected models, source withdrawal and
signed incompatible candidates. The full [integration report](audit/native_continuation/NATIVE_INTEGRATION.zh-CN.md)
and [remaining boundaries](audit/native_continuation/NATIVE_CLOSURE_BOUNDARIES.zh-CN.md)
include the exact original recipe outcomes and public evidence identities.

`just fmt` and the two affected `just fix` recipes passed. The complete neuron
crate passed 199 tests. The complete Agentd run passed 315 of 318 executed
tests; three pre-existing native terminal-capture tests failed because their
hard-coded `/tmp` fixture location hit a user disk quota, and six existing
tests remained ignored. The full Agentd gate is therefore not green. New QVI
and existing PenPhase regressions passed. No test rule, permission or quota
was changed to conceal this environmental failure.

This is a read-only typed consumer with `DENY_ALL` execution posture, not a
production grant or activation. The fixed-format eight-cell family is
distinct from both the old PenPhase model and the separate scalable research
prototype. Results, including failures, retain their exact source identities
and stated domains rather than being promoted into a broader completion claim.
