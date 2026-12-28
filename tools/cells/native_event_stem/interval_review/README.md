# Independent continuous-objective intervals

`interval_forward.objective(parameters, rows, initial, targets)` encloses the complete two-layer, seven-head event model. Supply complete exact Q40 integer arrays; returned endpoints are decimal strings. `rows` contains `(reset, features)` pairs, `initial` has 256 scalars, and each target has 28 scalars. Both layers and all 37,212 parameters are used.

Run the arithmetic and closed-form model preflight from the repository root:

```sh
python tools/cells/native_event_stem/interval_review/verify_interval_arithmetic.py interval_preflight.json
```

The evaluator does not import NumPy, the native generator, a tape, or the gradient reference. It uses Python's standard Decimal directed arithmetic at 80 digits. Read `research/cell_system_review_20261227/continuation_r3_f8053/INTERVAL_OBJECTIVE_REVIEW.md` for the exact model semantics, enclosure assumptions, phi tail, and distinction between a finite objective improvement and task generalization.
