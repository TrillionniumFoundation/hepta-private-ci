# Additional fixed generic-head precision results

The six previously selected generic FP64 heads were evaluated without any
refitting on the same already observed ID/OOD populations. Their coefficients
and hidden states were frozen before this numerical diagnostic. The independent
[protocol](GENERIC_PRECISION_PROTOCOL.md) appends this work without changing the
earlier 27-head precision experiment.

Mean MSE over three model seeds:

| Architecture | Population | FP64 | Head-only FP32 | Complete FP32 |
|---|---|---:|---:|---:|
| generic_rewards | ID | 1.7198e-5 | 8.4353e-5 | .0099969 |
| generic_rewards | OOD | .00036027 | .00045813 | .0093511 |
| generic_force | ID | 3.7587e-6 | 1846.13 | 993999.17 |
| generic_force | OOD | .00017603 | 1846.23 | 962177.12 |

These are finite output errors, not numeric overflow. All FP32 state invariants
still pass, with maximum mass error 8.345e-7. The large generic-force readout
coefficients amplify tiny state/feature/weight perturbations enough to destroy
predictions. Small probability conservation error is therefore insufficient for
accurate downstream output.

The FP64 direct affine output reproduces the earlier generic evaluation MSE
to at most 5.5e-20. The recorded direct and augmented accumulation orders have
zero observed FP64 difference in this execution; both FP32 orders are preserved
in the prediction artifacts. The three main conditions use the same augmented
affine order as the preceding precision harness.

**This does not establish a final advantage of financial channels.** The heads
were selected using FP64 features and FP64 validation. The generic-force model
had lower FP64 error in the earlier paired comparison, but a severely unstable
selected readout. A deployment-oriented comparison must fit and validate every
architecture with its actual FP32 feature and head arithmetic, using the same
predeclared preprocessing and regularization budget. That next comparison is
a distinct experiment with new candidate seals and different test seeds.

The run performed 24 encoder forwards and 36 condition evaluations, used no new
independent population and changed no selected parameter. Measured whole wall
time was 20.1101 seconds after imports. Current host load and differing work
scopes prevent treating this as a speed ratio against other package timings.

The complete source/candidate seals, original spectra and coefficient magnitudes,
all prediction arrays, dtype records, numerical invariants and costs are in
[generic_precision_run_completed/EVALUATION.json](generic_precision_run_completed/EVALUATION.json).
Execution occurred in the temporary directory recorded by `PUBLISHED_COPY.json`;
every execution file was copied byte-identically into the repository package.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/generic_precision.py \
  --output /tmp/hepta_generic_precision_reproduction
```

The output directory must be new. Reusing the fixed data is a reproduction,
not another independent test cohort.
