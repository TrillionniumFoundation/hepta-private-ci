# Shared-boundary graph parameter field

`graph_edit.py` directly constructs a least-change parameter update from explicit
linear endpoints and a positive within-shard graph metric. Protected coordinates
are additional boundary rows. All shards share one residual and dual system.

The API accepts 1–16 `Shard` objects, at most 256 total coordinates and 64 shared
constraint rows. A coordinate contract declares units and normalization. It
returns immutable FP64 weights and measured residuals, or an unaccepted result
for incompatible constraints or an exceeded trust radius.

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -O \
  -m tools.hcsn.direct_programmed_stem_20261227.r2.parameter_field.qualify_graph_edit \
  --output /tmp/hcsn-parameter-field-fresh
```

The output directory must be new. Qualification uses an independent rational
KKT oracle, owner permutations, an overcompensation comparison, and the actual
typed knowledge bank's proposal/adoption APIs.

The CPU subproblem consumes declared targets and analytic maps. It does not
infer missing language semantics, recover a complete nonlinear parameter field
from one answer, or implement distributed transport and adoption.
