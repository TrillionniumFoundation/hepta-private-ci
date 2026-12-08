# Native Neuron research helpers

These helpers preserve the numerical procedures from the original [Cell integration source](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b934ffe19ac3b58b17f65055a6530ccb2f0ff0e7). The three JSON protocols and nine Python source files retain their original bytes. Their dated protocols describe historical research epochs; current source qualification and new scientific results require their own evidence.

## Available procedures

| Directory | Entry points | Inputs and scope |
| --- | --- | --- |
| `dense-retention-20261130` | `run_public_digits.py`, `run_weight_program.py` | Explicit native executables, byte-pinned public data and prior artifacts; fixed retention replay and row-preserving edits |
| `dense-router-20261130` | `run_router.py`, `PROTOCOL.json` | Fixed linear-router candidates and the original development-only protocol |
| `dense-kernel-router-20261201` | `run_kernel_router.py`, `PROTOCOL.json` | Fixed integer Cauchy encoder and router candidates, including label and artifact controls |
| `dense-calibrated-router-20261201` | `calibrate.py`, `evaluate_final.py`, `router_support.py`, `PROTOCOL.json` | Pinned prior execution, explicit source identity and native executable; separate calibration and published-selection evaluation |

These programs use Python 3 and the standard-library `resource` module on a supported POSIX host. Each numerical entry point accepts explicit paths through its CLI; use `--help` for its required arguments. Related helpers import `dense-retention-20261130/run_public_digits.py`, so keep these directories together.

## Synthetic controls

From the repository root:

```sh
python3 -B qualification/dense-calibrated-router-20261201/calibration_controls.py -v
python3 -B qualification/dense-calibrated-router-20261201/final_controls.py -v
```

These six controls check integer interval selection, artifact and input identity, complete manifests, JSON decoding, and synthetic final-input bounds. They exercise generated values and controlled hooks. Native models and public evaluation data are outside their scope.

For the Rust library and example controls, use the current repository command from `codex-rs`:

```sh
just test --locked -p codex-hepta-neuron --all-targets
```

Use the actual current test enumeration and result. Historical totals of 239, 257 or 282 belong to their recorded source revisions.

## Evidence boundaries

The original commits retain the old research workflows, machine-specific qualification wrappers, logs, archives and reports. Those workflows bind obsolete branch names, source commits or fixed test counts. Current merge qualification belongs to the repository's central CI and the current candidate's native test evidence.

The supplied protocols retain their fixed candidates, costs, data identities and acceptance thresholds. A completed invocation can record a negative scientific result. Carrying these tools forward supplies reproducible procedures; it does not transfer an earlier source's test result, establish production adoption, or authorize useful-work rewards.

The calibration protocol refers to a specific prior execution and already observed development records. Final evaluation additionally requires an explicitly published selection, the same source and executable, unchanged model artifacts, and the original pool identity. Its exclusive local marker records one local attempt; coordinating a historical holdout's use across machines remains the operator's responsibility. Preserve every previous attempt and the protocol's consumed-pool status when interpreting any reproduction.
