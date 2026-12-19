# Accessible-target dominance in feature self-reconstruction

This is a mathematical limitation of the eight-image natural-feature pilot
(protocol Git blob 8285a538b289cc3635f14221ce6ebef0cd971083), not a new
experimental result.

## Proposition

The pilot measures a raw CLIP input g_i, computes f_i=(g_i-m)/s with fixed
positive s, gives the generation procedure access to f_i, then evaluates
its output against that same f_i. Assume each evaluated raw target g_i has
strictly positive norm. The proposition is about exact real-valued metrics.

Suppose the admissible output actions include returning an already available
feature. Let identity return f_i without a MUNI encoder/flow call. Suppose
task utility is componentwise nondecreasing in negative standardized MSE,
raw target cosine, R@1, R@3 and reciprocal rank; additional compute cost is
nonnegative and enters NDU with a nonnegative price. Identity then weakly
dominates every generated-feature action. A strictly positive price and
strictly positive additional generation cost make the dominance strict,
unless another required deliverable or admissibility constraint excludes
identity.

Proof. Identity gives MSE zero and cosine one, the respective optima. Its
gallery rank is also the best attainable rank. For a distinct normalized
target direction it ranks first. If positive-multiple target directions
coincide, those gallery members tie for every query direction and their
fixed tie-breaking order cannot be improved by another generated vector;
identity places that unavoidable tied group above all other directions.
Identity has no additional MUNI compute. Monotonicity proves dominance,
including for nonseparable global utility. Expectation over posterior/flow
noise preserves the inequality.

A zero-norm target is outside this cosine/rank proposition. The protocol
must flag its cosine as undefined and apply the declared retrieval-failure
rule; identity is not claimed to have cosine one in that case. No natural
forward has yet established the positive-norm premise for these eight inputs.
Floating-point near ties and cosine rounding also require the independent
numerical replay; the real-valued proof does not certify their stored ranks.

The foundation encoder needed to obtain g_i must still be charged fairly
to both actions. Its common cost does not eliminate the additional MUNI
encoder and flow cost.

## Consequence for NDU portfolio control

With only these utility components and the same accessible target, an
optimal controller allocates no budget to these flow trajectories.
A Bellman/HJB solver cannot make that task definition nontrivial. A claim
that a positive-cost generation plan is optimal would require an additional
stated utility component, deliverable constraint or restricted action class.

The 36-plan pilot instead tests a specific mechanism: whether released MUNI
weights retain real-photo feature identity and react to the paired context
intervention. Its one-, seven- and twenty-five-step complete solves share
initial noise but use different grids. They are not 1/7/25 prefixes of one
trajectory and cannot be reinterpreted as direct adaptive-stopping evidence.

## Required change for a nontrivial next task

An externally requested target must not already be available as an
admissible output at the decision point. Cross-modal generation, a hidden
continuation target, or a specified transformation can provide such a task.
Inference must not access the evaluation target. A concrete delivered
modality must eventually be evaluated, beyond an internal feature alone.

A deliberately restricted bottleneck experiment is also legitimate:
the controller can observe only a compressed posterior and cannot return
the original input feature. This yields an optimum within that explicit
policy class, not an unrestricted multimodal optimum. Removing identity
only from the plotted baselines would not fix the admissibility question.

HIA can specify observation/action types, deliverables, budget ownership and
state provenance. A runtime check can verify conformance to those interfaces.
It cannot supply the task utility or turn self-reconstruction into a heldout
multimodal generation task by itself.
