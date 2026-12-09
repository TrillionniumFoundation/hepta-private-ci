# Frozen episode-entry router fitting protocol

Recorded before the selected students' router-fit/router-selection outcomes are
inspected and before final seeds are generated. Earlier teacher training-set
summaries and the initial pooled student's 6/32 training result are known.

## Inputs and statistical unit

Use the already declared 8 `router_fit` and 8 `router_select` episodes. The
statistical unit is an entire episode. The two selected student experts must
have completed actual separate rollouts on every same initial episode.
Candidate order is `[A, B]`. Each label is that expert's actual full-episode
success, with its actual total tool-call count retained. Individual visited
states and repeated failed repairs are not additional independent labels.

Use only the first public semantic observation's existing fixed 3072 Q24
features. The exporter must verify the recorded observation digest, feature
file digest, encoder identity, exact expert identity and equal episode pairing.
No private grade, future action or task-family identifier is appended to the
features. Head-selection, router-fit and router-selection episodes remain
exposed development data and are ineligible for final retained evaluation.

## Solver and deployment

Append one bias coordinate and use a two-output affine ridge model with zero
prior, SUM squared loss, regularization on all coefficients including bias,
and candidate lambdas `[0.01, 0.1, 1.0]`. Solve the 8-by-8 dual system. Check
the Gram matrix independently from bounded Q24 integer products; retain the
solver residual, any warnings and all costs. No neural backward pass is used.

Freeze parameters with nearest Q24 rounding, halfway away from zero. Do not
clip coefficients or outputs. Native parameter/output-range rejection makes
that candidate ineligible on development; an unexpected final rejection is
a failed final episode, not a reason to revise the same retained panel.
Value is fixed at zero, uncertainty at 0.5 and the native threshold at 1.
Neither auxiliary channel is learned or calibrated.

For each lambda, evaluate two already declared routing rules in this fixed
order: `first_maximum` with zero margin, then strict positive margin of one
Q24 integer unit. Native uncertainty can abstain under either rule. Router
scores are utility predictions; child patch actions separately require a
strict unique maximum and respect native uncertainty.

## Development selection and actual final execution

Select the candidate with the most successful `router_select` episodes, then
the fewest selected expert tool calls, then the earliest candidate in the
lambda/rule order above. An abstained route has zero successes and zero child
tool calls, while its actual routing cost remains nonzero and is reported.
Selection may use the already paid A/B whole-episode outcomes; this is an
explicit development replay, not a new deployed rollout or fresh sample.

Freeze the selected router, both expert heads, candidate ordering, encoder,
native executable and action contracts before drawing final cases. On a final
episode the actual native Circuit runs at entry, chooses one expert and emits
that expert's actual first logits. The chosen expert alone controls subsequent
semantic choices through the native single-expert port. There is no per-state
oracle reselection and no substitution of a recorded future success label.
If the router abstains, the episode is recorded as unsuccessful abstention.

The mean-logit comparison actually evaluates both native heads and compares
their integer logit sums. Averaging quantized parameters is not an equivalent
implementation of averaging individually truncated native outputs.

Report individual A/B, pooled, BP, mean-logit and selected sparse routing on
the same final tasks, including failures. The completed-episode oracle is only
an upper bound. Actual shared-cache costs and logical per-policy encoder use
must both be visible; do not give the first evaluated arm all shared encoding
costs and report the later arms' cache hits as intrinsically free inference.

This router is an external numerical research artifact. Original-owner
training/publication and independent useful-work evaluation are separate
qualification obligations, and are not conferred by this fitting script.
