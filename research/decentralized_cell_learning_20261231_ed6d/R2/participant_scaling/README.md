# Participant scaling: a bounded learning theorem and exact controls

Read `PARTICIPANT_SCALING_THEOREM_ZH.md` for the complete proof, assumptions, counterexamples and scope. The result is about fixed shared linear Gaussian learning with a proper positive-definite prior and correctly identified independent observations. It is not a production change or a claim of foundation-model emergence.

## Actual execution

- One finite run, 18/18 planned controls passed.
- Every mathematical input and matrix operation uses Python `fractions.Fraction`.
- 0 model calls, 0 real users, 0 independent operator evidence; production remains false.
- The original source and protocol hashes were unchanged across execution.
- `RESULTS.json` holds exact inputs, outputs and finite PSD certificates.
- `EXECUTION_REQUEST.json` and `EXECUTION_RECEIPT.json` hold the actual command, environment, source identities, timestamps and exit code.
- `run.stdout.log` and `run.stderr.log` retain the actual output. No original experiment was rerun to produce this documentation.

## Main findings

For a fixed common representation, disjoint independent observation shards add likelihood precision and natural parameters. The shared prior must be included once. More Cells partitioning the same observations produce exactly the centralized posterior; they do not create extra statistical information.

For a genuinely new independent scalar observation with design `z`, noise variance `sigma^2` and current parameter covariance `Sigma`, a fixed query `q` has variance decrease

`(q^T Sigma z)^2 / (sigma^2 + z^T Sigma z)`.

Repeated independent measurements in the same direction can reduce variance without increasing the information matrix's rank. Exact copies of the same random observation add nothing; treating them as independent creates false precision. Partial correlations require the joint noise model. A new direction can have zero benefit for a particular fixed query.

The proof does not imply per-realization frequentist squared-error improvement, classification-utility improvement, positive cost-net-benefit, learned representations, emergent circuits, or a new foundation model. Exact counterexamples for the first three are included.

## Reproduce without overwriting originals

```bash
python3 -I participant_scaling_fraction.py --output /tmp/participant_scaling_replay.json
```

No third-party package, network, model access or user data is required. The approximately 0.255-second recorded process wall time is only the finite control runner's runtime, not a training or distributed-throughput benchmark.

## Primary files

| File | Role |
|---|---|
| `PARTICIPANT_SCALING_THEOREM_ZH.md` | Complete theorem and proof in Chinese |
| `PROTOCOL.json` | Fixed assumptions and 18 planned controls |
| `participant_scaling_fraction.py` | Exact arithmetic companion source |
| `RESULTS.json` | All exact control inputs and outputs |
| `EXECUTION_REQUEST.json` | Invocation and identities recorded before the run |
| `EXECUTION_RECEIPT.json` | Actual exit, input stability and output identities |
| `run.stdout.log`, `run.stderr.log` | Original execution logs |
| `PEER_REVIEW.json` | Same-team read-only mathematical review and the adaptive-filtration clarification; no extra tests |

This package concerns ordinary learning mathematics only. It contains no cryptanalysis, attack or hardness research and does not modify any production source or remote branch.
