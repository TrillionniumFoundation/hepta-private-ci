# Pocket4 capture source diagnosis — 2026-12-21

The observed current blockage is execution restart cash-catchup rejection, followed by gateway event-readiness timeout and absence of tools.sock. This is a read-only provenance diagnosis, not a production repair or a weight-quality experiment.

Read `Hepta_Pocket4_Capture_Root_Cause_20261221_0b80_ZH.md` for the precise five inner rejection sites, outer invariant guard, source/binary provenance gaps and the next bounded diagnostic proposal. Historical 42 generic socket failures do not reveal errno; current ENOENT is a separate observation.

`DIAGNOSIS_SUMMARY.json` preserves the narrow findings; `SOURCE_BINDINGS.json` binds source files; `EVIDENCE_INDEX.json` binds all original private evidence and parent snapshot dependencies. The full evidence is separately retained in the private Library archive. No account balances, credentials or unrelated network details are copied into this Git path.

No model/encoder/training/fit/DP, broker/socket request, service/hold change or production write occurred. The original 552 CPU/NOOP FAILED and lack of a new validation window remain unchanged.
