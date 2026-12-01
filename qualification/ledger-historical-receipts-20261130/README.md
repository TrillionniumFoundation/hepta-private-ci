# Read-only historical Ledger append confirmation — draft layer

A normal Decision/Outcome append validates current signed evidence before reaching idempotent replay. If a successful acknowledgement reply is lost and the original signature expires, the same append cannot confirm its historical result. This layer adds explicit read-only queries for that exact prior request.

The query uses the existing trusted LedgerWriter, historical index, canonical immutable prepare path and independent witness verification. It does not call apply, append, witness.advance, reopen, repair or any new signature issuer.

It distinguishes **WitnessAcknowledged**, **LedgerCommittedUnacknowledged**, **None**, and unreadable/conflicting **error** states. A poisoned live witness remains an error; only the existing authorized owner reopen lifecycle can make it readable. An unacknowledged result is not an ACK or permission to repair. Evidence expiry, signer revocation and source withdrawal preserve historical facts while current training/use stays rejected.

Five source files, 778 inserted lines: 210 implementation, 558 real-file regressions and 10 module/export lines. Normal append, feature gates, qualification-only repair, dependency manifests and locks are unchanged.

## Validation and attribution

- All default Ledger library tests in the qualified reduced workspace: **129 passed, 1 existing ignored**, including 5 new regressions. Original Ledger sources were exact canonical a679; reduced-workspace dependencies are explicitly recorded rather than called a full current-workspace test.
- Real files demonstrate current append expiry rejection; exact read-only history before/after reopen; original-evidence and canonical-record binding; actual witness I/O failure and poisoning; ACK versus last unACK; real withdrawal and root-signed signer revocation; and unchanged complete ledger/witness bytes, snapshot and sequence.
- Both failed development runs are retained: one missing import, then incorrect raw candidate ordering. Final code reuses the existing canonicalizer and keeps the established permutation-equivalence contract.
- Scoped just fix succeeded and removed only one redundant test clone; production source was unchanged. just fmt and diff-check succeeded. Those exact post-test byte boundaries are recorded. No tests were rerun after local fix/fmt.
- The five final source files were then imported unchanged into the native actor context and tested there: **8 selected native cases passed**, 219 excluded by the test filter. The new case actually loses a queued response, waits for signature expiry, verifies normal Decision/Outcome retries fail, and queries both exact historical ACKs without changing records. The other seven cases belong to the native owner stage. That actor/protocol code is a later layer, so its combined-stack test is not relabeled as an independent minimal five-source-layer execution.
- The draft layer awaits its own repository CI. Full raw logs, including failures and the native-context run, are archived with original member hashes. Test keys are qualification material, not production/user authorization.

HISTORICAL_APPEND_AUDIT.md contains the state table, safety/liveness boundary, exact source hashes, reproduction commands and detailed test scope. This layer is based on the new Decision–Replay helper commit; its original Ledger preimages remain identical to canonical a679.

A caller must retain the original request, complete evidence and predecessor. None is local absence, not resubmission permission. A confirmed final unacknowledged commit still requires an existing independently authorized repair/admission path before it can become ACK. The patch creates no external-agent capture consent, independent benefit evidence, adoption authority or Chain reward.
