# Fit 53: frozen four-arm fresh confirmation

**DRAFT — no new entropy, head construction, graph, readout, DP, training, or provider execution.** This is a separate follow-up to the completed five-parent GEN ray study. The existing four fit11/fit23 upper-study programs and their 2,048 schedules remain unchanged.

## Question and fixed arms

The question is whether the already selected fit53 edit improves actual own-law utility on unseen schedules, including against a training-derived edit with the same interpolation coefficient. Every world is evaluated once with all four arms in this order:

| Arm | Frozen construction | Role |
|---|---|---|
| KEEP | Original fit53 parent | Primary reference |
| EDIT | Saved RAW_DIRECT ray head at exactly `t = 1/8` | Candidate being confirmed |
| GD128_FULL | Previously saved RAW_GD128 endpoint | Full training endpoint; descriptive comparison |
| GD128_EIGHTH | Original parent plus exactly `1/8` of the saved RAW_GD128 displacement, correctly rounded once per word | Primary step-size control |

GD128_EIGHTH is constructed once before entropy, using `RN((7/8)*q0 + (1/8)*qGD)` with exact dyadic arithmetic and nearest-even verification. It uses the original parent as its center. It must pass the same actual serialized Q147 ball, B49 byte protection, and canonical nonhead protection as EDIT. There is no new training, target fitting, choice of coefficient, search over seeds, or GEN evaluation of this additional head. The fourth head and complete model bytes are still **unconstructed/unsealed**, so this document is not executable.

The same coefficient controls the particular hypothesis that the earlier difference arose only from using a smaller step. It does not match the displacement norms: the full GD endpoint and direct endpoint have different norms. It also does not erase the direct candidate's additional GEN selection cost. A positive result establishes a comparison between these frozen heads on this schedule population, not a general or matched-total-budget superiority of direct editing over training.

## Source and historical evidence

The original generator and task remain the frozen `def96748960a30eaf917bd43a368cfddddfd547f` sources. `public_sampling.public_world` draws the complete six-tick public schedule. The model's original own-law artifact and confusion matrix supply the evaluation graph. No packet file is opened. Both domains use initial budget3, target/deadline6, prior widths `.125/.375/.75`, delays1/2 and drives−1/0/1. IID uses durations `.25/.5`, read prices `.03/.12`, reliabilities `.65/.85`, failure `.08`, latency `.025`, repair `.03`; OOD uses durations `.25/.75/1.5`, prices `.01/.18`, reliabilities `.55/.95`, failure `.16`, latency `.04`, repair `.05`.

EDIT was selected on the already seen 32 GEN worlds. Its GEN delta-of-F64-means was `0.00625481176361492`, with 8 improved and 24 equal worlds and no degraded world. These observations are selection evidence, not a fresh effect or variance estimate. The present design is expressly able to fail, particularly for EDIT−GD128_EIGHTH, whose unseen effect is unknown.

The original calibration and ray execution costs remain in the report: whole waited CPU25.629846s for the five-parent calibration and107.490863s for the five-parent ray study, with their corresponding work/source ledgers. Per-parent/per-arm/shared work is reported from the original receipts, without charging a shared step twice or declaring the selected arm free. New construction, preflight, sampling, graph building, encoder/readout evaluation, exact certificates, serialization, collection and postprocessing are separately counted.

## Fixed population and sample size

There are two strata, fit53/IID and fit53/OOD, with **4,096 worlds each**. The tentative revision uses64 sequential jobs, each receiving a predetermined block of128; the first32 are IID and the next32 OOD. The exact public-state path bound is1317 per world, so128 worlds require at most168,576 states, below the unchanged312,500 per-job state cap. This partition remains conditional on complete byte and CPU capacity qualification before entropy. The block partition does not change the stratum sample size or test. All four arms share each complete world, graph, semantic input, H and own-law reference, so within-world differences remove schedule variability without comparing different worlds.

One OS entropy request produces exactly262,144 bytes, split into8,192 ordered32-byte seeds. Each seed initializes a fresh original PCG64 sampler; no single long PRNG stream is assumed mathematically independent. The complete entropy, all schedules, the64 partitions and all64 complete source programs must be durably sealed before the first graph or model call.

The exclusion history is the authenticated original4,276 fingerprints plus the already sealed2,048 upper-study fingerprints, a6,324-element disjoint union. Any collision with that history or within the new draw aborts the whole draw. There is no replacement, redraw, favorable subset, additional sample after a weak result, or substitution of the new fit53 study for an existing fit11/23 job. The statistical guarantee is unconditional over the original independent draw; intersecting it with operational success cannot increase false-report probability. It is not a claim of coverage conditional on surviving a collision/operational screen.

## Eight primary statements

For each domain and each of the two contrasts `EDIT−KEEP` and `EDIT−GD128_EIGHTH`, store the **single F64 subtraction of the two already saved F64 initial utility words**. There are four mean statements and four tail statements, each at one-sided alpha1/160. Bonferroni gives family false-report probability at most8/160=.05; dependence between contrasts, strata, arms or test statistics is irrelevant to this union bound. Independence of world seeds within each domain remains a sampling premise.

Mean null: `E[D] <= Fraction.from_float(1e-8)`. The fixed domain bounds are `B_IID=1263/500=2.526`, `B_OOD=3051/1000=3.051`. They follow from the source, not an observed fee or variance. For rho=(1,1/2,1/4,1/8), fixed weights=(1/2,1/4,1/8,1/8), define

`E_mix(mu) = sum_r weight[r] * product_i (1 + rho[r]*(D_i-mu)/(B+mu))`.

Reject a mean null only when the exact rational mixture is strictly greater than160. Every factor is nonnegative and has null expectation at most1; each component and their fixed convex mixture therefore has expectation at most1. Products, weights and the final comparison use the exact dyadic D words and rational B; floating logs are descriptive. No component, weight or bet is selected after observing the new results. A simultaneous one-sided mean lower-bound bracket can be obtained by exact monotone inversion of this same test; a rounded display is not a second test.

The mixture protects against a high-variance regime in which the maximum bet is unattractive. It does **not** uniformly improve power: its half weight on the maximum bet adds at most `log(2)` to that component's sufficient threshold. This cost is included in the planning below.

Tail null: `p=Pr(D < represented -0.05) >= 1/100`. With K bad worlds, reject only if the exact binomial CDF `Pr[Binomial(4096,1/100)<=K]` is strictly below1/160. The exact arithmetic gives **K<=25** as the statistical passing range; K=26 fails. A zero count has one-sided upper bound approximately0.00123828879416. The complete count, worst world and paired values are always reported. This population-frequency statement may pass with a nonzero count, but that does not pass the independent empirical regression gate.

A study-wide **CONFIRMED** result requires all eight statistical gates, complete operational qualification, and **every observed D>=represented−.05 in all four domain/primary-contrast combinations**. Thus the statistical K<=25 condition never relaxes the original zero-bad-world quality constraint. If all statistical gates pass but any of these four empirical gates fails, the status is `STATISTICAL_EVIDENCE_BUT_REGRESSION_GATE_FAILED`; it cannot authorize promotion. Individual gates remain visible on failure. The original empirical delta-of-F64-means and worst-world gates are reported separately, preserving the difference between `mean(D)` and `mean(U_EDIT)-mean(U_reference)` under F64 arithmetic. GD128_FULL and comparisons between GD arms are descriptive and do not enter selection or produce extra confirmatory p-values. Production adoption remains false even for CONFIRMED.

## Why4,096 per stratum

The choice targets a practically modest absolute mean effect of.005 with paired SD.02 as a **hypothetical planning regime**, for either primary contrast. It is not a prediction for the damped-GD contrast or OOD. A Taylor/normal calculation for the mixture's maximum-bet component uses the conservative sufficient threshold `log(320)` and gives:

| Domain | Approximate80% MDE at4,096, SD.02 | Approximate power for mean.005, SD.02 | Power if mean.003, SD.02 | Power if mean.005, SD.10 |
|---|---:|---:|---:|---:|
| IID | .003900 | .999993 | .02046 | .3660 |
| OOD | .004625 | .97891 | .00000628 | .2746 |

For the same mean.005/SD.02 scenario,3,072 worlds give about.685 IID power but only.0133 OOD power for this sufficient component;2,048 is weaker. The mixture can also reject through its other fixed components, so these are not exact mixture-power calculations. They are not finite-sample guarantees. Large or rare negative losses can defeat the test even when the arithmetic mean is positive.

The sample size has a distribution-free cost that cannot be dismissed by the small observed GEN variance: a null distribution can place a small unobserved mass near the allowed negative endpoint. For example, apparently constant positive improvement d is compatible with a zero-mean null that assigns probability `d/(B+d)` to−B. Seeing only the positive outcome for N observations has probability `(B/(B+d))**N`. A valid universal test must respect such alternatives. The tighter source bounds reduce this cost; increasing the sample size is not being used to fill a wall-time target.

`design_math.py` and `DESIGN_ARITHMETIC.json` retain all rational bounds, the exact K25/K26 tail comparisons and a broader scenario table. Their one execution is arithmetic-only, with0.036041356 CPU seconds before serialization, no data/model/entropy. An initial read-only display command had a SyntaxError; the result artifact was not recomputed or overwritten.

## Work, retention and resource mapping

Expected complete work is8,192 full graphs/own-optimal DPs/semantic-H evaluations,32,768 cached four-head calls and F64 policy DPs, and24,576 exact candidate-vs-KEEP certificates (49,152 exact policy DPs and24,576 occupancy passes). EDIT−damped-GD statistics use the already saved actual utilities; its exact initial difference can also be derived from the two saved exact KEEP-relative certificate differences without another DP. All attempted and completed work is retained. Actual counts may exceed nominal setup assumptions only where the predeclared source explicitly charges them; no repeated scientific call is allowed to repair a failure.

Each tentative128-world job retains the original graph, X/H, all four raw six-score/logit/belief arrays, actions/values/occupancies and certificates in the same durable CURRENT/append-frame design. Limits remain: perworld32MiB, perframe group64MiB, groups448MiB,32 declared scientific files488MiB, full provider output512MiB, and science workspace640MiB. The qualified Kaggle envelope separately reserves1280MiB for scientific plus exported copies. Adding an arm requires an explicit new byte/work-capacity preflight before entropy; the prior437-world/three-arm measurement does not certify this four-arm layout or a complete128-world four-arm batch.

The tentative64 sequential jobs retain the original per-job science480CPU/540wall, group-owner590wall/provider600wall and independent collection/semantic-readback240CPU/300wall. Aggregate ceilings are30,720 scientific CPU seconds and34,560 scientific wall seconds, plus15,360 readback CPU seconds and19,200 readback wall seconds. The new total structural state cap is10,788,864=8192×1317; this explicitly supersedes this design's earlier5,000,000 proposal and changes no old-study limit. These are additive budget ceilings, not a measured20-hour result or a completion guarantee. The full source/environment/installer and final packaging costs are inside each scientific clock. Provider queue time, control/transport, release and local preparation are separately retained. Maximum retained output is32GiB plus explicitly accounted metadata/private source custody; local collection must durably offload verified whole objects before the next job rather than assume the current small scratch disk can hold this study.

Reuse the already qualified Kaggle group/cleanup/bootstrap implementation with a new frozen parameterization and new identities; do not mutate the old four-code table or bypass source/account/same-version/whole-output qualification. Any unknown ownership, failed cleanup, incomplete128-prefix, capacity refusal or numerical mismatch blocks inference and further scientific dispatch under this design. Completed prefixes remain available; there is no replacement world or fresh seed. The executable follow-up, final64 exact source sizes, owner parameters, capacity preflight, complete histories, four heads and resource admission remain blockers.

## Evidence scope

This study concerns fit53's supplied finite CTMC/decoder law and two explicitly defined public-schedule distributions. It does not validate arbitrary real-world dynamics, training-seed generalization, the full147-dimensional optimum, the runtime/native numerical implementation, or the Laya/HeptaTrader model line. It makes no production edit. The observed negative reached advantage in one GEN world was materially compensated by later positive advantage; no `A>=0` safe-action filter is imposed on the fresh candidate.

## Capacity revision remains a prerequisite

`CAPACITY_PROOF.md` and the exact arithmetic record explain why256 and512 worlds cannot be admitted using the present312,500-state worst-case contract, and why128 is only a state-safe tentative choice. The unchanged448MiB group cap,32MiB CURRENT cap and480CPU limit are not certified by that state count. The earlier three-arm437-state measurement remains an observed comparison, not a universal four-arm bound. No64-job source, entropy, new head, world or provider request is sealed by this amendment.
