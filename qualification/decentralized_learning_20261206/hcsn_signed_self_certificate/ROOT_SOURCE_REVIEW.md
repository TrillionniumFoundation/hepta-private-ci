# Signed self certificate source review, 2026-12-06

This is a source review and an authorization for one bounded new attempt after this commit is published. It is not a certificate result.

The root reviewer independently read all four v1 Python files and the full protocol, then checked that v2 contract.py differs only in PATHS. propose.py, verify.py and run.py are byte-identical. The two frozen manifests and all v1 objects are retained; neither design has executed numerical search at publication time.

The mathematical checks cover the signs of Bernoulli derivatives, the bottom-only killing flux f = h down[0] R[0,:], R' = h R Q' R, the derivative of that flux, zero-mass path coordinates, convexity over simplex vertices, positive-pivot interval elimination, outward integer arithmetic, Taylor remainder and positive moment doubling. The strict verifier imports neither NumPy nor the proposal geometry. Proposal success has no proof status. FAIL requires a strict point lower witness; an unresolved upper bound is INCONCLUSIVE.

The old path (0,...,25,27,26) is analytically impossible for all positive weights: for z=e_age1-e_age0, the feedback term vanishes and Jz=e_age0-reset. The input norm is w26, whereas the output is at least w26+w25. With uniform weights the exact ratio is 20; under the declared weight bound it is at least 1+19/65536. This is a pre-execution design finding, not a numerical result. The separate proof is retained.

The new path0 is (0,...,27), and path1 remains (27,26,0,...,25). Their uniform age-direction ratios are 19 and 8, so uniform fallback is not presumed feasible. This revision does not alter any parent, sample, q grid, quantization, precision, threshold, budget or result classification.

The allowed execution is exactly one create-only attempt using v2 sources and the pinned TABLES bytes. At most 48 distinct self blocks, 96 frozen candidates, 480 LP calls subject to 180 seconds, and a separate integer verification subject to 600 seconds / 264 shared geometries / 8,000,000 norm row terms are allowed. The outer child deadlines remain 240 and 660 seconds. No fits, episodes, model forwards or teacher calls are part of this work. Unknown job effects must be resolved from the original durable identity, never by launching the same experiment again.

PASS would certify only the selected path norm for the declared exact-real relaxed self-family. It would not certify actual FP32 execution, cross-Cell scheduling, parameter switching, task quality, reward, or a foundation model. Missing/timeout/precision-limited work must remain explicit. The full cost and every unsuccessful result must be retained.
