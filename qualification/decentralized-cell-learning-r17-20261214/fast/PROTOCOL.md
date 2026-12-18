# R17 Q24 certificate acceleration: frozen development protocol

Date: 2026-12-14 (America/New_York). Written before implementing or timing
the new engines. R16 source, results and exposed data are known development
evidence. This is a numerical implementation comparison, not new learning,
generalization or useful-work evidence.

## Frozen lineage and restoration

Upstream: `4740b5d39213ee9e807586de92b5119c446a5e18` (R16).
Data: R13 `wsp/cases.npz`, SHA256
`118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9`.
R16 `residual_guard.py`: SHA256
`03c2efcd0eb7a7a34401e04247aa2b93a450b564ac05b8a68008322beacd8227`.
R16 `replay.py`: SHA256
`a7b454f62499e5692f79cb34fa920aa6fceb25f16297d6454087faa76138094d`.

Recovery exposed a reproducibility defect: the repository R15 recursive source
is 9033 bytes, Git blob `1549e6b2db31fa0f18d9d9dcde4d0543ede4f829`, SHA256
`24dd3989f6f67377e3b040e1ff2ef7e4cd87a13efaa626df4ba8d41d71690d3e`.
R16 pins a 9034-byte local copy with one additional LF at EOF, SHA256
`2495548fe70a6cc28c7754b9ee94f9d252e18ad247867f861862f636d374d36b`.
Verify both digests and the exact single-byte transformation, then construct
an isolated temporary legacy view for the unchanged R16 loader. Do not alter
repository source, old result metadata or old hash checks. The two views have
identical Python tokens/AST; this does not validate any other transformation.

## Intended change and proof obligations

Retain validated R16 row accounting, moments, membership, ridge, stream,
recurrence, fallback and decision semantics. Optimize only `q24_exact` witness
construction and its sufficient action certificate; delegate binary64_exact
to the unchanged reference, without claiming its acceleration.

Engine A (`q24_i64`) decodes binary64 sign/exponent/significand into the same
nearest Q24 coefficient, with ties away from zero. It uses bounded int64 matrix
products, cached vectorized residual norms when safe, and Python integers when
the required squared bounds exceed int64. Equality and first-index handling
must be identical to R16. Never replace a proof with a tolerance.

Engine B (`q24_exact_blas`) additionally permits a CPU NumPy binary64 matrix
product only when a proved sum-of-absolute-products bound is <=2^53. All input
integers, every product and every intermediate sum are then exactly
representable. This assumes binary64 multiply/add or FMA, not reduced-precision
tensor kernels. Convert the exact integer result back to int64; otherwise use
Engine A. The acceptance comparison remains exact integer arithmetic.

For existing d<=128, N<=1e6, integer ridge<=1e6 and |q|<=8*2^24, show all
moment and primal-residual products fit int64. Squared norm and decision
products require separate range checks; no NumPy integer overflow is allowed.
Preserve immutable witness copies and explicit abstention. Same-state,
single-threaded numerical-reference scope is unchanged.

## Validation before timing

1. Run the pinned independent R16 Fraction oracle against both new engines.
2. Compare quantization with exact Fraction rounding for half-ULP neighbors,
   zero/subnormal values, exponent boundaries, coefficient caps and sampled
   binary64 bit patterns. Reject nonfinite or out-of-profile candidates.
3. Compare matrix products and squared predicates with Python integers at
   safe/unsafe boundaries, including large-residual fallbacks and ties.
4. Run both new engines through all four complete Q24 replay widths
   (1,8,64,256), once each. Require identical recorded predictions, proposals,
   statuses and refusals to the frozen R16 arrays. If a platform discrepancy
   occurs, preserve it and investigate instead of changing the expected output.

## Performance measurement

Use the unchanged R16 measured program with an explicitly selected state class;
thus exact row accounting, recurrence, conversion, certificates, actual
fallback, snapshot capture and normal loop overhead are all timed. Independent
state reconstruction remains outside the same boundary as the original.

After semantic checks, compare widths 8 and 256 in three repeats. Randomize
the order of original R16 Q24, Engine A, Engine B and floating resolve within
each repeat using seed 17014. These widths were chosen in advance to cover
streaming and batch regimes without repeating the expensive original width-1
reference. Save every CPU/wall measurement, output digest, refusal count and
phase cost; report medians and individual ratios. Retain all slower results.
The old width-1/64 timings are provenance, not a same-run performance control.

No inference about BP training advantage follows from a faster certificate.
Do not expand the test matrix solely to consume wall-clock time. Only run a
follow-up experiment if a concrete correctness or interpretation risk remains.
