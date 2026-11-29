# Fixed-generator utility bound and eight-test confirmation family

Draft mathematical contract. No new worlds, parameters, or evaluation calls have been produced.

## Fixed source assumptions

Use the immutable original generator and semantics in def96748960a30eaf917bd43a368cfddddfd547f: vendor/public_sampling.py, semantic/joint_task.py, and vendor/value_graph.py. Their complete SHA256 values are in DESIGN_DRAFT.json. General validate_public alone is insufficient: it does not give the fee ceiling required here.

The proposed IID and OOD supports are fixed before entropy. Across both, read price is at most the represented .18, repair price .05, latency price .04, duration 1.5, and the deadline is six ticks from tick zero. Every legal continuation advances exactly one tick. A step can charge READ or REPAIR, followed by latency; it cannot charge both READ and REPAIR.

All arithmetic claims below require the frozen finite binary64 RN/gradual profile and the unchanged source evaluation order. No weights or observed test outcomes determine the bound B.

## Uniform fee and weighted-DAG bound

The exact real maximum nominal per-step charge is bounded conservatively by .181+.061=.242. These rational bounds exceed the relevant represented source constants and the rounded latency product. Along six steps, accumulated charge remains below 1.5. Each of the two charge additions and the subtraction that records a graph edge fee has absolute rounding error at most 2^-52 in this bounded range. Thus the recorded nonnegative fee is strictly below .242+3*2^-52 < 1/4. This is a source-support calculation; no data-dependent observed fee maximum is substituted for it.

The original exact graph checker verifies nonnegative stored dyadic edge weights, at most three outcomes, one-tick edges, and exact outgoing mass discrepancy at most epsilon=1/50000000000. Preserve those stored weights. Do not normalize them.

Set a=1+epsilon. For a policy with at most six continuations, total terminal mass is at most a^6. One direct proof assigns a unit terminal mass at leaves and applies backward induction: a terminal node has mass1<=a^k, while a continuing node with k ticks left has mass at most a*a^(k-1). At continuation depth j, edge-weighted mass is at most a^j. Therefore for exact weighted-DAG utility,

    -a^6 -(1/4)*sum(a^j for j=1..6) <= U <= a^6.

The actual three F64 terminal payoff values are in [-1,1]: the source checks p in [0,1] before forming 0, 1-2p, and 2p-1. This argument uses no hidden labels and does not infer physical probabilities from a rounded sum.

For the source ordered F64 policy DP, each edge subtracts one fee, multiplies by its nonnegative stored weight, then enters an accumulator with at most three terms. In the range above, every exact intermediate has magnitude below4. Bounding each of these at most nine operations per visited continuation node by 2^-50 absolute error is conservative, including gradual underflow. If E_k bounds total value error at depth k, E_0=0 and E_k <= a*E_(k-1)+9*2^-50. Six ticks leave an error far below 10^-12. This deliberately loose error bound gives every reported F64 initial utility inside [-3,2].

The single RN subtraction used to store a paired difference adds negligible error relative to the unused slack. Thus every paired hard-policy difference D=U_direct-U_keep satisfies **D in [-5,5]** under the fixed source and numerical premises. B=5 is fixed before any fresh world. No observed fee, empirical variance, norm, or utility tightens B.

Before freezing execution, the uniform source-support derivation and its numeric implementation must receive independent review. The runner must also independently check the stated graph and fee contracts; any violation aborts the complete study and is retained, without clipping values or replacing a world. Mathematical sampling/coverage statements are conditional on the fixed generator and numerical contract representing the stated population. Operational abstention does not convert this into a general proof about arbitrary public schedules.

## A finite-sample mean lower bound

For IID paired D_i in [-B,B], let mu be the population mean and B=5. For mu>-B,

    X_i = (B+D_i)/(B+mu) >=0,       E[X_i]=1.

Independence gives E[product X_i]=1. Markov's inequality therefore gives

    Pr[ (alpha*product(B+D_i))^(1/N)-B > mu ] <= alpha.

The endpoint mu=-B is deterministic and handled separately. Under the null E[D]<=delta, using B+delta in the denominator instead gives expectation at most1. The proposed one-sided mean decision is consequently

    product(B+D_i) > (B+delta)^N/alpha.

Here delta is the exact dyadic Fraction.from_float(1e-8), alpha=1/160, and N=512. Convert the stored F64 D_i exactly to Fractions. Compare the products with integer/rational arithmetic; display logs or an approximate lower bound only after the exact decision. If any D_i=-B the product is zero and the improvement test cannot pass. No rescaling chosen from fresh outcomes is permitted.

The log form is useful for interpretation but is not an independent test: sum log(1+D_i/B) must exceed log(160)+N*log(1+delta/B). Positive arithmetic mean alone does not ensure this test passes; sufficiently variable or harmful outcomes reduce the product. A pass is still a valid statement about the arithmetic population mean under the assumptions above.

## Tail event and multiplicity

For each of four fixed fit/domain strata, also test p=Pr(D<-.05). The original empirical worst-world gate requires zero such events. If all N=512 events are absent, the one-sided exact binomial upper bound at alpha=1/160 is

    p_upper = 1-alpha^(1/N) = approximately .00986348246.

It is below the predeclared1% population-tail threshold. The corresponding exact rejection of p>=.01 uses (99/100)^512 < 1/160. Counts and the original worst-world gate are always shown, including on failure.

There are exactly eight primary statistical statements: four means and four tail probabilities. Applying alpha=1/160 to each gives a Bonferroni family false-rejection bound of .05. No independence between these eight tests is required. Four strata must be reported individually; no favorable pooling replaces a failed stratum. The unchanged empirical gates mean>1e-8 and worst>=-.05 are additionally reported.

This is conditional on independent identically distributed schedule seeds within each fixed stratum and the bound/source assumptions. The draft uses one OS entropy call for 2048 disjoint32-byte seed blocks and a fresh identical per-world sampler per block. Each deterministic PCG64/world mapping defines the sampled distribution; mathematical independence of successive outputs of one long PRNG stream is not asserted.

Freshness or operational failures abort the entire fixed draw without replacements. The probability of an erroneous *reported* claim remains at most its original bound because reporting intersects the error event; this does not assert the same coverage conditional on passing every operational screen.

## Why512 rather than an arbitrary long run

The exact zero-event tail calculation needs at least505 samples to put the alpha=1/160 upper bound below1%;512 is a convenient fixed size. At256, this upper bound is .01962967664 and the mean product penalty is larger.

In a low-variance approximation with outcomes well inside [-5,5], the mean needed for about80% power is

    5*(exp(log160/N)-1) + sigma^2/10 + .841621*sigma/sqrt(N).

This is an illustrative Taylor/normal approximation, not a finite-sample guarantee and not an estimate from the new data. At N=512 it is approximately .05192, .05453, .06536, .09341 for sigma=.05,.10,.25,.50. The exact product decision remains unchanged if the assumptions fail.

For comparison, a standard range-only Hoeffding lower bound uses a penalty10*sqrt(log160/(2N))=.70400 at512. Merely reducing that penalty below .1 requires at least25376 observations per stratum, before adding a power margin. Such a budget is not proposed. The product construction is a more discriminating finite test for the expected low-variance regime, while still being allowed to fail.

Historical GEN gains do not establish the new effect, variance, tail frequency, or power. No N increase, candidate change, additional BP fit, or new entropy follows a disappointing result.
