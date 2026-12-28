# Reservation readback boundary, V1 clarification

This clarification accompanies the unchanged frozen LEDGER_V1.md and
LEDGER_PROTOCOL_V1.json. It was written before the ledger controls ran.

The local reservation ledger persists plan and allocation records. It does not
persist evaluator units, the e-process capital, the consumed holdout state, or a
stream-prefix digest. The final-holdout consume owner remains unchanged.

RiskLedger.replay_reserved checks the complete non-alpha contract binding and
the exact committed alpha, then validates the caller-supplied prefix with the
original deterministic comparator. Its ReservedReadback nests that diagnostic;
stream_prefix_persisted and statistical_process_continuity_verified remain false.
Evaluation, adoption, and reward authority remain false.

Returning an existing reservation can support recovery of the same frozen
statistical process. It cannot authorize a new reveal, independent restart,
changed stream, or another qualifying proof under the same alpha. Two supplied
prefixes may each be syntactically valid while belonging to different processes;
this reservation-only implementation cannot establish their common history.

The still-open gate is an authoritative, monotone evaluator-prefix/consumption
journal bound to this reservation, including uncertain-outcome recovery. The
caller must enforce that continuity and the original sampling assumptions before
using a diagnostic for any external decision. A diagnostic threshold crossing
alone does not close this gate.

The controls include an explicit boundary readback: different valid supplied
streams can produce different diagnostics without changing the reservation
database. This is recorded as an unimplemented continuity gate, not as a passing
independent statistical proof.
