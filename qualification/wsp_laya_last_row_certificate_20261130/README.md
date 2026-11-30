# Why the saved Laya last-row edits cannot change these decisions

The one saved-data analysis certifies all 42 original singleton rows for each of the RAW and COMPACT
renderers. It evaluates 1008 exact rational inequalities: six rivals per row, under the original
layer ball and a separately named global-only counterfactual. It creates no candidate and runs no
model, head, gradient, optimizer, hidden-state computation, or graph DP.

| Fixed last-row domain | RAW rows | COMPACT rows | RAW minimum certified gap | COMPACT minimum certified gap |
|---|---:|---:|---:|---:|
| Original layer ball, radius at most 0.0020821878793 | 42/42 | 42/42 | 0.00962491136 | 0.03510245887 |
| Remove only that layer cap; retain original global ball and fixed other layers, radius at most 0.0486081216363 | 42/42 | 42/42 | 0.00356718836 | 0.01408800201 |

These are conditional bounds for the actual **fixed-current-B** factor path, not a claim that all
gauges with the same rounded BA execute equivalently. The ordinary-F32 dot and faithful-F64-norm
premises are explicit in THEORY.md and the protocol. A new hardware/algorithm trace was not
performed. The proof keeps old and new low-rank errors and both final-add errors. The unchanged
base(g) intermediate cancels; its exact weights do not need to be downloaded.

The ideal affine-increment bound also covers any real effective row inside the nominal parent
sphere: its displacement from the exact parent factor product is at most R+E(parent), smaller than
the D used in the calculation. Its affine offset is the original frozen base(g) path. It does not
assert that an unobserved merged weight forward reproduces the saved logits. The actual-F32
extension additionally needs fixed B and the proved factor range. Scorer.1, encoder, feature changes
and arbitrary factor gauges are outside the certificate. Fixed ACT weights do not certify ACT
decisions, because ACT consumes price-derived features.

## What the original completed experiment establishes

The original incumbent already used about 93.8% of the last-layer radius. DIRECT and its cheap
quadratic projected-gradient comparator end at roughly 99.99%, with last-layer relative norms about
0.0049995. The global relative norm is only about 0.00033338, below its 0.0025 limit. Thus the
per-layer cap is the active constraint on the optimization step. Of 384 completed neural steps, only
20 were applied; 364 were rolled back by the existing norm gate.

That does not mean relaxing only the layer cap would improve classification. The second row of the
table encloses the entire remaining global budget and still excludes every price argmax change on
these same cached examples. NLL may improve while top-1 accuracy stays fixed. That is exactly what
the saved outputs show: RAW TRAIN 1/32 and historical 0/10, COMPACT TRAIN 2/32 and historical 4/10,
unchanged by either final last-row candidate.

DIRECT and GD_PROXY_64 produce byte-identical complete adapters for each renderer. The saved
trust-region multipliers dominate the proxy curvature: the Hessian condition-number upper bounds are
about 1.02123 and 1.02043. This helps explain the effective cheap proxy solver. DIRECT was not
faster: whole-arm CPU was 0.11268 vs 0.09342 seconds (RAW), and 0.08454 vs 0.08076 (COMPACT). The
shared feature capture cost, 349.881 CPU seconds, remains part of the original experiment and must
not be hidden in an arm comparison.

## Reproduction and evidence

The original archive SHA is `d3ba1b0d2efec6c77a1f8c00fe2765ca3d0ff234e57b23908d5485831bc75432`
(8,273,897 bytes, 196 members). The parent adapter SHA is
`52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`. The driver verifies both full
files, every archive member, all source-word commitments, the 84 singleton order, seven legal
options, and the saved score words. Private arrays, row receipts and the full per-pair Fraction
result are retained privately. PUBLIC_SUMMARY.json contains only scalar/hash evidence.

The source protocol is SHA `9dedd874e5c746bf75227b0b51c70b20177cbbd7aa2511ca5941f7ae34308788`. The
single certificate child consumed 5.992214 CPU / 6.014900 wall seconds, including its imports and
complete output write. Body-only timing is recorded separately; scopes overlap and must not be
added. Earlier exploratory saved statistics were not fully timed. Three public arithmetic controls
passed in 0.044 seconds; their CPU was not measured. There was no new scientific forward.

This adds a reachability check before another last-row training attempt. It is not an NDU optimizer
or a proof that the full model cannot improve. A next planner would need a source-bound objective
and an admitted direction that changes relevant feature contrasts or another decision component; any
new candidate would still need its own norm, actual factor-path, value and retention checks. Seven
price-bin scores alone do not specify financial NDU.
