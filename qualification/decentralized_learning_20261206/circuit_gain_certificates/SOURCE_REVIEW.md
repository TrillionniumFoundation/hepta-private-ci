# Circuit certificate study: independent static review

Review kind: complete read of the exact three source files below, with independent symbolic calculations. No import, execution, data generation, fit, network forward, HIA call or production action was performed. The external 1989/1991 bibliography was not rechecked in this review.

## Reviewed identity

- certificate_study.py: SHA256 e2e26f6a0109aa94f2107640458aa72bb9191b4fce02c192e747eed519251f78; 11536 bytes.
- PROTOCOL.json: SHA256 77cb7ecb04c4e581ec7286d9b1d53e5b7d3f713f3a7ab04ab626a68057b379b4; 2782 bytes.
- CERTIFICATE.zh-CN.md: SHA256 3a4abcbbcf93dfa7787973583eabd9d88699964ff1e828fdc86e635e68d4e636; 12612 bytes.

These native files were read in full and their returned SHA256 values matched the frozen identities supplied by the author.

## Findings

No blocking mathematical or fixed-case source inconsistency was found.

The delayed bound uses the sliding history window [t-D,t], includes the complete initial history, assumes every cell updates at every integer tick, and treats q=0 with the stated empty-product convention. The code's componentwise historical maximum is a valid nonnegative envelope for the declared per-edge delay family; it is not a measured network trace.

The append-cell construction is consistent. Independently,
R=[[48/35,8/35],[8/35,48/35]],
r=(13/35,8/35), w=(8/5,8/5), m=22/35 and delta=11/56.
Thus v=(24/35,19/35,1); the three row ratios are
137/192, 97/152 and 137/280, whose maximum is 137/192.
For the retained-weight construction the interval is [3/4,3/2], giving the declared midpoint 9/8.

The rejected closed-loop example has m=-5/8 and exact gain 5/4 on (1,1). The two individually stable switching matrices give the stated product and growing positive witness. The alternative common-1-norm example correctly disproves necessity of a common weighted-infinity certificate for arbitrary synchronous switching; the text explicitly restricts this counterexample to D=0.

The nilpotent eight-cell example has endpoint amplification 128 after seven steps and certificate weight condition 16384. The small-edit squared Frobenius norm is 1/1250 and the positive-vector gain changes from 99/100 to 101/100. Ordered products and the disturbance indices in the 25-prefix finite-horizon identity are in the correct order.

The proof now separates finite static admission from indefinite growth, and explicitly covers norm changes, initial history for added cells, uniform margins, and the need for true gain bounds on a common domain. A conservative gain certificate's rejection is not labeled actual nonlinear divergence. No Hepta gain measurement, foundation-model result, source authorization or chain usefulness is claimed.

## Execution and reporting conditions

1. Much of the calculator's verification is expressed with Python assert. The original execution wrapper must ensure optimization is disabled and retain sys.flags.optimize / __debug__ (including the effective PYTHONOPTIMIZE setting). This review assumes ordinary, non-optimized Python. No additional mathematical scenarios are required.
2. The numbers 520 and 9 count retained prefixes, including the directly constructed t=0 row. The dynamic loop inequalities contain 512 and 8 explicit assert evaluations respectively. The initial inequalities are symbolically valid, but a report should not relabel all retained rows as loop-assert counts.
3. Some universal statements, such as the absence of a common weighted-infinity vector in the alternative example, are established by the written proof. The finite calculator is not a search over every positive vector and should not be described as one.
4. Failed execution, if any, must retain the original source identity and outer logs. A complete output and actual resource measurements remain to be obtained; this static review is not an execution result.
