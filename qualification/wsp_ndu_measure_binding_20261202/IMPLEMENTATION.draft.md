# Typed scientific measurement binding — implementation draft

Status: source written; not yet formatted, compiled or executed. Frozen source 925aae6c040e75eaee5a1c94e6e71c9c7b73192b and its 150-test result remain separate. This revision resolves a concrete missing source-unit mapping; it does not inherit a new test result.

## Evidence and host contracts

HWPSEV02 contains a canonical HWPSME02 mapping. Both the immutable evidence owner and registered context owner independently supply semantic-profile identity, scientific metric kind, raw/native versus row-normalized law, aggregation population, source-unit identifier and full definition digest, utility axis, normalized unit, complete registry and normalization-manifest digests. The normalization manifest includes registered physical prices and their authority as before. Expected evidence binding includes this mapping, so changing any field changes evidence content identity.

A similar axis name or a nonzero digest is insufficient. The host remains responsible for authenticating the full unit-definition and semantic-profile mapping. There is still no deployed actual host adapter, actual pricing calibration, or registered deployment context in this research qualification.

## Exact supported order

The admitted scientific statistic is the uniform disclosed-cohort mean of root gross policy values, with the exact world count. All-state noninferiority remains a separate guard witness; an all-decision-state statistic cannot be substituted. AggregateThenNormalize and AfterQualityNormalization are explicit contract fields. Per-root normalization followed by aggregation and costs inside the quality clip are rejected, because aggregate bands cannot reconstruct those operations.

Both absolute baseline and candidate bands are mandatory for the new adapter. Gross delta is retained as scientific evidence but is not assigned to an absolute utility axis. Each absolute band is converted outward from exact binary64 to Q32, affine-normalized, and optionally clipped under its registered absolute rule. Negative scales are refused. Missing absolute bands fail closed; old AffineRelative semantics are explicitly unsupported in this revision.

The quality difference receipt is [candidate.lower − baseline.upper, candidate.upper − baseline.lower], after separate normalization and clipping. Work prices remain separate additive normalized utility charges after the quality clip; a clip never erases the cost owner. A positive gross delta may therefore yield zero normalized quality improvement and a negative net decision.

Directed conversion retains V2's exact bit decomposition and floor/ceiling behavior for negative numbers. Affine endpoints use signed i128 Euclidean division; no saturating cast or truncation-toward-zero substitutes for outward rounding.

## Controls being added

Canonical contract encode/decode and every truncated prefix; old HWPSEV01 rejection; population mismatch; independent metric/law/aggregation/unit-definition/axis/normalization/order/cost-placement mismatch; absolute clip saturation of a positive delta; negative absolute bands with outward subtraction; negative slopes and unsupported per-world order; actual existing NDU result with independent cost owner. These are real typed adapter calls in the crate, not new model forwards.

## Boundaries

The library only returns an advisory two-candidate comparison. No model pointer, training checkpoint, trading state, live rollback, external profile, or price is created. Missing context, pricing, or observations still returns Unpriced. The 925 source and science baselines are unchanged.

The evidence verifier additionally converts the absolute independent difference and paired gross delta outward to Q32 and rejects disjoint intervals. This is a necessary consistency check, not a truth certificate; a correlated paired delta can be narrower than the independent absolute difference. Both the contradictory negative control and correlated-tight positive control are included.
