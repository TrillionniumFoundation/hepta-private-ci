# Locked external check on observed service invocations

Upstream [SGD](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78)
from Rastogi et al., [AAAI 2020](https://arxiv.org/abs/1909.05855), [CC BY-SA 4.0](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/LICENSE.txt).
Only the README and Git tree identifiers have been retrieved by this study.
No train, dev or test dialogue blob is present in the partial clone before
this plan. Use the 127 original train files, ASCII order, then all 34 test
files. Train tree e51ac0bf13ec1b3f76533ae2816d47f4012dd911. Test tree
404e6e003a2dd027bcbdc7c2fa0661323c6eca19. Do not use dev, SGD-X or any
test outcomes for fitting. Publish code, fitted model identities and aggregate
metrics only. Treat the test as exposed after first score. This test does
not authorize use of other agents, payment, external actions or release.

For each system turn immediately after a user turn, estimate the probability
of at least one recorded service_call. Project earlier turns by first
emitting any calls of a previous system turn in order as a single assistant
batch using the first method for identity, one return per call and a normal
assistant reply after the batch. If there were no calls, emit just the reply.
No scored automatic return-to-reply positions. Use no annotations, slots,
method names of the current response, assistant text, service_results or
parameters to form inputs. Report all exclusions. This is a turn-level proxy
with explicit event reconstruction, not an interactive policy trial.

Zero-shot: use unchanged parent, exact, loose, blind, blind_all of NAMES_PLAN,
a constant reply, and the train-set mean probability. Adaptation: use the
same 65 columns and an unregularized-feature prior centered at the parent
with 4I coefficient penalty plus old design Gram /16, or plain 4I ridge.
Compare 256 signed binary word-hash features of only the immediately
preceding public user text, with intercept, and a joint 321-column model.
ASCII lowercase alphanumeric tokens, first 64, distinct counts clipped to
presence before hashing, signed by a fixed digest bit, L2 normalize nonempty
vectors. No term selection. 4I ridge for both. Direct solve in float64 then
Q24. Also fit the joint model after files 1, 4, 16 and 64 in the same order.
Validate sums on four train shards. Commit training identities separately
before accessing test blobs. No gradient optimization, online model change
on test, hand-built rules or hyperparameter search.

Primary question: does the exact frozen route lower equal-dialogue Brier
versus unchanged parent and maintain hit? Separate secondary question: does
the full joint direct fit lower Brier versus both full plain-structure ridge
and lexical ridge, while losing no more than 0.5 percentage point in hit
against either? Use paired equal-dialogue means, ties miss, clipped second
coordinate, bootstrap 10,000 draws seed 24122682 sharing indices, upper
quantile 1-0.025/3 strictly negative and hit point rule for each of three
contrasts. Report also file-block sensitivity (same 34 original test files,
leave one out), balanced accuracy, false positive/negative counts, Brier
by earlier call presence and effects of including early automatic replies as
a deliberately biased denominator. Keep tasks distinct by split and printed
dialogue ID and quantify train/test overlap of normalized user histories.
No guarantee that paraphrases, templates or service families are independent.
