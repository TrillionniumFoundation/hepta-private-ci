# Terminal timing head on two physical GPUs

The run compares the closed-form update in PROTOCOL.md and exact-likelihood
reverse-mode L-BFGS. Both learn 16 coefficients for conditional log-distance
and toward-boundary speed from the same right-censored terminal times. Every
key receives 64 or 256 presentations. Each of four independent seeds has
256 training keys and 512 distinct test keys. The data are synthetic; evaluating
the equity and bond functions, learning upstream encoder weights, and generating
individual spikes are outside this timed head.

| GPU | Repetitions per key | Direct NLL | BP NLL | Seeds within 0.001 | Direct transfer+fit | BP transfer+fit |
|---|---:|---:|---:|---:|---:|---:|
| Kaggle Tesla T4 | 64 | 0.5259052 | 0.5234767 | 0/4 | 7.031 ms | 143.354 ms |
| Kaggle Tesla T4 | 256 | 0.5196731 | 0.5195278 | 4/4 | 1.546 ms | 146.195 ms |
| AMD Radeon 8060S | 64 | 0.5259052 | 0.5234767 | 0/4 | 0.748 ms | 54.753 ms |
| AMD Radeon 8060S | 256 | 0.5196731 | 0.5195278 | 4/4 | 0.869 ms | 51.525 ms |

The repeat-rich design met the prespecified quality tolerance on all four sampled
cohorts, with the ratio of mean transfer-plus-fit times 94.54 on T4 and 59.29
on 8060S. The repeat-poor design missed the tolerance in every cohort. Both
patterns also appear with an independent NumPy/SciPy likelihood and analytic
score. On the T4, setting up the GPU took 0.688 seconds. A common independent
warmup of all four methods took 7.641 seconds. The entire timed experiment took
11.092 seconds beginning after Python imports, and excludes remote allocation,
data shipping to the provider and artifact retrieval. Per-model timings include
the training H2D transfer and synchronized fit and exclude data simulation and
held-out scoring. The program randomizes method order within each paired trial.
Four training seeds give a pilot estimate and do not determine future tail latency.

On T4 at 256 repeats the Weibull and direct-initialized reverse-mode controls
had NLL 0.5914605 and 0.5195278. Their mean transfer-plus-fit times were
57.502 ms and 120.064 ms. A higher speed at an inferior distributional fit is
visible in the Weibull control. The full weights, per-seed results, timings and
two independent CPU replays are included in this directory.

## Execution provenance

Kaggle kernel 148697486 version 1 completed with an error in the L-BFGS warmup.
A direct-initialized parameter had a noncontiguous gradient. After collecting
that terminal failure, the v2 run explicitly made the parameter and gradient
contiguous. The correction passed four CPU PyTorch optimizer checks. The
same Kaggle account then ran kernel 148698512 version 1, with a distinct v2
request and immutable source digest. The provider marked it COMPLETE and
reconciled resources. The returned 34,855-byte result matched the execution
manifest SHA-256 4405500ee227cdcd1ce0cc52d1406d87ceb2b8cda47a1bcd9f6f44ef039f26cf.
It recorded a real CUDA matrix multiplication, Tesla T4 and PyTorch 2.11.0+cu130.
The original failure is retained in cloud_receipt.json and original_v1.patch.

The physical 8060S ran the same fitting functions, seeds, randomized order,
warmup data and precision via local_gpu_replay.py. Both sets of 32 independently
recomputed held-out log likelihoods agree with the GPU within 1.12e-16.
Run replay_weights.py against either result JSON for the host-independent check.
The script writes replay.json next to the selected result.
