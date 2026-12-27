# Decentralized Cell learning: reproducible integration evidence

## Continued execution and research

- [Second-round audit, derivations, execution results and remaining blockers (Chinese)](ROUND2_PROGRESS.zh-CN.md).
- [Observed agent trajectories, four editing methods and actual subsequent tool use](round2_trajectory/README.md).
- [Physical conditional native execution and four preserved Circuit studies](round2_circuit/README.md).

The sections below retain the first-round protocol and results. Later studies have
their own frozen sources, data, failures and execution identities; they do not
retroactively replace the first-round observations.

## Delivery map

- [Overall source audit, theory and open blockers (Chinese)](AUDIT_AND_DESIGN.zh-CN.md).
- [Latest Cell-system, HIA and temporal-credit review (Chinese)](latest_cell_system_review.md).
- [Actual four-host statistical readback](results/remote/verification.json) and its [reproduction driver](remote_shards.py).
- [Residual Circuit results](CIRCUIT_RESULTS.md) and [shared-query batch results](BATCH_RESULTS.md).
- [Clustered online RLS replay and final native candidates (Chinese)](ONLINE_RESULTS.md), with the [predeclared protocol](ONLINE_PROTOCOL.md).
- [Actual ridge candidate through the existing artifact owner and FinalUse fence (Chinese)](owner_integration/RESULTS.md), including the retained first-run failure and all 16 zero-entry rejection cases.
- [Result figure, PNG](figures/cell_learning_results.png) and [exportable SVG](figures/cell_learning_results.svg).
- [First native build/test evidence](native_validation/README.md) and [batch build/test evidence](native_batch_validation/README.md).
- [HCSN matched-optimizer derivative comparisons](hcsn_comparison/README.md).
- [Exact executed-source archives and restoration provenance](execution_sources/README.md).

This directory connects the repository's existing public MASSIVE task fixtures to
the current exact `HeadStatisticsV1` contract and native ridge-to-`CellHeadV1`
compiler. It keeps the full 60-intent task and shared frozen features. Centralized
ridge, exact merged ridge, GD and Adam fit an identical linear objective; local
parameter averaging is an explicitly different negative control. It does not
collect real users or rerun teachers.

The independent reference experiment and all eight native qualification calls
have run successfully. `results/results.json` records the executed qualification;
future `not_run` or `failed` statuses must not be treated as passes.
The broader repository audit and the separately executed remote-host experiment
are owned by the accompanying audit report and `remote_shards.py`.

The exact executed Circuit and batch runner sources are retained as gzip files
under `execution_sources/`. Publication removes only their final empty line;
[execution_source_provenance.json](execution_source_provenance.json) records both
hashes. Every executed statement and result is unchanged. Recorded run hashes
identify the retained executed bytes, rather than the later whitespace cleanup.
The earlier reference runner/notes and failed Circuit runner were also restored
at delivery from their explicitly recorded modifications. Their bytes match all
three original execution hashes; the archive labels this later restoration and
retains the exact restoration patches. Original results were not rewritten.

The initial single-head CLI is preserved in Git commit
`fbcdb5b11aebb4cbf6a638e5da800acd35411251`; the shared-query native implementation is
in `d1de025ead20a9985b4a641c9118af728ee66b64`. Use the corresponding validation
manifest and compiler/toolchain receipts when reproducing either measured binary.
The earlier reference runner, its protocol notes, and the failed Circuit runner
are also archived. [Historical source restoration](execution_sources/README.md)
documents the exact known edits reversed and the matches to all three original
execution hashes; original results and their recorded hashes are unchanged.

## What is being tested

The pinned source is commit
`e828ef331cb7d99a1d19146be0e1f9329294f345`, directory
`research/cell_routing_20261226`. Those earlier investigations already contain
public teacher captures, routing ablations and direct-vs-gradient comparisons.
Their results are historical evidence; the runs in this directory are new
qualification of the current native path.

`prepare_fixture.py` verifies 36 original Git blobs and their SHA256 hashes,
reconstructs all three cached, center-calibrated teacher decision streams and
checks their original prediction digests. It admits an original training request
once when at least one cached teacher selected its benchmark-correct intent.
Benchmark labels therefore act as an offline validator. This is not evidence of
fresh verified user outcomes, task execution or permission to collect traces.

The resulting fixture contains 3,504 language instances, 60 intents and 63 frozen
features. There are 114 admitted training demonstrations. Language-based shards
contain 37, 25, 25 and 27 demonstrations. The public test panel contains 2,320
instances; two previously identified exact train/test text duplicates are excluded,
leaving 2,318. Translations of a source request are correlated observations.

The four primary optimizers fit this same objective:

```text
sum_i ||y_i - W [phi_i; 1]||² + 4 ||W||²
```

Features are original signed int8 values divided by 31 and quantized to Q24.
Targets are one-hot benchmark intents, sample weights are one, and the prior is
zero. Bias is regularized. The four native heads expose 16, 16, 16 and 12 action
rows. Their shared input, samples, regularizer and score units make concatenation
equivalent to this separable 60-output objective. This is a specified composition
of four readouts, not evidence that a learned neural circuit self-organized.

The unmodified `PROTOCOL.md` specifies the primary experiment. The later
`PROTOCOL_NOTES.md` records clarified stopping costs and supplemental timings
before those added timing repetitions were executed.

## New reference results

The primary quality results agree across the executed reference and native runs;
the explicitly labeled secondary control was added for the later qualification.
Per-intent, per-domain and per-language counts remain in the JSON records.

| Method | Test correct / instances | Accuracy | Difference from pooled optimum |
| --- | ---: | ---: | --- |
| Centralized ridge | 530 / 2,318 | 22.8645% | Reference |
| Exact non-IID moment merge + ridge | 530 / 2,318 | 22.8645% | Q48 moments identical; coefficients identical |
| Tuned full-batch GD | 530 / 2,318 | 22.8645% | Same objective to the declared tolerance |
| Tuned Adam | 530 / 2,318 | 22.8645% | Same objective to the declared tolerance |
| Uniform mean of local ridge heads | 425 / 2,318 | 18.3348% | Sum-objective gap 18.6228 |
| Sample-count-weighted mean of local heads | 425 / 2,318 | 18.3348% | Sum-objective gap 18.1899 |
| Weighted local mean with correctly divided prior, secondary control | 413 / 2,318 | 17.8171% | Sum-objective gap 15.7153 |

This is evidence for exact sufficient-statistic aggregation under a common fixed
representation and objective. Parameter averaging generally solves a different
problem. It is not a theorem that exact aggregation beats averaging on every
possible test set, or that this modest readout is a useful general agent.

The secondary control assigns each shard regularization `4*n_j/n`. Its local
objectives sum to the declared global objective, yet averaging their fitted
parameters still differs from minimizing their sum. This removes repeated full
regularization as the sole explanation for the original averaging failure. It
was specified after the primary reference runs and is labeled as a follow-up.

The pooled readout gets 235/926 (25.3780%) on test instances in training languages
and 295/1,392 (21.1925%) in the other six languages. Removing email and transport
demonstrations leaves 96 training examples and yields **0/320** on those withheld
semantic domains. Unseen action rows receive no positive target signal.

Independently shuffling each head's query-to-message correspondence gives 34, 37,
28, 40 and 29 correct test decisions under seeds 7, 19, 41, 73 and 101, versus 530
with aligned messages. This verifies that the observed composition depends on
correct correspondence. It does not measure learned routing, communication latency
or a self-organized circuit.

The explicitly synthetic algebra controls also execute: a constant representation
loses the target feature and gives MSE 1; retaining that feature reduces MSE to
0.000236686 under the same regularization. Conflicting teachers without observable
task identity cannot be converted into an oracle by averaging. Adding the same
prior once per shard and averaging local solutions both change the global optimum.

## Timing and its boundary

`results/reference/results.json` contains seven interleaved repetitions after a
warm-up, all optimizer configurations and all measured phase durations. These
are the medians of that particular run, in milliseconds:

| Method | From cached normal equations | Fit again from the saved fixture |
| --- | ---: | ---: |
| Centralized ridge | 0.230 | 49.872 |
| Non-IID exact merge + ridge | 2.094 | 47.430 |
| Tuned GD | 28.835 | 65.421 |
| Tuned Adam | 27.175 | 77.237 |

The later native qualification run repeats the same timing protocol and obtains
105.006, 107.797, 152.092 and 139.059 ms, respectively, for fitting from the fixture.
Both complete runs remain available. The substantial host timing variation is
part of the record, not a reason to discard the slower run.

The second boundary includes reading/checksumming the saved observations,
loading, quantizing training features, constructing integer moments and solving.
The configured methods and reference stopping oracle were selected beforehand
using the training objective. It excludes teacher/encoder execution, held-out
validation, hyperparameter search and networking. Python integer aggregation is
an independent correctness reference, not a production-speed implementation.

GD reaches the fixed normalized objective-gap threshold of 1e-10 after 436 updates
at the selected spectral step size; Adam takes 233 updates at learning rate 0.03.
All configurations are retained, including Adam at 0.1, which fails that threshold
after 5,000 updates. The exact reference optimum is a benchmark stopping oracle;
each gap check is timed. This is an optimization benchmark on a small frozen
linear problem, not a test of end-to-end backpropagation through a foundation model.

Timing varies on this shared host. No CPU affinity isolation is claimed. Kernel
ratios are not extrapolated to training systems: after counting the measured input
and statistics work, the central fit is only about 1.31 times faster than GD and
1.55 times faster than Adam in this run. The earlier source investigation reports
a matched cached online-gradient/direct comparison close to parity; this new
batch normal-equation experiment does not replace that different historical result.

Native receipts separately record binary SHA256, request hash/bytes, JSON building
and parsing, subprocess wall time, exact aggregation, solve/compile, and all 3,504
query evaluations for each head. That subprocess uses a supplied-feature driver,
not a fresh encoder forward. Four heads currently repeat their input aggregation;
the measurement counts that work. JSON byte counts are local transport evidence,
not network bandwidth measurements. Build time belongs to the build receipt.

The eight native calls all pass. The release executable has SHA256
`9848d0faaa660adf49aefbe072d62326e0f15087ba5f14bb875f268436be3890`.
Centralized and sharded Q24 weights and query scores are bitwise identical. The
largest f64 coefficient difference against NumPy is 2.3593e-16, the largest scaled
normal-equation residual is 4.8573e-17, and the largest observed query-score
quantization error is 3.1075e-7, below the reported feature-box bound 1.5110e-5.
Independent integer evaluation agrees on every score. Across all 3,504 rows,
concatenated native and f64 readouts select the same action; test accuracy remains
530/2,318.

Measured native costs below sum the four heads in each layout, in milliseconds:

| Measured phase | Centralized | Four non-IID shards |
| --- | ---: | ---: |
| Native exact aggregation | 8.006 | 20.855 |
| Native solve and Q24 compile | 1.113 | 5.110 |
| Native supplied-feature queries | 194.501 | 204.203 |
| Local subprocess wall time, including queries | 391.559 | 414.377 |
| Python JSON request construction | 320.687 | 305.513 |
| Python JSON reply parsing | 54.561 | 61.650 |

The subprocess wall time includes the three native phases; they must not be
added to it again. Each layout's requests total about 7.629 MB and replies about
1.304 MB. The requests include all query features repeatedly supplied to the four
heads; those bytes are not a training-only communication cost. Full per-call
receipts and every output are retained in `results/native/`.

The integration template's value and uncertainty rows are zero and remain
unchanged by action fitting. They are test placeholders, not learned or calibrated
confidence estimates. A candidate passing these numerical checks is not thereby
qualified for publication, safety decisions, settlement or useful-work rewards.

## Reproduce

Python 3 and NumPy suffice for the reference experiment. The recorded environment
uses Python 3.12.16 and NumPy 2.3.5. The runner pins one BLAS thread before importing
NumPy and checks the committed fixture digest.

```bash
python3 -B research/decentralized_cell_learning/run_experiment.py
```

Build the example with the repository toolchain, then supply its actual path:

```bash
cd codex-rs
cargo build --release -p codex-hepta-neuron --example head_ridge_fit
cd ..
python3 -B research/decentralized_cell_learning/run_experiment.py \
  --native codex-rs/target/release/examples/head_ridge_fit
```

An overridden Cargo target directory changes the binary path. Each run writes
`results/results.json`; choose `--output /path/to/run` to preserve an independent
receipt. Eight native calls qualify centralized and non-IID layouts for all four
heads. The runner requires f64 parameter agreement within 1e-8, identical Q24
weights/scores across layouts, exact agreement with an independent integer score
evaluation, and observed errors within the stated quantization bound. Nonzero
exits and failed qualifications remain visible; no coefficients or outputs are
clamped to make a run pass.

The checked-in fixture is sufficient to rerun. To regenerate it from the pinned
source checkout instead:

```bash
python3 -B research/decentralized_cell_learning/prepare_fixture.py \
  /path/to/pinned-checkout/research/cell_routing_20261226
```

`fixture_provenance.json` supplies the required original file hashes when that
directory has no acquisition receipt. Only the 36 manifest-listed source files
are read. Historical teacher timing profiles in the manifest are explicitly
marked as measurements that were not reexecuted here.

MASSIVE source attribution: Amazon.com, Inc. or affiliates, CC BY 4.0,
<https://github.com/alexa/massive>. The packaged fixture contains derived features,
public task IDs and labels, cached teacher decisions and support masks; it contains
no new user trajectories. The panel is historically reused and must not be
presented as a new hidden evaluation or proof-of-useful-work payout challenge.

## Scoped follow-up experiments

`CIRCUIT_PROTOCOL.md`, `circuit_growth.py` and `CIRCUIT_RESULTS.md` implement and
report one small development-selected nonlinear residual circuit. Its modest
accuracy changes, message costs and unfavorable MSE result are retained.
`BATCH_PROTOCOL.md` and `batch_comparison.py` qualify shared-query transport
against the original single-head interface, including a parallel-process baseline.
These follow-ups preserve the primary observations and native receipts.
