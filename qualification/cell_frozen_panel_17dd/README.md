# Explicit frozen base-feature panel: native controlled experiment

Source control: `69512a4628ec2119b0e6fd8e04ebe0ba732b43b4`.
Audited base: `976a066054d7ced46319d8a3d60373b250a46859` (PR #7972).
Only test code changes. The production selector, drivers, Q24 kernels, ridge
learner, authority checks, and cost accounting are unchanged.

## Question and result

For a fixed base feature map, can Direct and ReLU selection reuse validated base
observations while executing their original edge/head arithmetic? The native
control answers yes for the declared identity-base fixture. Three actual base
forwards capture its three-row panel; twelve subsequent base-owner requests
hit that immutable panel. The uncached selector executes twelve actual base
forwards. Both candidate models, serialized Q24 artifacts, scores, bindings,
and chosen topology are exactly equal under each of two declared edge prices.

This is a physical driver-call reduction, not a changed accounting label. The
original `base_owner_attempts` still counts twelve requests. Capture forwards
and cache hits/misses have separate instrumented counters. Upstream Q24 head
evaluation, downstream inference, ridge solving, and feature hashing still run.

| Native control | Observed assertions |
| --- | --- |
| Price 0 and price 1, three rows | Per condition: uncached 12 forwards; captured 3 forwards, 12 hits, 0 misses; identical artifacts, scores and topology |
| Same panel, upstream weight 1 then 1/2 | Capture remains 3 forwards; 24 hits; each ReLU candidate executes 6 upstream head calls; new upstream creates a different edge binding and fitted artifact |
| Changed request identity | Each of request ID, generation, encoder digest, input digest and input bytes refuses; 5 misses; no further physical forward |
| Missing third panel row | Each candidate keeps calls=3, base-owner attempts=3, failures=1; ReLU completes 2 upstream calls; total capture forwards=2, hits=4, misses=2; no selected model |

## Equivalence conditions and minimal design

The private experiment driver owns immutable pairs of a complete
`SharedEncoderRequestV1` and an output already validated by the original
`SharedEncoderOwnerV1`. The key includes request ID, original generation,
encoder digest, input digest, and exact input Q24 bytes. A lookup returns the
original output bytes; an unknown request refuses. No original driver remains
behind the cache, and no generic online-driver memoization is installed.

For a genuinely fixed deterministic map, replacing repeated calls on identical
requests by these identical validated outputs leaves every later integer
operation unchanged. The same ordered rows then give the same FP64 ridge input,
Q24 freeze, objective, and tie rule on this platform. Fresh outer owners retain
the original base generation. Derived edge bindings still include their actual
upstream artifact; old enhanced features are never relabeled or reused.

An arbitrary stateful, random, context-dependent, or updating driver does not
satisfy that premise. Capturing one observation from such a driver defines a
different frozen-panel protocol and must not be represented as equivalent online
execution. A digest alone does not prove deterministic feature semantics.

A future public capture API should therefore be explicit: bounded admitted
requests, original base identity/generation, validated immutable observations,
and a content commitment to the panel. Unknown requests must refuse. It should
expose capture cost, lookup/hit/miss cost, and recomputed edge/head cost separately.
The present test helper is not that production API and is not a cross-process
cache, permission grant, trajectory collector, or evidence of user consent.

For one three-row Direct/ReLU comparison, the base-forward term changes from
`4n * C_forward` to `n * C_forward`. Total time additionally includes capture,
lookup, copying, hashing, all original fits and all original head work. A full
comparison is faster only when the saved `3n * C_forward` exceeds those added
costs. The identity driver is deliberately cheap; no end-to-end latency or
large-model speedup claim is made. A fourfold reduction of one cost term is not
a fourfold system speedup.

Base row observations can survive a change of upstream weights while the base
map remains fixed. Old Gram statistics generally cannot: a new nonlinear edge
changes coordinates and requires recomputing augmented per-row features and
their statistics. This control reuses base observations and recomputes both
actual upstream Q24 heads and the new derived feature digest.

## Native qualification

The final complete changed Neuron package passes 291/291 tests, 0 skipped,
exit 0. The command takes 39.505 seconds including compilation; nextest reports
27.245 seconds. Those durations describe this qualification command, not the
cache-versus-no-cache runtime comparison. The source runner captures and hashes
10,318 materialized tracked inputs before and after each command; all are
unchanged during the final test command.

An initial compile failed because a nested glob import made `assert_eq!`
ambiguous; adding an explicit `pretty_assertions::assert_eq` import corrected
the harness. This was not an algorithmic counterexample or a red production
regression. The following two-control run passed; the final run includes all
four controls above. Receipts and compressed raw logs retain that distinction.

After tests, scoped `just fix -p codex-hepta-neuron --offline` and
`just fmt --base 976a066054d7ced46319d8a3d60373b250a46859` both exit 0.
The final diff differs from tested source only by rustfmt line wrapping.
Repository instructions prohibit rerunning tests after that final formatting;
the manifests distinguish tested and final bytes. `full/source.diff` records
tested source and `finish/final.patch` records final source.

`run_gate.py`, native metadata, receipts, final hashes, and deterministic gzip
stderr logs are retained here. Empty stdout logs and full duplicated manifests
are omitted; manifest hashes and affected file hashes are in
`native_manifest.json`. Full manifests remain at its remote evidence path.
`bundle_sha256.json` binds the transferred files; this README is added afterward.
