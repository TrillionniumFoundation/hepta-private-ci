# Fixed fit53 edits on 64 newly sampled schedules: retained negative result

**The previously qualified combined Q/B weight edit fails this 32-IID + 32-OOD schedule evaluation.** Its mean gain versus the recovered original trained model is −0.190416281 IID and −0.101013305 OOD. It has strictly negative root gains on 25/32 and 19/32 schedules, and 2,531 and 2,687 strictly negative counterfactual State values. The matched Q-FISTA solution also has negative sample mean gains. The original simultaneous population confidence intervals are wide and include zero, so neither a positive benefit nor a negative population effect is statistically certified. The observed negative states nevertheless disprove universal preservation on this finite sample.

This package preserves the single existing execution, all fixed candidates and negative results, the original seal and actual job chain, independent checks, explicit audit failures and their correction, and subsequent read-only failure decomposition. It makes **no new fit, candidate selection, model forward, schedule draw, live deployment or pointer change**.

## Evidence status and provenance

The recovered original design seal is `f0ab5569…50f257`, dated 2026-12-04 22:04:22.614103 UTC. The execution freeze `6ba9e14b…334ac` is dated 22:06:50.335664 UTC. A single retained draw then precedes the 22:07:21.728778–22:08:13.301885 native evaluation. These times and hashes were checked against actual durable h requests, terminal receipts, 11 original sealed files, 20 fixed inputs, the reader binary and its 21-source manifest. The original execution's initiating actor remains **unattributed**; the entropy log is internally consistent but is not an externally authenticated entropy attestation.

A later resource-review successor was prepared before this existing run was discovered. It was **not** used to draw or evaluate anything. Its attempted staging stopped with `FileExistsError` before modifying the existing task. It cannot be substituted for the actual original preregistration. The old text and later corrections are preserved in `unused_successor/` and explained in [PROVENANCE_AND_FAILURES.md](PROVENANCE_AND_FAILURES.md). No second draw was made.

The compact, independently rehashed evidence supports an auditable fixed-candidate evaluation with an internally verified prospective order. It does not establish an independently witnessed blind trial or the identity of the person/agent who initiated sampling. All following claims retain this limitation.

## Fixed model pool and baseline identity

The eight models were already fixed before the retained draw. `original_source/INPUT_BINDING.json` contains their complete hashes and source locations; no combination was constructed after observing the 64 schedules.

| Model label | Meaning | SHA-256 prefix |
|---|---|---|
| `trained_q_trained_b` | Recovered original fit53 trained checkpoint | `608e4f54ebf8` |
| `trained_q_compiled_b` | Original trained Q, fixed 12-word Belief edit | `3d417f6c949b` |
| `derived_q_trained_b` | Historical 147-Q-word ridge-derived baseline | `d64fe724e54a` |
| `derived_q_compiled_b` | Historical derived Q, fixed LP Belief edit | `be7bdcc10f14` |
| `compiled_q_trained_b` | Fixed compiled Q with original trained Belief | `6bf7c6bc42da` |
| `compiled_q_compiled_b` | Fixed compiled Q and Belief; 159 changed words versus trained | `1ef287f2a0bb` |
| `derived_q_gradient_b` | Previously fixed matched-information B-FISTA solution | `a092c848989f` |
| `gradient_q_compiled_b` | Previously fixed matched-information Q-FISTA solution | `a1a40894a3f6` |

The original trained model is **608e**, not d64. The historical d64 baseline is an explicitly traced supervised masked-ridge Q edit. All eight retain identical encoder and non-network fields. Their full private checkpoint JSON bytes remain pinned in the existing ROG task; this publication includes identities, not another copy of every checkpoint.

The earlier Belief qualification is [PR #8007](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8007), corrected to distinguish the derived baseline. The Q compiler, gradient comparison, original-trained anchor and historical lineage are [PR #8010](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8010). The gradient comparisons match finite action-feasibility information, initialization and budgets; LP minimizes an L1 secondary objective, whereas FISTA minimizes squared hinge violation. Their old-domain equality is not a claim that every optimization objective is identical.

## What was evaluated

Exactly 32 IID and 32 OOD public schedules were sampled, with no expansion, quality filtering or replacement. Each of 32 fixed two-world batches was evaluated under all eight models: 256 native calls, 512 model/world cases, 29,267 enumerated States per model and 234,136 actual native policy rows. All calls and all schedules completed. Model rejection was a retained result, not a reason to omit a schedule.

The source-pinned Rust reader uses independent historical physical CTMC transition tables, **exactly row-normalized**, with the original TRAIN-fitted decoder matrix C as a fixed reference. Each policy separately encodes its own checkpoint belief. The environment is therefore held fixed while candidates are compared. This is a corrected hybrid synthetic reference; it is not a bit-for-bit recreation of the old unnormalized training Oracle, a population decoder truth, an independently authenticated market law, or general first-passage/Reset dynamics.

The decoder C is fitted from 64 balanced original TRAIN packets with Jeffreys smoothing, yielding F64 words nearest 65/66 and 1/66. The environment packet is `776d8403…cb6b7`; the underlying transition NPZ is `3a62c482…28f0`. The archived original generator, sampler, protocol and decoder source specify their provenance. Policy value is fixed-deadline sign payoff minus represented read/repair/latency fees, with research edit fee zero. These are not clipped Q32 NDU, independently calibrated economic costs, live P&L or production acceptance.

### Sampling and statistical target

The sampler uses fixed-support mixed-radix rank decoding, 256-bit OS entropy and integer rejection before modulo reduction. It reproduces the original public marginal distribution, not the original PCG interleaving trajectory. Semantic hashes use 13 public fields and exclude the world id. It rejects a fixed union of 17,076 known schedule hashes and duplicate ranks in the current domain, giving uniform sampling without replacement over the remaining domain. All 64 draws were accepted without a rejection in this realized run.

The IID support has `3 * 48^6 = 36,691,771,392` schedules; OOD has `3 * 72^6 = 417,942,208,512`. A documented 512 older schedules are unavailable, so complete historical non-overlap cannot be established. Under independent uniform entropy, injective semantic rank decoding, absent relevant SHA collisions, and a fixed lost set of at most 512 schedules, the prespecified union bound is approximately 4.8573e−7. Unknown additional history is not covered.

There are 18 fixed paired contrasts: seven nonbaseline models versus trained and two matched gradient-versus-LP contrasts in each domain. The original conservative finite-population 95% simultaneous intervals use without-replacement Hoeffding and Bonferroni, exact Fraction arithmetic and outward value endpoints. The target is the mean over the domain **after the fixed known exclusions**, not automatically the full original support. See [original_source/PLAN.md](original_source/PLAN.md), [fixed_statistics.py](original_source/fixed_statistics.py), and Bardenet–Maillard, *Bernoulli* 21(3), 2015, Proposition 1.2, [doi:10.3150/14-BEJ605](https://doi.org/10.3150/14-BEJ605).

The exact-F64 fee proof gives safe charge caps 0.616 IID and 1.201 OOD. These were fixed before the retained entropy and were not tightened from empirical outcomes. For paired gain range `[-D,D]`, `D = 2 + fee_cap`, the half-width is `2*D*(165359457/500000000)`. The rational factor is an outward bound for `sqrt(7/64)`, and a positive exponential-series proof establishes `log(720) < 7`. The certified fee and interval sources are in `qualified_support/`.

## Results

All means below are versus the recovered original trained checkpoint. Negative-State counts use the independent 100-digit directed arithmetic; original native counts and unresolved counts remain separately retained in `evidence/RESULTS.json` and `evidence/SUMMARY.json`.

| Fixed model | IID mean gain | OOD mean gain | IID negative States / 14,886 | OOD negative States / 14,381 |
|---|---:|---:|---:|---:|
| Trained Q + compiled B | +0.002141763 | +0.026794126 | 1,157 | 619 |
| Derived Q + trained B | +0.019642344 | +0.020844840 | 504 | 161 |
| Derived Q + compiled B | −0.002882684 | +0.040811153 | 1,257 | 565 |
| Compiled Q + trained B | −0.187997672 | −0.103087764 | 2,016 | 2,419 |
| **Compiled Q + compiled B** | **−0.190416281** | **−0.101013305** | **2,531** | **2,687** |
| Derived Q + gradient B | +0.013024299 | +0.034974802 | 907 | 348 |
| Gradient Q + compiled B | −0.175384921 | −0.046052527 | 2,304 | 1,851 |

Combined LP has 25/32 IID and 19/32 OOD definitely negative roots. Its simultaneous intervals are IID **[−1.9207376390, 1.5399050771]** and OOD **[−2.2182757920, 2.0162491829]**. The primary positive-mean gate fails. The original native full-State gate passes on 0 IID and 2 OOD worlds for combined LP. These two OOD successes do not offset the failing worlds or certify a population benefit.

The fixed Q-FISTA candidate improves over fixed Q-LP by +0.015031360 IID and +0.054960777 OOD, while both remain negative versus trained. B-FISTA minus B-LP is +0.015906983 IID and −0.005836351 OOD. No new winner is selected from these results. All models and all 18 comparisons remain in the report.

The already saved coupled-delta computation resolves the root signs left unresolved by subtracting separate value bands, including exact zero cases. That is an additional arithmetic diagnostic; it does not rewrite the frozen original statistics and does not remove unresolved counterfactual States. Independent combined-LP State counts retain 15 unresolved IID States and none OOD; the native implementation retained 17 IID unresolved.

## Why the benefit did not carry over

The read-only action/depth analysis and the independently authored visitation analysis expose two different stopping-policy shifts. They use the existing traces, not additional model calls or refitting.

On IID, combined LP changes 13 roots from WAIT to READ; 12 are negative and their mean gain is −0.322434892. Even among 14 unchanged WAIT roots, 9 are negative, so the issue extends into later policy decisions. On OOD, all four CALL-to-WAIT roots and all three PUT-to-READ roots are negative; six of seven PUT-to-WAIT roots are negative. The full fixed State/action/style tables are retained in [state_diagnostic/REPORT.md](state_diagnostic/REPORT.md) and its exact compressed result. These State aggregates use uniform enumeration, not policy visitation probabilities.

The separate root-visitation decomposition expresses value as expected terminal signed reward minus expected cumulative fees. On IID, combined LP reduces terminal reward by approximately **0.217147**, while saving **0.026731** in fees; its expected CALL/PUT submission tick shifts from **5.390 to 3.079**. On OOD, terminal reward falls by approximately **0.015079** and fees increase by **0.085934**; the submission tick shifts from **1.458 to 3.139**. “Earlier stopping” here means earlier CALL/PUT submission; actual STOP probability is zero. Q-FISTA's improvement over Q-LP comes from greater fee savings despite lower terminal reward. Exact interval definitions, all 512 decompositions and limitations are in [occupancy_diagnostic/THEOREM.md](occupancy_diagnostic/THEOREM.md), [REPORT.zh.md](occupancy_diagnostic/REPORT.zh.md) and the compressed full result.

The same combined Q/B candidate had passed the old two-world evaluation under this same independent reference law, with old gains approximately +0.1277451214 and +0.5245301361. Thus the new failure cannot be explained solely by switching from checkpoint-stored law to the independent reference. Finite old-world action feasibility, exact parameter budgets, nearly minimal L1 edits and converged old-domain hinge loss do not imply unseen-schedule preservation. Training-domain constraint coverage, belief/continuation interactions and the choice of edit objective remain substantive blockers. This exposed 64-world set is now diagnostic data and cannot later be presented as untouched test data after repair selection.

## Validation and cost

| Step | Actual result | Scope |
|---|---|---|
| Original reader evaluation | Complete, 51.5731 s wall; 28.8573 s parent CPU + 14.5616 s child CPU | 256 calls, 512 model/worlds, all negative outcomes retained |
| Full retained-evidence readback | PASS, 27.0005 s wall / 25.1863 s CPU | 1,129 files / 797,155,346 bytes hashed; all 256 request-response identities; all 64 independent DP detail replays; all 18 statistics |
| Independent compact arithmetic v1 | FAIL, retained | Overstrong enclosure assertion omitted declared Decimal100 outward subtraction |
| Independent compact arithmetic v2 | PASS, 19,580 checks / 0.1953 s | Independent integer/Fraction implementation; all 512 summaries, 576 paired differences, 18 CIs and state counts |
| State/action/style diagnostic | PASS, 11.3265 s | All 234,136 rows; 1,772 State groups and 317 root groups |
| Independent occupancy diagnostic | PASS, 4,620,245 checks / 6.6887 s | 256 retained responses; 512 reward/fee/visitation decompositions |

The full readback reuses the frozen independent verifier to verify retained raw evidence; it is not counted as another independently authored algorithm. The separate compact audit does not import producer code. Its v1 failure was caused by 24 saved outward bands extending at most **9e−101** beyond an unrounded exact difference. V2 implements the already declared 100-digit directed quantization exactly, preserves v1 and changes no data or efficacy result.

Compute was on the existing ROG CPU fallback. Existing Colab allocation remained unknown and the same-key Kaggle read-only reconciliation returned HTTP403. No new provider submission, allocation key or cancellation was used to evade that uncertain state. The original runner's `cpu_seconds` field limited parent CPU, not aggregate parent-plus-child CPU; its 3 GiB evidence stop was a soft precheck with incomplete stderr/final reserve. The observed resource use is recorded above. Later resource corrections are in the explicitly unexecuted successor and are not retroactively claimed as enforced.

## Files and reproduction boundaries

- `original_source/`: exact recovered source, design seal and real execution freeze. These scripts include effectful sampling/evaluation entry points; **do not rerun them to replace the existing experiment**.
- `evidence/`: all 64 public schedules, retained entropy, complete summaries and contrasts, and the full 1,129-file raw manifest.
- `provenance/`: authoritative existing job chain; no invented initiator attribution.
- `reference_inputs/`, `reader_source/`, `qualified_support/`: original sampler/protocol/law, semantic history exclusions, fixed environment reference and actual pinned reader source/qualification. The original 21-file layout is preserved under `reader_source/`.
- `full_readback/`, `independent_aggregate_v1/`, `independent_aggregate_v2/`: complete audit sources and both success/failure evidence.
- `state_diagnostic/`, `occupancy_diagnostic/`: frozen post-hoc diagnostic plans, sources, full results and receipts.
- `unused_successor/`: later corrected resource proposal, original provenance observations and explicit non-execution record.
- `EXTERNAL_RETAINED_EVIDENCE.json`: private checkpoint/raw evidence and binary locations and pins. The original 797 MB raw collection remains on ROG; it is not duplicated in Git.

Run only `python3 verify_bundle.py` for a portable, read-only verification of this publication's bytes and sealed identities. It does not invoke a model, sampler, optimizer, service or network. Large diagnostic results and the known-hash list are stored with deterministic gzip; `COMPRESSED_CONTENTS.json` records their exact original byte counts and SHA-256 values. `MANIFEST.json` binds every other published file by SHA-256 and Git blob SHA-1.

All source/receipt qualification claims are limited to the identified files and existing synthetic graphs. This publication changes no Runtime production implementation and makes no claim that native worker admission, live rollback, economic utility or generalization blockers are all closed.
