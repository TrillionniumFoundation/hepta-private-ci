# Independent step-projection output audit

Status: engineering validation is recorded with exact source hashes, counts, and runtime in the accompanying receipt; **not executed on scientific artifacts**.
The real Colab experiment completed but its 19 data files are currently unavailable
because the existing ROG login keyring is locked. This code neither retries
science nor bypasses the account/dispatcher guards.

The auditor imports only its own reviewed NumPy measurement module. It never
imports recovered scientific Python, calls Torch, loads a .pt file, or runs a
model. It requires a successful provider-cache or router-transport integrity
report and its externally recorded SHA256, then hashes each used reconstructed
file before parsing and rehashes all used inputs at completion.

Primary reporting follows the frozen 0258ddd protocol: all 18 seed × neuron × arm
trajectories are trained first; epochs 0/5/10/15/20 are compared on a separate
selection split; the earliest exact maximum is frozen for the whole cohort
before IID/OOD construction. The original selected-epoch outcomes remain the
primary results. Epoch-20 sensitivity is separately available only where the
existing heldout NPZ actually evaluated epoch 20. Missing fixed-final evaluation
does not invalidate the original protocol; new evaluation would be posthoc.

JSON/NPZ checks include cohort coverage, frozen source hashes, same-batch trace
schedule, source/selection/event bindings, all 320 recorded projected-step signs
per cell, norm/dot/cosine consistency, group contributions, actual/shadow update
and reached-MAC ledgers, and all saved candidate/heldout/finite-step measurements.
Four generated media arrays are independently decoded with the frozen
measurement dictionary, and primitive losses and native U are recomputed in
float64. Stored float32 decoder decisions are checked against stored scores;
cross-precision argmin disagreements near tied scores are retained explicitly.
Per-request paired contrasts are reproduced, keeping the three training seeds
as replication units.

The full AdamW vectors, moments and assignment-equality witnesses reside in .pt
files. They are not deserialized. Scalar consistency is therefore not labelled
independent parameter-vector replay. Group gradient cosines are derivable from
recorded dot products and norms; group parameter-step cosines are unavailable.
Finite native-loss regressions are kept separately from the numerical
roundoff_fallback guard. The frozen algorithm has no loss-based line search.

Usage after genuine transport recovery:

    python audit_step_projection.py --root ABS_RECONSTRUCTED_ROOT \
      --transport-report ABS_INTEGRITY_REPORT \
      --transport-report-sha256 INDEPENDENT_REPORT_SHA256 \
      --output ABS_NEW_SCIENCE_AUDIT_JSON

Use a new output path; preserve a failure report if any gate rejects. A report
with audit_complete=false is not a scientific outcome. The auditor does not
certify router collection or cloud runtime release.

Run engineering-only fixtures with:

    python -m unittest -v test_science_auditor

The fixtures are synthetic and cannot substitute for running the auditor on
the real, fully recovered experiment.
