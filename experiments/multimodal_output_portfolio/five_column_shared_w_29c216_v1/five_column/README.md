# Five conditional columns: a bounded direction selector

Status: **source only; no candidate or qualification function has been run**.

This package replaces no frozen experiment. It provides exact small-Gram algorithms for selecting a direction from the same-point conditional adjoints of J and four modal quality objectives. It reuses the original rational quality-vector QP. A future fixed eight-group qualification is separate from any model, gradient or hard-quality experiment.

Read `THEORY_ZH.md` for the convex-hull theorem, equal-blend counterexample, weak-quality cone, exact margin/radius route, Farkas obstruction, finite-step caveat and F32 landing example. `INTERFACE_ZH.md` states the actual high-dimensional provenance and endpoint obligations. `PROTOCOL_ZH.md` fixes the nineteen calls, resources and retention; `STATIC_BUDGET_ZH.md` derives the static bounds.

The future single entry is `source/run_once.py --source-sha <frozen manifest SHA256> --output <new output root>`. Use Python `-I`; the entry explicitly adds the two fixed source directories. The output root is create-only. No automatic retry, data access or host launch is performed by this package.

New source modules:

- `gram_hull.py`: at most 31 simplex supports for common strict ascent and bounded Farkas search.
- `quality_routes.py`: J-priority and positive-margin adapters to the inherited exact QP.
- `word_landing.py`: externally justified Gram-error propagation and exact small F32-word diagnostics.
- `qualification.py`: fixed D01–D08, nineteen requests, thirteen expected returns and six expected rejections.
- `run_once.py`: actual durable callback, source identities, absolute deadlines and complete saved-value archive readback for a future authorized run.

Actual shared-W gradients and their Gram matrix are not supplied by this package. A direction optimal for a conditional linear model is not a full hard-codec gradient or globally optimal NDU policy. Arbitrary bounded proposals can still be accepted by an independently bound complete endpoint comparison; such acceptance does not require pretending that missing derivative bounds have been proved.
