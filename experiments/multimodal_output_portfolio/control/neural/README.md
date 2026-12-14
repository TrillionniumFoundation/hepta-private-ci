# Four-output control experiments

Requirements: Python 3, PyTorch, NumPy. No downloads or network calls.
`run_neural_portfolio.py` embeds the historical kernel and is a single source
file. Read `PROTOCOL.md` before interpreting results.

The original frozen protocol has completed on a real Colab Tesla T4 through
HeptaRuntime: six runs, 28.7536 script seconds, with exact artifact hashes.
The local authoring environment itself lacks PyTorch.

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
