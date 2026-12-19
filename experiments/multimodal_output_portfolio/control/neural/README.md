# Four-output control experiments

Requirements: Python 3, PyTorch, NumPy. No downloads or network calls.
`run_neural_portfolio.py` embeds the historical kernel and is a single source
file. Read `PROTOCOL.md` before interpreting results.

The original frozen protocol has completed on a real Colab Tesla T4 through
HeptaRuntime: six runs, 28.7536 script seconds, with exact artifact hashes.
The local authoring environment itself lacks PyTorch.

The separate matched causal correction has also completed on T4 with all six
frozen-generator refits and its full archive verified. Its matched primary
comparison did not show a positive gain; see the observed correction below.

Structural smoke (not a substantive result):

```sh
python run_neural_portfolio.py --output smoke --request-id neural-portfolio-smoke-v1 --device cuda --seeds 11 --steps 6 --critic-steps 12 --train 64 --val 16 --test 16 --max-seconds 90
```

Predeclared three-seed mechanism run:

```sh
python run_neural_portfolio.py --output results --request-id neural-portfolio-three-seed-v1 --device cuda --max-seconds 540
```

The observed original full run took 28.7536 script seconds on a Tesla T4.
This small-workload measurement is not a general training-speed claim.
The cloud allocation should allow 600 seconds including setup and artifacts.
Use `--device cpu` for a disclosed CPU run. `--device cuda` fails explicitly
when CUDA is unavailable. The script records CUDA availability, actual device
name and PyTorch version. Incomplete runs exit 4 and preserve partial results.

Outputs: `result.json`; `checkpoint_{11,23,37}_{hepta,ordinary}.pt`;
`samples_{11,23,37}_{hepta,ordinary}.pt`; `artifact-manifest.json`.
Expected total size is below a few MB. Sample tensors contain the network's
direct predictions for all four modalities; synthetic targets are separate.

Generator weights are fixed across every controller comparison in a mode/seed.
Test/OOD labels only score frozen policy traces or the separately labeled offline
oracle. Controller training, counterfactual label construction and validation
selection overhead are all retained. Negative outcomes remain in the report.

Interpretation: supervised synthetic neural reconstruction plus a risk-neutral
terminal-utility controller. This does not implement recursive NDU, entropic
trajectory risk, general FBSDE training or a foundation model. OOD has four
unseen clean factor combinations with repeated noisy inputs; latency samples
are three repetitions of one request, not p95. See the interpretation audit in
`PROTOCOL.md` before reporting results.

The two-step critic teacher is target-informed oracle-label distillation. Taking
the maximum of per-target future utilities before regression can be optimistic
under partial observation; it is not generally Bayes-consistent deployable Q.
This distinction does not imply test-label leakage. The frozen execution and
its negative or positive outcomes must retain this interpretation.

## Observed original result

- [Review, including negative results](ORIGINAL_RESULTS_REVIEW.md)
- [Full machine-readable result](results/original/result.json)
- [Provider receipt](results/original/cloud_receipt.json)
- [Original artifact manifest](results/original/artifact-manifest.json)
- [Descriptive paired seed summary](results/original_summary.json)
- [Independent trace and cost checks](results/original_independent_analysis.json)

All six checkpoints and six sample files are beside the original result.
Every IID feedback trace immediately stopped; it retained the baseline quality
but paid an extra critic call. No original feedback-over-fixed or stable
Hepta-specific advantage is established.

## Matched causal correction

[PROTOCOL_CAUSAL.md](PROTOCOL_CAUSAL.md) predeclares the separate correction.
[refit_causal_controller.py](refit_causal_controller.py) verifies and reuses the
original generators. A terminal critic is frozen before root targets are built
on independent training noise. The primary comparison has identical root
initialization, batches, capacity and optimization steps; only future action
selection for root labels differs. The original single critic is secondary.

[validate_hia_decisions.py](validate_hia_decisions.py) accepts the complete
corrected result and checks logged scores and dispatch through the frozen native
HIA image. It does not establish learned-value optimality or a replacement
policy rollout. [summarize_results.py](summarize_results.py) reports paired seed
effects without treating noisy case repetitions as independent semantic tasks.

## Observed matched causal correction

Six refits completed on a real Colab Tesla T4 in **24.574041076 script seconds**,
using unchanged generator weights and frozen source 3dd126ff…. All **19 manifest
members** were verified by size and SHA-256: the full result, six controller
checkpoints, six samples and six previews. The provider receipt confirms success,
collection and resource release. This was controller refitting, not another
round of generator training.

The following paired three-seed means use new IID/OOD noise 505/606. Absolute
means should not be compared to the original 303/404 splits as a method effect.
Net utility includes executed dense MAC charges.

| Core / split | Fixed | Matched privileged | Causal | Causal−privileged | Causal−fixed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hepta / IID | 0.60716802 | 0.60635984 | 0.60634563 | −0.00001421 | −0.00082239 |
| Ordinary / IID | 0.60664364 | 0.60589975 | 0.60589975 | 0 | −0.00074389 |
| Hepta / OOD | 0.51490273 | 0.51598612 | 0.51598612 | 0 | +0.00108339 |
| Ordinary / OOD | 0.51333014 | 0.51534003 | 0.51532696 | −0.00001307 | +0.00199682 |

The matched primary contrast has no positive gain: only four of 768 request
traces differ, and all four have lower causal net utility. Against fixed, all
three IID seeds are negative for both cores; the positive OOD means come only
from seed 23. Causal stops immediately in 712/768 requests. Correcting the
privileged-label semantics therefore did not establish a matched performance
gain or a Hepta-specific advantage in this finite setting.

The independent **4,608-request ledger audit** found no budget, trace/MAC,
forward-hook or net-utility inconsistencies. A separate **397-decision real
native HIA replay** found no quantized-action mismatches or changes from recorded
float actions. The former checks dense MAC accounting; the latter checks
recorded-score dispatch. Neither establishes accurate learned Q, general
optimality, full hardware cost, latency improvement or a replacement-policy
rollout. The 60 IID / four OOD clean-factor support and risk-neutral objective
remain unchanged.

- [Independent result review](CAUSAL_RESULTS_REVIEW_ZH.md)
- [Complete result](results/causal/result.json) and [paired summary](results/causal_summary.json)
- [Provider receipt and release confirmation](results/causal/cloud_receipt.json)
- [Archive integrity](results/causal/integrity.json) and [19-member manifest](results/causal/artifact-manifest.json)
- [Stored preview: seed 11, Hepta](results/causal/preview_11_hepta.json); the other five previews and all checkpoints/samples are in the same archive directory
- [Independent ledger analysis](results/causal_independent_analysis.json) and [native replay receipt](results/causal_hia_replay.json)

## Completed anchored residual follow-up

[PROTOCOL_RESIDUAL.md](PROTOCOL_RESIDUAL.md) and
[run_residual_refinement.py](run_residual_refinement.py) define the separate
anchored residual and latest-state versus initial-state exchange experiment.
Frozen executable SHA-256:
ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e.
All 12 runs completed on a Colab Tesla T4 in **72.622661181 script seconds**:
3,072 adapter optimizer steps and 2,880 critic optimizer steps. All 37 manifest
members were verified and the owned runtime was released. The source and
protocol stayed frozen; the initial generator remained unchanged, absolute
compute price remained .01/18336, and all arms were retained.

The refiner screen passed. Every selected fixed path beat immediate STOP on
the independent development gate, by +0.000720918 to +0.002378464 in mean net
utility. All selected fixed paths refine text once (seed11) or twice
(seeds23/37); they do not establish deployment-time cross-modal exchange gains.

| Core / arm | Fixed−STOP | Causal−STOP | Causal−fixed | Positive causal−fixed seeds |
| --- | ---: | ---: | ---: | ---: |
| Hepta / latest | +0.00142070 | +0.00038189 | −0.00103881 | 0/3 |
| Hepta / initial_only | +0.00142747 | +0.00040164 | −0.00102584 | 0/3 |
| Ordinary / latest | +0.00146524 | +0.00089544 | −0.00056980 | 1/3 |
| Ordinary / initial_only | +0.00147124 | +0.00083111 | −0.00064013 | 1/3 |

All four controller groups failed the predeclared strong-fixed gate. The
program returned `controller_gate_failed_test_not_opened`: **sealed test and
OOD sets were not created or evaluated**. These are development results, not
sealed-test performance or evidence that every adaptive controller must fail.

Ordinary causal latest−initial_only is positive in all three seeds, with mean
+0.000064333, mainly because it spends fewer MACs; mean quality is slightly
lower. Hepta has mean −0.000019749, with two negative seeds. Preserve this small
ordinary-core signal without calling it a proven semantic or structural gain.
Per-action forward MACs match between arms, but latest requires 14,155,776 more
adapter backward dense contractions per 256-step fit. Equal matrix shapes and
optimizer steps do not mean equal total training cost.

The independent audit checks 12,288 strategy requests and 1,080 dense ledger
identities without inconsistency, including selection/ties, both gates, paired
metadata and preview utilities. Raw critic scores were not retained in this
runner, so it does not support the independent argmax replay performed for the
earlier causal experiment.

- [Independent residual review](RESIDUAL_RESULTS_REVIEW_ZH.md)
- [Complete result](results/residual/result.json) and [independent analysis](results/residual_independent_analysis.json)
- [Provider receipt](results/residual/cloud_receipt.json), [manifest](results/residual/artifact-manifest.json) and [integrity](results/residual/integrity.json)
- [Reproducible read-only analyzer](analyze_residual_results.py)

Separately, the [HIA query guard](../hia/QUERY_GUARD_ZH.md) has a scoped
independent native model proof and a [fixed-trace short-circuit analysis](QUERY_SHORTCIRCUIT_REVIEW_ZH.md).
That analysis does not modify any of the frozen neural runners.

See [ARCHITECTURE_ZH.md](../ARCHITECTURE_ZH.md) for full state, joint latents,
paid controller queries, outer training and the remaining acceptance gates.
The [nine exact algebra/finite-model witnesses](../results/semantics_v3.json)
provide separate mathematical evidence; they are not neural trials or a proof
of general generative optimality.
