# Forced-switch posthoc audit

This directory diagnoses the already completed frozen dense64 confirmation.
It is not a new evaluation panel. `DIAGNOSIS.md` reports the actual joint-state
mechanism; `NEXT_CANDIDATE_PROPOSAL.md` defines one unbuilt, unscored mathematical
candidate. The latter contains no adoption claim.

## Recompute one actual case

The checkpoint archive includes `models/base.npz`, `models/dense64.npz` and the
actual pair24 input. With the pinned repository on the Python path, run:

```bash
python -B -m research.forced_switch_diagnosis_20261231.witness \
  --models /absolute/path/to/unpacked/models \
  --input /absolute/path/to/unpacked/evidence/WITNESS_INPUT.json \
  --output /absolute/path/to/WITNESS_REPRODUCED.json
```

This runs only 128 numeric steps on the existing 64-observation case and checks
the recorded model identities, source runtime, input digest, final scores and
cumulative likelihoods. It performs no fitting or new sampling. The retained
successful run is `evidence/WITNESS_REPRODUCED.json`.

To run the actual original Fast implementation on that same input, use the
historical baseline directory from the frozen confirmation bundle:

```bash
python -B research/forced_switch_diagnosis_20261231/fast_trace.py \
  --source /absolute/path/to/historical_baseline \
  --input /absolute/path/to/unpacked/evidence/WITNESS_INPUT.json \
  --output /absolute/path/to/WITNESS_FAST_TRACE.json
```

The worker verifies all 102 historical source/artifact hashes, loads the frozen
Fast model once, and executes exactly 64 observations plus its original zero
query. It does not invoke a full ClockOrgan. The resulting full boundary, ready,
memory, feature and score trace is retained.

## Full posthoc replay

`replay.py` accepts the frozen confirmation directory, historical baseline,
complete-look records and a fresh output directory. It first reaggregates the
complete 10,240-row result and validates all expected input bindings, then
replays the complete 1,024-row forced family under the actual frozen numeric
models. It saves full joint log states at 48/56/64 and every state of the fixed
witness. `analyze.py` only reads this retained posthoc evidence; it makes no
model calls.

The original scientific record digest is
`76aa50e74f7032eb14037b2b24c9c3e064f7a1049526ae8b2a1a04fe28a2cacf`.
The scientific protocol digest is
`24efbcfe199a1bcfcfe696ba0b788e8f2d2f499d25fe63c5ed3d2297648cdfa3`.

## Recovery and accounting

One executor replacement removed the initial posthoc raw files before they
were checkpointed. The scientific result and frozen inputs were already
durable in Library and were restored without changes. The previous diagnostic
source is retained under `historical/`; its initial-prior display used F32
division. The current source reports the actual F64 initial joint instead.
This metadata correction does not change the model replay, loss or decision.

`RECOVERY_PROVENANCE.json` distinguishes the prior completed but raw-lost
diagnostic from the current retained replay. Count both executions: 262,144
numeric steps and 130 Fast steps, plus the separately verified minimal entry's
128 numeric steps, for 262,272 diagnostic numeric steps in total. New
independent samples, new-candidate scores, scientific-panel reruns and native
calls are all zero. These extra diagnostics must not be added to the original
scientific panel's sample count or reported as another quality trial.
