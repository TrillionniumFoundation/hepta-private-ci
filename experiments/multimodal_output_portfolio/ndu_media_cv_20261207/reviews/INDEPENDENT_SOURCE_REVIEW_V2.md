# Independent review before sealing the complete CV replay implementation

This review covers the five files listed in `FORMATTING_V2.json`. All 95
inherited files remain byte-for-byte identical to evaluation source
`b950bf2a35d66405110d779e305bb34aeac10f506df435ad5b49d14903ac6de8`.
It supersedes the earlier two-file review for the current implementation.

## Confirmed issues corrected before qualification

The initial new entry forced `torch.set_num_interop_threads(1)`. Reading an
actual original formal training trajectory and an actual original GRADIENT
trajectory established that both had recorded `torch_num_interop_threads=32`
and `torch_num_threads=1`. The original GRADIENT example has trajectory SHA-256
`0bdde960ccf9520ab9bbab5b6ca54b06269c6b45bed4ef3c2b350288e72df46e`
and model execution snapshot
`c5d9d844ef05d90d1fb8a14eee7d9c43cc64269c2b18fe9163a7a1e3a679592e`.
The forced change would have made the inherited strict replay check reject the
old cohort. The entry now observes interop threads without silently changing
them and records interop threads, default dtype, and deterministic-algorithm
state in the new qualification/admission identity. A qualification from another
runtime does not admit the old cohort on ROG.

The first new replay implementation loaded an old `GRADIENTS.json` receipt and
verified the raw gradient against that receipt, without comparing the receipt
to its copy in the already pinned original `RESULTS.json`. It now checks the
original batch index, complete status, returned count, and full receipt equality
before verifying the raw gradient SHA. It also checks all four request counts,
the unchanged history and baseline, all 16 batches, and the actual parameter
partition. The reconstructed original text-RB statistics must equal their
original retained dictionary. These checks bind the comparison to the owned
old cohort instead of merely to whichever files happen to occupy the paths.

## Estimator and replay semantics

The canonical target remains the observer-derived service moment, including
the actual finite-precision text correctness-pattern values. The smooth proxy
is used only for a first-order raw Gaussian control variate. Prefix action and
global event scores retain the canonical risk and the original predictable
baseline. The media score uses the residual appropriate to the fixed
coefficient. The original anchor and live terminal-state paths remain intact.

The fixed coefficient is one for the posthoc comparison; zero returns the
original text-RB graph including its first-trainable zero connection. The
registered emission sigma is checked as 0.035. Owned raw samples, both RNG
identities, and the raw emission score are checked before constructing a proxy.
The scalar proxy's fixed/transported rounding discrepancy is recorded and must
remain within the predeclared `1e-12` bound. Its forward value is anchored while
preserving the transported derivative. This bound is not a relaxation of the
original raw-sample or RNG hash checks and is not a finite-precision unbiasedness
theorem.

The replay implementation computes three functional gradients on the same
frozen batch: original text RB, media CV, and the original anchor. It neither
clips gradients nor steps an optimizer. Original text-RB and anchor core tensors
must match bitwise including their `None` patterns. The four-group Gram matrices
retain both the primary risk-only comparison and the risk plus 0.05 anchor
supplement. The full generator comparison must sum its disjoint core, emission,
and other-generator groups; a single group's norm is not the generator norm.
The same complete group Gram data permits independent arithmetic review.

## Population and qualification boundary

The new qualification comprises five tests and six actual requests for each of
the four pinned ancestors, for 30 requests and 120 actual media files in total.
It checks the raw core Gram reconstruction. None of those requests belongs to
the original formal population. The formal posthoc comparison reads all
36 original frozen snapshots, each with its 16 original five-request batches;
it creates no replacement generation request or optimizer update.

The entry permits explicit model subsets for operational shards. Acceptance of
the whole comparison still requires concatenating every assigned shard in the
original registry order and checking all 36 distinct models, 576 batches and
2,880 owned requests. A successful subset is not the complete-population result.
The comparison is a new posthoc estimator diagnostic motivated by observed
clipping; it does not change the original frozen TRAIN, SELECTION or DEV study
and is not an independent confirmatory test of training gains.

## Formatting and limits of this review

Ruff's F401 check/fix, Ruff formatting, and repository-required `just fmt` all
completed with exit code zero in the isolated full candidate checkout. The only
AST change was removal of the unused `tensor_digest` import in the entry. All
other ASTs were unchanged, existing unrelated changed files retained their
hashes, and no additional unrelated path changed. The final five file hashes
are preserved in `FORMATTING_V2.json`.

The review did not execute the new qualification or formal gradient comparison.
Those actual outcomes must be reported from their newly sealed source and
runtime receipts. No new confirmed blocking source issue remained at the end
of this review. Claims about variance, finite-precision transport, weak core
gradients, or natural semantic performance remain subject to their separate
mathematical and experimental conditions.
