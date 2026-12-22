# Four-process neighboring-ring sufficient-statistics experiment

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python peer_stats_ring.py --seed 0 --output peer_stats_results.json
```

Each worker generates its own non-IID synthetic data, sends sufficient-statistic
blocks only to the next neighbor, receives from its predecessor, and independently
solves after all four distinct blocks arrive. There is no central training solver
in that exchange. The parent starts processes, gathers final audit records, and
only afterward constructs an independent centralized augmented-SVD reference.

This is a local IPC research protocol with fixed membership. It does not provide
WAN routing, authentication, privacy, Byzantine agreement, durable restart
recovery, or live model adoption.

| Measured diagnostic | Clean | Coherent poisoned labels |
|---|---:|---:|
| Independent worker processes | 4 | 4 |
| Neighbor rounds per worker | 3 | 3 |
| Total neighbor messages | 12 | 12 |
| Application payload bytes | 41,355 | 41,334 |
| Maximum difference between workers' weights | 0 | 0 |
| Difference from centralized SVD | 3.12e-14 | 2.38e-13 |
| Held-out MSE | 0.02372 | 25.2884 |

Dropping all off-diagonal Gram terms gives MSE 25.0794. Keeping only individually
valid cell statistics is not equivalent to retaining the cross terms of a joint
model.

The poisoning worker shifts its own labels by 12 and computes a coherent new
cross-moment, label-square sum, and hash. Both the Gram and the full augmented
moment matrix remain PSD. Valid content hashes and matrix moments therefore do
not establish honest, useful training data. A predefined independent holdout
threshold rejects this example; a public validation set offers no general
protection against adaptive attacks.

The prototype checks source/base/schema/objective/epoch bindings, unique owners,
duplicate and conflicting blocks, completeness, and finite symmetric PSD moments.
Negative checks run on the parser and completion path; they are not claims of
network fault recovery. Timings include local spawn and the post-run audit.

The result is exact aggregation of one fixed quadratic objective. Interval
first-passage constraints need their constraint collection or an explicitly
controlled approximation; they cannot generally be reduced to the same G and b.
