# Typed trajectory composition study — frozen protocol

Date: 2026-12-29, America/New_York.

## Question

Can Cell operators fitted from observable typed calls form executable paths that
were absent from the observed teacher trajectories? The previous study supplied
the four two-stage paths to the learner. This study extracts observed nodes and
edges, then enumerates compatible paths with a hard depth limit of two. Teacher
matrices and held-out path labels never enter fitting or routing. Port types and
the maximum depth are supplied constraints, not discovered neural architectures.

## Construction and splits

Four raw-to-latent and four latent-to-output affine tools define sixteen possible
pairs. The observed paths form a connected eight-edge cycle. Every component is
observed, but eight pairs never appear in training or model selection. Tool
coefficients and inputs are bounded; training call outputs have bounded noise.
These are generated numeric trajectories, not independent users or API calls.

Each seed uses independent random streams for world, training, selection,
qualification and reporting. Training has 2,048 traces; selection has 512;
qualification has 8,192 independent draws from the equal seen/unseen mixture;
reporting has 2,048 seen plus 2,048 unseen examples. Reporting labels never select
models or alter saved results. Run 24 seeds in each of two contexts:

1. Factor cues: two noisy component cues after an invertible mixing transform.
2. Opaque pair cues: each pair has an unrelated context vector. New pairs have no
   supplied factor semantics. Retain this limitation condition in all reports.

Cells and routers use mean-loss ridge with fixed regularization 0.001. Dense
mixing selects temperature 0.1, 0.25, 0.5, 1 or 2 on the seen selection split.
The pooled readout selects linear, context or input-context interaction features
and ridge 0.0001, 0.001, 0.01 or 0.1 on that same split. Freeze all models before
qualification. No optimizer uses qualification or reporting labels.

## Complete controls and costs

Report composed sparse routing, observed-path-only routing, the best fixed
compatible path selected from all sixteen, selected pooled readout, and dense
compatible-path mixture.
Actual-factor routing with fitted cells is an unavailable diagnostic oracle.
Include every seed in both contexts; no independent teacher requests are made.

Count cell calls, affine MACs, feature products and mixing work. Dense evaluation
caches first-stage outputs, then evaluates all sixteen second-stage pairs. A
MAC is one declared scalar unit; exponentials are counted separately. The cost
model is not calibrated wall time, network, energy or accelerator measurement.
Python lookup/allocation, training amortization, teacher collection and evaluation
costs are excluded, so this concerns the declared inference model, not lifecycle
PoUW profit. Two four-way softmaxes use 36 non-exp scalar units and eight
exponentials; outer weights use sixteen products; clipping uses two comparisons
per output coordinate. Counts are itemized as MACs, other scalar units and exp.

The pooled control has final-output supervision; composed/dense methods also
use intermediate calls and component identities. Report parameter counts. This
is not an information- or parameter-matched optimizer comparison. Missing
component/edge coverage stops the run explicitly; no seed is resampled. The two
contexts share 24 paired worlds, not 48 independent worlds.

## Frozen conditional usefulness rule

Clip predictions to [-1,1]; task loss is MSE/4 and is bounded by one. Cost is
0.0005 times (cell calls + counted scalar units/100). All constants are fixed
before qualification. Composed sparse routing is the sole candidate, compared
with four frozen complete controls. For each control use the fixed mixture of
stakes 0.25, 0.5, 0.9 on bounded normalized gain. Qualification occurs only when
all four processes cross at the same prefix.

Divide total synthetic campaign risk 0.05 over 48 predeclared seed/context
candidates. The conditional rule assumes nonpositive conditional expected gain
for at least one fixed control throughout its null, and fresh qualification
clusters. It does not authenticate users, real costs, consent or deployment.
Retain rejections and exhaustion; no reward or production adoption occurs.

Retain source identities, commands, all-seed CSV and JSON. Attempt Colab through
HeptaRuntime with one stable request identity; recover uncertain submission
under that same identity. Validation and production claims remain separate.
