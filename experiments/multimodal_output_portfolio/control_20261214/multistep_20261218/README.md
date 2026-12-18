# State-dependent joint-risk output control

This directory extends the adjacent frozen finite-control environment with a
four-step, 16-state, 581-parameter policy experiment. Both action randomization
and transition uncertainty enter one conditional certainty equivalent. Risk and
discount depend on the observed pre-state and remain fixed during training.

Read [AUDIT_AND_DESIGN_ZH.md](AUDIT_AND_DESIGN_ZH.md) for repository findings and
the multimodal design, [DERIVATION.md](DERIVATION.md) for the exact profile, and
[RESULT_ANALYSIS.md](RESULT_ANALYSIS.md) for all six runs and adverse outcomes.

The updated [CURRENT_DELIVERY_ZH.md](CURRENT_DELIVERY_ZH.md) joins the frozen
experiment, continuous and first-passage derivations, standalone actor, native
HIA integration, real-prefix execution observations, and remaining system gates.
See [FINAL_EXECUTION_STATUS.json](FINAL_EXECUTION_STATUS.json) for dated status.

## Reproduce

The recorded POSIX CPU run used Python 3.12 and NumPy 2.3.5. The scientific runner
uses `resource`, and inherits `../learned_control.py` and its pinned protocol.
From this directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 verification.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 verify_tree.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 verify_replay.py
```

The verifiers retain original receipts: if a new runtime produces a different
receipt, they refuse to overwrite it. In a separate reproduction checkout,
preserve the committed `TREE_VERIFICATION.json` and `REPLAY_VERIFICATION.json`
under different names before generating new receipts. Never replace scientific
`RESULTS.json` to make a comparison pass.

To explicitly repeat the six-run scientific experiment, run `train.py` with the
same environment variables. It appends an attempt, keeps every method and seed,
and evaluates held-out contexts only after all six training runs finish.
Repeating training is not needed to verify the committed parameters.

## Evidence and boundaries

`RESULTS.json` contains all parameters, contexts' identities, per-context values,
physical costs, stop distributions, checks and timing. The science process loaded
the pre-hardening source at `8843138`; its hashes remain in the original record.
`REPLAY_VERIFICATION.json` compares 42,975 stored numbers using the guarded core,
with maximum difference zero and no training updates. `INITIAL_CORE_REVIEW.json`
is the historical review that found the two subsequently fixed domain defects.

The environment is synthetic and its transition law is given. Its unit budget
is not a hardware latency budget. Higher recursive utility does not imply that
every quality metric improves or that the learned MLP attains the exact oracle.
This experiment does not train or run a real four-modality generator.
