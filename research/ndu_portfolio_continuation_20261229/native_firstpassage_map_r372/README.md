# Source-backed native first-passage mapping

This package is a complete read-only audit and concrete interface contract.
It does not execute a new model, compile Rust, replay a fixture, or invoke a provider.

The main input is the exact frozen HCSNQ001 native source used by the v21 head route:
2494aed61430e9b3b712dd669d8b1e8de253cc67,
18313 bytes, SHA256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28.

## Deliverables

- SOURCE_BACKED_MAPPING_ZH.md: full field/order/clock/cost mapping, concrete gaps and minimum changes.
- PHYSICAL_INTERFACE_CONTRACT.json: exact native semantics and additive observation requirements.
- ACCEPTANCE_CASES.json: 12 admission cases with source/saved-data/new-qualification scopes.
- SOURCE_ARCHIVE.json: all 11 complete local source/metadata files read in this audit, with identity.
- SOURCE_FREEZE.json: immutable audit member identities.

## Findings that change implementation decisions

HCSNQ001 is an explicit Euler/FIFO distribution model, with expected event mass.
Its eight remaining-age slots are not an observed continuous first-hit time.
The readout context includes running mean accumulators and an input cursor beyond State's 400 scalars.
No event quota, STOP value, global NDU inverse, or unique eight-cell joint law appears in this source.

The distinct HCSNPD01 source does implement a bounded deterministic ODE hit-time and residual step.
That existing mechanism is recognized rather than erased, but it cannot prove the QVI path kernel.
The first-passage v1 theorem's process/clock/budget hypotheses remain separate.

Current machine-logit endpoint certificates may proceed under their explicit fixed objective.
They do not need to wait for an unsupported continuous-physics claim.
The body endpoint candidate/menu remains owned by the other peer and is not duplicated here.

## Evidence limits

Existing tests and fixture metadata were fully read as source/retained statements, not executed again.
The current endpoint capture omits full physical traces and hit-time marks.
Missing Python report-bundle sources were not guessed from file names or old inventory.
No ordinary Git ref, frozen source, actual result, or physical forward expression was modified.
