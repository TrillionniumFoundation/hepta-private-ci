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

There are two strata, fit53/IID and fit53/OOD, with **4,096 worlds each**. The current revision uses128 sequential jobs, each receiving a predetermined block of64; the first64 are IID and the next64 OOD. The exact public-state path bound is1317 per world, so64 worlds require at most84,288 states, below the unchanged312,500 per-job state cap. The explicit byte-schema bound below supports this mapping; final source matching and physical/CPU qualification remain necessary before entropy. The block partition does not change the stratum sample size or test. All four arms share each complete world, graph, semantic input, H and own-law reference, so within-world differences remove schedule variability without comparing different worlds.

One OS entropy request produces exactly262,144 bytes, split into8,192 ordered32-byte seeds. Each seed initializes a fresh original PCG64 sampler; no single long PRNG stream is assumed mathematically independent. The complete entropy, all schedules, the128 partitions and all128 complete source programs must be durably sealed before the first graph or model call.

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

Expected complete work is8,192 full graphs/own-optimal DPs/semantic-H evaluations,
32,768 cached four-head calls and F64 policy DPs, and24,576 exact candidate-vs-KEEP
certificates (49,152 exact policy DPs and24,576 occupancy passes). EDIT-minus-damped
statistics use the saved actual utility words. Its exact initial difference may
be derived from the two saved KEEP-relative certificate differences with no
additional DP. No completed call is repeated to repair a failure.

The current pre-entropy revision chooses **64 worlds per job,128 sequential
jobs**,64 IID then64 OOD. It keeps the existing lossless CURRENT and append-frame
semantics. No extra serializer, compression-ratio assumption or state omission
is introduced to fit128 worlds. All4,096 original planned samples per stratum
remain; neither the arms nor statistics change.

`RETENTION_BOUND.md` gives a complete explicit schema bound of6,479,243 bytes
per successful four-arm world and414,680,324 bytes for all64 framed worlds,
leaving55,081,724 bytes below the existing448MiB group cap. It accounts for both
original and normalized graphs, all X/H and four-arm raw arrays, three exact
certificates,36 synchronous checkpoints and the final duplicate report. Ledger
and manifest upper bounds are581,808 and34,048 bytes. Adding the separate32MiB
failed CURRENT, both4MiB metadata limits and24MiB provider/log allowance gives
481,789,188 bytes below512MiB. The4MiB transient pending manifest is charged to
workspace separately. Science workspace640MiB and envelope1280MiB remain hard
limits; the old install/science lifecycle reservation is not replaced by an
artifact-only sum.

These are source-derived schema bounds and four arithmetic controls, **not**
a completed four-arm executable or cloud physical qualification. The new loop
must match the stated field/count contract. A fixed old-world physical preflight
must retain the actual new four-arm bytes, CPU and I/O before entropy. The old
three-arm437-state measurement is insufficient for this step and cannot be
multiplied into a rigorous cloud-seconds bound.

Each new job retains science480CPU/540wall, owner590wall/provider600wall, and
independent complete collection/semantic readback240CPU/300wall. Aggregate
ceilings are61,440 science CPU seconds /69,120 science wall seconds, plus30,720
readback CPU seconds /38,400 readback wall seconds. Their combined wall budgets
total107,520 seconds, approximately29.87 hours, before provider queue, control,
transport, release and local preparation. These are allowed ceilings, not
measured work, a speed comparison or a20-hour completion claim. Complete
provider output allowance is64GiB; verified whole jobs must be durably offloaded
before the next job instead of accumulating them in small scratch storage.

The structural cap remains10,788,864=8192*1317 total states and312,500 per job;
64 worlds need at most84,288. All setup/source/environment/compiler/install,
scientific work, fsync and final packaging stay in the job clock. Original
historical costs and unknown terminal tails remain separate; inclusive counters
are never summed as disjoint costs.

Reuse the qualified Kaggle group/cleanup/bootstrap with a new source/profile
and new identities. The old four512-world programs, schedules, quotas and failure
history are unchanged. Unknown ownership, failed cleanup, incomplete64-prefix,
capacity refusal or numerical mismatch blocks inference and further dispatch.
There is no redraw, replacement world or silent budget increase.

## Evidence scope

This study concerns fit53's supplied finite CTMC/decoder law and two explicitly defined public-schedule distributions. It does not validate arbitrary real-world dynamics, training-seed generalization, the full147-dimensional optimum, the runtime/native numerical implementation, or the Laya/HeptaTrader model line. It makes no production edit. The observed negative reached advantage in one GEN world was materially compensated by later positive advantage; no `A>=0` safe-action filter is imposed on the fresh candidate.

## Capacity revision remains a prerequisite

`CAPACITY_PROOF.md` preserves the original state-only512/256/128/64 comparison.
`RETENTION_BOUND.md` is the later64-world byte analysis and current planned
mapping. The complete four-arm source, physical preflight,128 sealed code
bodies, exact histories, four-head cohort and current provider authority remain
unqualified. No entropy, fourth-head construction or actual fresh model call
has occurred under this revision.
