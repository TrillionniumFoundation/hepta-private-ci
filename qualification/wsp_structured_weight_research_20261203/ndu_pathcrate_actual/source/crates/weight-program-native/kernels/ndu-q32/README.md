# Typed NDU certificate kernel

This standard-library-only path crate exposes four distinct, bounded typed profiles:
rounded/clipped single-successor Q32 DAG; exact-dyadic positive-denominator ratio;
exact-dyadic transient/reset linear system; and exact-dyadic irreducible reward/resource rate.

`certificate.rs` and the test-only `qualification_cases.rs` are byte-identical to the
qualified standalone source. Their SHA256 identities are respectively
`c6c1cc94906ad4d14415883e648e8a10dbe6f6f4deedd7ac78934fabd48f7c31` and
`ee30de9b61d9165cab241198e5a3e78ac1aed2eeb96f2733e6f63a6ee71fe811`.
The integration itself requires a new compilation/test receipt; the old standalone
qualification cannot certify a binary that links this path crate.

## Authority boundary

The API performs no I/O, hashing, checkpoint parsing, neural forward, weight edit,
optimizer, policy-value solve, publication or activation. It does not add a CLI or MCP
operation. Reference/proposal identity equality does not authenticate the external law
or model: `ModelScope` remains only `Unbound` or `OwnerSuppliedIdentitiesOnly`.
An `Ok` verification result can contain a failed mathematical/policy certificate.

The caller must independently authenticate the complete reference law, objective,
units, outcomes, ordered states and actual model/action source. The typed API checks
its own bounds but is not a hostile-input decoder; a future decoder must bound
allocation before constructing vectors. No F64-to-Q32 conversion is supplied.

## Profile boundary

Only the clipped DAG profile follows Q32 nearest-even backups with a single successor.
Transient/reset and rate profiles instead use exact products of dyadic inputs; their
theorems and law requirements differ. The rate profile verifies the selected policy's
positive-edge strong connectivity; local allowed sets alone do not certify arbitrary
policy mixtures. Ratio comparisons require positive denominators and do not identify
an expectation of ratios with a ratio of expectations.

This API is separate from the native six-tick stored-F64 additive graph and its
source49/parameter-budget transaction gates. A Q32 report cannot substitute for their
actual checkpoint validation or prove generic production NDU quality.

## Reused qualification scope

One test entry runs exactly the original eight fixed synthetic methods: 25 verifier
calls, 11 well-formed results (some intentionally negative certificates), 14 typed
rejections, plus the original seven direct Q32 rounding helpers and three checked
overflow helpers. `ReportOnly` and `NondecreasingAndSomeStrict` root modes were not
covered by that original suite and are not newly claimed covered here. There are no
actual checkpoint/world inputs or neural/gradient/DP experiments in this test.
