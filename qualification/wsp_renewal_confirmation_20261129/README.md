# Prospective Renewal confirmation: frozen design, execution not started

The design in [PROTOCOL_DESIGN.json](PROTOCOL_DESIGN.json) separates the remaining GEN solver experiment from a fresh schedule test. No new BP fit, entropy draw, graph, hidden state or confirmation outcome has been produced under this design. The active-set arm is included now, before its result is known; it cannot enter only if it looks successful.

## Question and comparison

Can a frozen direct-edit procedure preserve useful task quality on new public schedules, and how does it compare with one task-value gradient baseline under a declared CPU allowance?

The five arms are KEEP, the five fixed R2 B heads, strict Q147 V2, the prospective Q147 active-set procedure and one masked Q147 BP procedure. The two Q procedures are the primary direct-vs-BP comparisons. Belief is a secondary mechanism confirmation: it edits a different row family and is not presented as a coordinate-matched BP comparison.

Strict V2 uses candidates only for fits 11, 37 and 71; fits 23 and 53 route to KEEP. Active-set failures, unqualified code, unresolved rank and missing artifacts also route to KEEP according to the rule frozen now. The raw failed candidates remain diagnostic records. They never improve the routed-method summary, and no confirmation result can reselect a head or solver. The fixed R2 B heads have already passed their independent exact absorption check.

## The genuine task-value BP source

The baseline comes from original [soft_value.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/soft_value.py), SHA256 ebd4926948de26f515b7bda54f59b00db17282df5cea5efa68f58b1a10e465ca. It evaluates complete stochastic soft-policy return, including real own-law terminal payoff and edge fees, and differentiates that task value through the head. It is not the later #6984 squared-score distillation PGD.

The fixed baseline masks the gradient to Q147, preserves B49, retains temperature0.1, penalty0.001, the original normalized step schedule and original represented radius, and allows at most128 updates. It chooses the best completed GEN soft objective with the old tie rule; it does not repeatedly select on hard-policy or fresh outcomes. The original hard-policy GEN mean/tail gate and exact radius are checked once on its final candidate. Analytic derivatives still count as gradient-assisted training.

Each fit's total BP parent-phase allowance is the next quarter-second above the larger of its measured complete V2 and active-set parent-phase costs, capped at120 seconds. Those measurements include planning and both original candidate validations; they are not isolated solver costs. The numerical allowances are fixed before the first BP call. At most75% is available for iterative fitting, reserving the rest for final binding and GEN checks. Over-budget attempts are rejected as KEEP with their costs retained. There is no time padding to manufacture equal actual cost.

The current V2-only ceilings would be1.75,2.25,1.5,2.25,2.25 CPU seconds. The pending active-set attempt may increase them by the deterministic rule, regardless of whether that attempt succeeds. A shared admitted ceiling is not an equal-runtime result. Actual CPU, updates, information access and verification costs must be reported separately.

## Which data are fresh?

The existing original selection and confirmation worlds have already been used. Their two public manifests each contain80 schedules. Their union with the original3796 fingerprints has been checked and contains3956 distinct fingerprints. The #6984 score-distillation study used another160 schedules; its public entropy, model seal and original WORLD-file digest support a metadata-only reconstruction, which must be verified before new sampling.

The new cohort uses16 IID and16 OOD schedules per fixed parent:160 worlds total. The sampler and both public domains are the frozen original ones. Only after every actual parent/head/source hash, attempt cost, failed candidate and KEEP rule has been sealed does a single32-byte entropy draw produce the independent fit/domain seeds. All schedules are frozen and checked for historical/intra-batch collisions before graph construction or any candidate inference. A collision aborts the attempt; it does not trigger a replacement or a new seed.

This is prospective schedule generalization under the parents' own stored probability laws. It is not independent real-world labels, financial returns or generalization across a population of model-training seeds. Absolute novelty across every external repository is not asserted; disjointness is checked against the authenticated history known to this study.

## Executable phases and required inputs

The source contract in [SOURCE_CONTRACTS.json](SOURCE_CONTRACTS.json) identifies the exact original loader, own-law graph builder, representation, hidden kernel, hard decoder and soft-value objective. The original170 private inputs already supply all GEN models, graphs and hidden slices. The five R2 B heads and five V2 full-model/head digests are fixed in the design. V3 and BP outputs must be sealed by the same contract after their one permitted generation phase.

A private driver must implement separate create-only phases: authenticate source and history; qualify all GEN candidates and train the one BP baseline; seal the full cohort; freeze schedules; build complete new graphs and actual X/H; evaluate every distinct head with the original hard decoder; perform independent exact PDI checks; aggregate without fitting. Readout changes do not feed back into representation or graph law, so verified X/H is shared across methods for a given parent/world.

The fresh stage has a fixed240 CPU-second construction allowance and180 CPU-second evaluation allowance for all five parents,2 GiB memory and one CPU/BLAS thread. Every failed graph, state-cap refusal or incomplete world remains a stage failure. Successful worlds cannot be selectively retained.

## What160 worlds can establish

Report every fit/domain mean, worst loss, losses greater than0.05, changes in decisions/occupancy/fees and the unchanged original outcome gate. Both primary Q-vs-BP contrasts in both domains form four prespecified comparisons. The design uses10,000 paired bootstrap resamples within each fixed parent and a98.75% one-sided lower bound per comparison, explicitly as an approximate sampling interval. Belief-vs-KEEP is secondary.

An interval spanning zero does not establish equal quality or noninferiority. A sample mean above1e-8 is not by itself a statistical improvement claim. This bounded screen can reveal material tail harms, but it may not resolve the small gains observed on GEN. The protocol forbids extending sample size after seeing the result. Five fixed checkpoints do not justify a training-seed population claim.

## Remaining execution gates

The active-set source and one GEN attempt must finish or be recorded as a failed arm. The masked BP wrapper, budget-stop behavior and final-gate binding need source freeze and small independent derivative/ownership controls. The old distillation schedule reconstruction must match its original172,338-byte artifact digest. Finally, all actual candidate hashes and routing rules must be sealed before entropy.

These are concrete pending implementation/verification steps. This commit supplies the prospective design and exact source contracts; it does not claim that a BP baseline or fresh confirmation has run.
