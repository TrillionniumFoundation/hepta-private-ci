# Raw-cap complete-law variable projection pilot

The prospective protocol is sealed in `proposal/PROTOCOL.json`. Only the old
training-only diagnosis and program syntax check have been executed. The new
pilot's qualification, fitting, validation and test evaluation have **not** run.

Files:

- `DERIVATION.md`: training mechanism, exact additive Bayes NMSE, constrained
  solve, envelope proof, matched joint baseline and explicit limitations.
- `TRAIN_ONLY_DIAGNOSIS.json`: six old runs, only training array members,
  initial/final parameters and training-input counterfactuals.
- `diagnose_training.py`: explicit member allowlist and reproducible diagnosis.
- `train_varpro.py`: isolated seal / qualify / fit / evaluate implementation.
- `proposal/PROTOCOL.json`: all budgets, seeds, objectives, selection and costs.
- `PROPOSAL_SEAL.json`: hashes of the prospective deliverables.

The existing moving-boundary `model.py` and `geometry.npz` are read-only inputs.
The program does not modify or substitute the audited complete-state adjoint.
No explicit query-gated feature expansion is performed in this pilot.

Run one numerical thread for all execution phases. On a remote runtime, copy the
exact program and immutable model sources, then use a new output directory:

```bash
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
python train_varpro.py --phase seal --model-dir MODEL_DIR --output NEW_OUTPUT
python train_varpro.py --phase qualify --model-dir MODEL_DIR --output NEW_OUTPUT
python train_varpro.py --phase fit --model-dir MODEL_DIR --output NEW_OUTPUT
python train_varpro.py --phase evaluate --model-dir MODEL_DIR --output NEW_OUTPUT
```

The sealed protocol is deterministic and path-independent: its SHA256 must equal
the already sealed proposal before qualification. Qualification failure blocks
training; fitting preserves all twelve attempts and refuses a retry in the same
output; evaluation requires all twelve complete candidates and an unchanged
candidate seal. These phases must be invoked intentionally in order; sealing
does not start any numerical experiment or schedule any work.

The primary comparison is VarPro against joint projected Adam under the same
raw-feature norm budget and raw ridge, within each physical arm. Both retain
hidden BP. All checkpoint costs, extra feature passes, readout solves, initial
and final observability diagnostics and complete wall time must be reported.
The test set cannot choose a cap, ridge, checkpoint or method.

Before scientific interpretation, the collected artifacts still need an
independent post-run replay of predictions, losses, checkpoint choices, exact
stored norms, input semantics, all source/input/output seals and cost totals.
This post-run verifier is not yet part of this prospective pilot. No performance
or training-time advantage is claimed by the implementation alone.
