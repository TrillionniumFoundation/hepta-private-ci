# Conditional information-action costs

This research API is a pure function contract over the existing `UtilityProfile`,
`FixedQ32`, `ProbabilityQ32`, and identity types. It does not grant authority,
authenticate manifests, calibrate a price, verify a policy graph, or write a
durable ledger. No production caller is added.

## Arithmetic and decisions

The backup computes exact signed Q64 products of represented Q32 inputs:
`sum(weight * (continuation - outcome_fee)) - certain_fee`. The certain fee is
outside the sum even when stored branch weights do not sum to one. There is no
implicit renormalization or rounding through the Q32 multiplication helper.

A common KEEP policy supplies a gross witness only when each declared law has
`Q_KEEP(s, KEEP(s)) = V_KEEP(s)`. A positive planning fee destroys the free KEEP
witness even in a single-state problem. Pre-spend admission requires a strictly
positive advantage after the complete fee upper bound in every declared law.
Those bounds must already exist at the frozen information state: the output of
an unpaid planner cannot serve as its own prior evidence.

Missing units, normalization, price, complete fee evidence, or a matching
snapshot returns structured abstention. Multiple utility axes require a
separately explicit scalarization and are unsupported here. A conditional
recommendation is neither a calibrated net-return claim nor an effect permit.

## Once-charge boundary

The bounded in-memory journal keys phases by owner epoch, original intent, and
phase. Context and accounting identities must remain fixed across phases.
Reservations are never deleted or refunded. Unknown outcomes stay unknown;
measured overruns are retained and fence further reservations. Inverse has its
own charge and cannot remove a failed plan's cost. A real owner must durably
reserve before dispatch, authenticate complete phase quotes, and fence retries.
The pre-spend function and journal are not an unforgeable two-stage authority.

## Qualification and integration

The tests cover fee placement against the existing graph shadow solver, the
positive-fee KEEP counterexample, missing information, stale identities,
cross-law checks, unknown outcomes, inverse costs, overruns, and exact arithmetic.
The isolated source qualification passed thirteen synthetic tests using the
original type, evaluator, and graph-solver source modules. It is not a whole
workspace `just test`, formatting, lint, release, or production-admission gate.
The research change is staged as the contract and primary counterexamples,
followed by the remaining identity and irreversible-accounting regressions.
