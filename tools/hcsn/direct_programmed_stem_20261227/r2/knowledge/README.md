# Directly authored typed knowledge for HCSN R2

This module supplies a compact, explicit numeric knowledge layer: 46 unit or
calibration entries and 19 scalar algebra/control skills. Its actual parameter
matrix is 4 × 65 Float64 values (2,080 raw bytes, 105 nonzero scalars). Metadata
contains fixed dimensions, input signatures and edit permissions. No examples,
optimizer, gradient or GPU parameter updates enter construction.

```python
from typed_knowledge import build_default_bank, KnowledgeBank

bank = build_default_bank()
dt = bank.quantity(250, "millisecond")
energy = bank.apply("energy", bank.quantity(12, "watt"), dt)
cost = bank.apply("execution_cost", dt, energy, bank.quantity(.2, "resource"))
assert abs(cost.si_value - .0385) < 1e-12
old = bank.snapshot()
candidate = bank.propose_edit({"execution_cost": [0, .08, .003, .15]})
bank.adopt(candidate, expected_generation=0)
cost = bank.apply("execution_cost", dt, energy, bank.quantity(.2, "resource"))
assert abs(cost.si_value - .059) < 1e-12
bank.rollback(old, expected_generation=1)
restored = KnowledgeBank.restore(bank.snapshot())
```

`Quantity(si_value, dimensions)` is immutable and validates finite scalars and
ten bounded integer dimension powers: SI seven, information, resource, utility.
Input unit names are exact identifiers, not language recognition. Inputs to
`apply` are quantities; the returned canonical number is in `si_value`.

`execute(nodes, inputs)` evaluates at most 64 acyclic named nodes. Each node has
exact fields `id`, `skill`, `args`; its arguments refer to inputs or earlier
results. Examples include energy → execution cost, and resource usage → budget
margin. All outputs remain quantities with declared dimensions.

Editable keys are `sensor_tick`, `sensor_length`, `execution_cost`, and
`discounted_value`. `coefficients(name)` returns a copy of four numbers.
Calibration entries use `[scale, offset, 0, 0]`; execution cost uses
`[bias, time_price, energy_price, resource_price]`; discounted value uses
`[0, 1, discount, negative_risk_penalty]`.

`propose_edit(updates, protected_names=None)` leaves the bank unchanged and
returns a `Candidate` with `accepted`, immutable `payload`, and diagnostics.
By default every untouched key is protected. A changed protected named key is
rejected exactly; successful named updates retain all other columns bitwise.
`adopt(candidate, expected_generation)` revalidates the parent and proposal
before replacing state. `rollback(snapshot, expected_generation)` restores old
weights under a new monotonically increasing generation. A rejected operation
does not change the bank.

Snapshots are bounded JSON dictionaries binding schema, dimensions, generation,
contract, weights and identities. These hashes check integrity, not caller
authorization. The provider must bind raw input provenance and bank generation.
Previously normalized Quantity values are not reinterpreted after calibration
edits: new raw observations must be normalized under the intended generation.

Run a fresh qualification directory with:

```sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 \
  tools/hcsn/direct_programmed_stem_20261227/r2/knowledge/qualify_knowledge.py \
  --output research/hcsn_direct_programmed_20261227/r2/knowledge/qualification_v1
```

This is typed finite knowledge and algorithm composition. It is not a language
encoder, learned semantic retrieval, general foundation model, or production
CellOwner implementation. Direct exact dictionary/formula evaluation is an
equally correct baseline. Scalar physics assumes the declared homogeneous or
elementary regime; hazard exposure is rate × duration, not a first-hit CDF.
