# Fresh evaluation of a raw-feature norm budget

This protocol is fixed after the earlier seven-condition robustness evaluation
and after the raw-norm candidates were sealed. Neither that earlier test set nor
this new test set enters the new fit or cap selection. The fitting program's
explicit input allowlist contains only the prior training/validation archives.

Use fresh population seeds 870701 and 870703, 512 latent examples each, the six
existing hidden initialization seeds and all nine force/map/control arms. The
seven conditions are ID, amplitude, randomized message/query timing, value noise,
half step, quarter step and eighth step. The first six nuisance classes appeared
in training; only the eighth numerical step is outside the training mesh set.

Evaluate every retained cap (10, 100, 1000, 10000, unbounded) and the prior
standardized-ridge head on the same newly computed features. The selected global
cap is 1000, already fixed using validation only. The unbounded fit is a
diagnostic and cannot replace the selected cap. There are 756 encoder calls and
4536 head-condition rows; these are correlated comparisons, not independent
replicates. No model or cap is reselected after evaluation.

Serialize every FP32 geometry table before remote execution and require the
tables to match the original robustness table hashes. Importing these exact
tables avoids differences in setup quadrature across NumPy/SciPy installations;
it does not alter the declared finite model. Record actual libraries and devices.
The NumPy encoder and readout run on CPU even if the provider allocates a GPU.

Retain all seven feature matrices, all six head predictions and targets, latent
input populations, per-call probability diagnostics, all costs and hashes.
Report per-seed contrasts, not a binomial test treating the 4536 rows as trials.
The affine coefficient norm bound controls additive perturbations in the stated
raw feature coordinates; floating-point arithmetic and hidden-state error are
separate terms. It does not establish universal time-mesh invariance.

The independent accelerator qualification is a separate primitive test. It must
measure and verify the finite-renewal operator on actual CPU/CUDA tensors; its
timings cannot be attributed to this NumPy task network.
