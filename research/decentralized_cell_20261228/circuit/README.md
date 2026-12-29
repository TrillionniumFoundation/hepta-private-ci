# Synthetic Cell circuit experiment

This is a small, fully reproducible **synthetic** experiment. It measures a typed two-stage operator workflow with noisy routing cues. It is not a public-network experiment, an HIA execution result, proof of useful work deployment, or evidence that a foundation model has been trained.

## Run

Requires Python 3 and NumPy. No data, models, accounts, or network are used.

```bash
OPENBLAS_NUM_THREADS=1 python circuit_experiment.py \
  --output results --seeds 10 --train 640 --validation 320 --test 2048
```

The recorded run used NumPy 2.3.5; `results/summary.json` records the actual runtime version and elapsed time. The elapsed time is for the entire small experiment and is **not** a hardware-performance comparison of the inference systems.

## Design and separation

Each seed generates four domains and independent random affine operators for a two-stage workflow:

1. Stage 1 consumes a four-dimensional request and produces a four-dimensional intermediate result.
2. Stage 2 consumes that intermediate and produces a two-dimensional response.

There are eight specialist Cells: one per domain and stage. Their types enforce stage 1 -> stage 2 paths. A completed specialist workflow activates two Cells. **The path topology is supplied by the experiment; only the local operators and routing are learned. No autonomous topology emergence is demonstrated.** The corresponding stage labels are visible in the synthetic teacher's training trace.

A six-dimensional noisy cue carries domain information. The true domain is not passed to inference; it is used only in the final diagnostic routing accuracy. A local ridge classifier predicts routes. Each Cell fits its local operator by ridge regression from observed intermediate/output pairs. Training traces have additive noise, while evaluation compares to the noiseless synthetic world mapping.

Every seed has separate world, training, validation and test random streams. The default has 640 training traces, 320 validation requests, and 2,048 test requests. Validation selects the fixed path, a dense-mixture temperature, and the single-Cell baseline. Test data are used only once for evaluation and final diagnostics. All reported results average ten independently generated worlds/seeds, for a total 20,480 held-out requests per method.

The vocabulary, features and synthetic task are known by construction. This experiment does not investigate learned language representations, hidden teacher reasoning, natural-language generation, or real tool side effects.

## Methods and budgets

| Method | Selection and aggregation | Activated Cells/request | Budget relationship |
|---|---|---:|---|
| learned_top2_path | Learned route selects one type-compatible two-Cell path | 2 | Same budget as sparse controls |
| random_top2_path | Uniform random choice of a complete valid path | 2 | Same sparse budget; avoids artificially invalid random graphs |
| best_fixed_top2_path | Validation chooses a single fixed specialist path | 2 | Same sparse budget |
| dense_all8_soft_mixture | Executes all four paths and mixes outputs with validated soft routing | 8 | Higher-budget quality reference |
| best_single_cell | Validation selects the best end-to-end candidate | 1 | Lower-call-count alternative |

The single-Cell baseline is selected from 16 candidates: global linear, context-linear and context-interaction models at four ridge strengths, plus four domain-specific end-to-end affine models. All ten runs selected the context-interaction family. It has 70 parameters and uses 70 MACs plus 24 feature multiplications per example. The specialist system has 120 Cell parameters and a 28-parameter router; these are different architectures, so this is a call/communication/quality comparison rather than a matched-parameter scaling result.

The dense path results on validation are shared to select the fixed path and temperature. The per-seed metadata records 2,560 validation Cell calls and 5,120 single-model validation predictions. These selection costs are not presented as zero, and are separate from per-request deployment costs.

## Recorded outcomes

Means across ten seeds:

| Method | Held-out MSE | Success rate | Cell calls | Modeled bytes |
|---|---:|---:|---:|---:|
| Learned top-2 path | 0.366582 | 0.829492 | 2 | 312 |
| Random top-2 path | 1.563074 | 0.278857 | 2 | 312 |
| Best fixed top-2 path | 1.197465 | 0.290186 | 2 | 312 |
| Best single Cell | 0.418587 | 0.257666 | 1 | 176 |
| Dense all-eight soft mixture | 0.269466 | 0.655420 | 8 | 1,248 |

Success is the **predefined**, task-unit-dependent event that per-example output RMSE is at most 0.25. MSE is the primary quality measure. The dense mixture has better MSE but worse threshold success than hard routing: averaging hypotheses reduces large squared errors while producing more small deviations from an exact specialist result. Both metrics and all seed-level observations are retained.

The paired MSE differences (learned top-2 minus control) are:

| Control | Mean difference | Seed-wise 95% t interval | Seeds with lower learned MSE |
|---|---:|---|---:|
| Random top-2 | -1.196492 | [-1.449313, -0.943671] | 10 / 10 |
| Best fixed top-2 | -0.830883 | [-1.033823, -0.627943] | 10 / 10 |
| Best single | -0.052005 | [-0.075321, -0.028688] | 9 / 10 |
| Dense all-eight | +0.097116 | [+0.065784, +0.128448] | 0 / 10 |

**The sparse learned circuit does not dominate the dense or single-Cell alternatives.** It loses MSE to dense inference in every seed, and loses to the best single in one seed. It uses 75% fewer Cell invocations and modeled network bytes than the dense reference, at a measurable quality cost. The single model has the lowest modeled network usage.

Confidence intervals are descriptive seed-wise t intervals (9 degrees of freedom). They are not simultaneous family-wise guarantees across all reported comparisons. For nondefault seed counts the script explicitly labels its normal approximation.

## Routing and transport costs

Cell calls are logical per-example invocations. NumPy batches independent requests for runtime efficiency; Python function-call counts would not represent remote calls.

The learned two-Cell path has 30 Cell MACs and 28 routing MACs, plus three route comparisons. Routing is therefore a substantial share of this small workload. Dense inference uses 120 Cell MACs plus 36 routing/mixing MACs, four exponentials, three comparisons and 15 other scalar operations. Random routing uses one random draw whose implementation cost is not modeled. Single-model feature construction is included as 24 explicit multiplications.

The modeled transport assumes a coordinator mediates every Cell request and reply, a 64-byte framing charge per message, and four bytes per scalar payload. For one path:

`4 * 64 + 4 * (request_dim + 2 * intermediate_dim + output_dim) = 312 bytes`.

These are **modeled bytes**, not measured network traffic. The model excludes TCP/TLS overhead, retransmissions, serialization time and device energy. Arithmetic uses NumPy float64; float32 transport quantization is not applied or evaluated. Real deployment needs measured payloads, p50/p95 latency, failure recovery, energy and numerical-conformance tests.

## Cell growth and redundant users

At a fixed two-Cell activation budget, nested random sets containing one, two, three and four distinct domain paths gave mean MSE 1.558800, 1.151286, 0.708667 and 0.366582 respectively. This is evidence for coverage expansion in this constructed setting, not a theorem of monotonically increasing system intelligence.

Registering one, two and four identical copies of every Cell (8, 16 and 32 Cells) produced exactly identical predictions. A deliberately naive router that evaluates all duplicate route scores used 28, 56 and 112 MACs respectively. A sensible registry can deduplicate routes and avoid that overhead, but duplicate registration itself adds no predictive capability.

Duplicating every training trace uniformly two or four times left mean-loss ridge solutions and predictions unchanged to within `3.56e-14`. The unique trace count remained 640 per seed while observed rows increased to 1,280 or 2,560. Thus extra user-count/trace-count does not imply extra statistical information. This is a controlled duplicate-data counterexample; it does not establish a real-world user scaling curve.

## Complementary Cells and greedy selection

The output contains an exact four-state example with two independent balanced bits and an XOR target. With no Cell, the best squared-loss prediction is 1/2, with loss 1/4. A Cell exposing only the first bit or only the second bit still gives conditional prediction 1/2 and zero individual gain. Together their loss is zero.

A growth rule requiring a strictly positive individual marginal gain would stall even though the pair adds utility. This is an exact synthetic expectation, not a held-out learning result. It motivates candidate circuits and joint ablations in addition to one-Cell-at-a-time reward assignment.

## Outputs and numerical checks

- `methods.csv`: all method metrics for every seed.
- `growth.csv`: distinct-skill and redundant-Cell growth observations.
- `duplicate_users.csv`: trace duplication, unique counts and prediction differences.
- `summary.json`: configuration, seed metadata, mean/interval statistics, paired comparisons, cost assumptions and complementary-Cell counterexample.

The script checks finite losses, exact execution-call budgets, identical redundant-Cell predictions, duplicate-trace numerical agreement and the analytic complementary-Cell expectation. These verify the experiment's stated invariants; they do not verify a production runtime or a deployed training network.
