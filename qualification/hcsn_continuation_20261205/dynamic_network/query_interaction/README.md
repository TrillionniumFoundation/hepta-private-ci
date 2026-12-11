# Explicit task-query interactions in a fixed readout

An explicit query-by-feature readout solves this small synthetic task accurately
in FP64 for both frozen HCSN and frozen tanh representations. This is a declared
task-specific architecture addition: it gives the head the known binary query
directly and adds 24 multiplicative interactions. It does not show that either
unchanged network autonomously discovered a routing mechanism.

## Fixed diagnostic and measured results

For final features f in R^24 and query q in {-1,+1}, the three heads are:

- `linear`: w'f+b, with 25 fitted coefficients.
- `query_linear`: w'f+c*q+b, with 26 coefficients.
- `query_interaction`: w'f+v'(q*f)+c*q+b, with 50 coefficients.

The interaction head is equivalent to two affine heads selected by q. Hidden
weights, state dimensions and initializations are unchanged. All methods use
the same training/validation data and the same five-lambda ridge grid, with
unpenalized constant and query-dependent intercepts. All 18 candidates were
sealed before this diagnostic's test-feature extraction. Every selected lambda
was zero.

| Frozen architecture | Linear mean MSE | Add query scalar | Add query-feature interaction |
|---|---:|---:|---:|
| HCSN | 1.308998e-5 | 6.563030e-6 | 2.298300e-10 |
| Structured tanh | 9.845111e-4 | 8.000901e-4 | 4.975299e-8 |

The means are over the three original 256-episode test populations, one for
each model/data seed. Per-seed results, complete validation grids, coefficients,
predictions and identities are in [query_run](query_run/). Those populations
were already exposed in the primary experiment; the protocol identifies this
as a post-primary architecture diagnostic and does not count them as new samples.

The later head controls also showed that a well-fitted original HCSN affine
head can already solve the task to small FP64 error. Therefore the initial
weak query-permutation effect does not prove that hidden state lacks the query
or messages. These results instead distinguish useful explicit routing and
readout conditioning from the behavior of one poorly scaled training setup.

The very small errors require numerical qualification. `deployment_precision/`
keeps the selected coefficients fixed, records their scale and design spectrum,
and evaluates head-only FP32 serialization, genuine FP32 recurrence, and new
synthetic ID/OOD populations. Success in FP64 alone is not deployment readiness.

## Costs and replay

The complete fit phase took 2.9195 seconds after imports; the evaluation phase
took 4.2796 seconds after imports. Evaluation extracted hidden features six
times (one per seed/architecture) and applied 18 sealed readouts. Shared feature
cost is not charged once per head. Discovery, source acquisition and imports
are outside those measurements.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualification/hcsn_continuation_20261205/dynamic_network/query_interaction/run_query.py fit \
  --primary qualification/hcsn_continuation_20261205/dynamic_network/task_run \
  --output /tmp/hepta_query_control_replay
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualification/hcsn_continuation_20261205/dynamic_network/query_interaction/run_query.py evaluate \
  --primary qualification/hcsn_continuation_20261205/dynamic_network/task_run \
  --output /tmp/hepta_query_control_replay
```

Existing output directories and test-access markers are never overwritten.
The protocol, source, candidate and evidence hashes identify the exact run.
