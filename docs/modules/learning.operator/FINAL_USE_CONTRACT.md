# Owner-revalidated learning candidates

The additive V3 APIs extend the current Bellman/operator crate. Existing target
builders, V2 verification and prediction APIs remain available to their current
callers. This integration preserves the current artifact integrity checks,
prediction validation and fixed-point arithmetic.

## Inputs and identity

Training and world-model profiles derive their digests from generation, objective,
sensor identity, dataset frontier, support or error limits and runtime limits.
Sample ceilings are checked before evidence-membership work. The bounded fitter
performs evidence deduplication; the strict wrapper retains its duplicate-evidence
error without a second allocation and sort before the fitter's bounds checks.

An owner receipt authenticates membership in its frozen source-record set.
Tabular targets, state labels and world-model outcomes are still caller-supplied.
Membership does not certify that these values were derived from the ledger, and
it does not establish model efficacy, independent acceptance or training provenance.

## Final-use checks

The verified and fitted V3 wrappers are one-shot values. They retain the original
work control and owner dataset receipt. Fitting checks currentness before and after
the computation, and publication preparation checks it again. Tabular payload
preparation and final loading recheck the retained receipt and cancellation/deadline
both before and after their work.

The runtime deadline starts when verification creates the control and is not
extended at later stages. Operation ceilings apply to each bounded operation's
reported rows or scan entries; they are not an instruction counter or a total
pipeline CPU budget. Cancellation remains monotonic.

Payload byte and pin views are read-only evidence, not authority to select or
activate a model. Loaded predictions remain synthetic and DENY_ALL. The world-model
candidate exposes only identity metadata; this change supplies no world-model
production loader. Production selection still requires its existing independent
evaluation, artifact registration and currentness checks.

## Controlled finite-design geometry

The controlled sensor builder retains deterministic seeded farthest-point selection.
It rounds finite-candidate coverage upward and separation downward, then rounds the
mesh ratio upward. This bounds the supplied finite candidate set only; it is not a
continuous-domain coverage certificate.

The manifest binds every candidate identity and coordinate, including unselected
points. Its domain is `hepta.bellman-operator.sensor-core.controlled.v3`, distinct
from both earlier V2 constructions. Historical manifests must be reconstructed.
Bounds and periodic work checks cover validation, selection, separation and the
candidate/manifest serialization scans.

## Scope of the historical integration

The source design originated at
`9c66bb473e8e50fd403b08364bf48449b83181c2`. Its original source history records
the older default-feature policy, workflow, mutation driver, receipt generator,
mapping observer and performance example. They are not activated by this change.
The current normal package and cross-crate test entry remains the qualification
path for the adapted implementation.

The registered module-operation inventory remains distinct from these additive
source interfaces. Source integration and successful ordinary regressions do not
satisfy scientific acceptance, future-window efficacy, deployment performance,
coverage thresholds, mutation scores, production activation or release gates.
