# Exact historical append confirmation after a lost reply

## Outcome and boundary

The Ledger owner now exposes two read-only historical queries:

- LedgerWriter::historical_decision_receipt(predecessor, &ProductionDecisionV2, &SignedLearningEvidenceV1)
- LedgerWriter::historical_outcome_receipt(predecessor, &AuthenticatedOutcomeV1, &SignedLearningEvidenceV1)

Each returns Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError>. There is intentionally no current-time parameter and no write authority in this interface. The result belongs to the already selected trusted LedgerWriter; it is not a portable signed proof for another owner or Chain validator.

Normal append admission remains unchanged. It still validates current Generator/Observer evidence before committing or performing an idempotent retry. The new query exists because an operation may already have been durably acknowledged while its caller loses the reply; once the original evidence expires, retrying append cannot reach the historical identity branch.

## States

| Existing owner state | Read-only result | Meaning |
| --- | --- | --- |
| Exact record exists and lies within the validated independent witness prefix | WitnessAcknowledged | This owner previously witnessed the canonical record. No new ACK is issued. |
| Exact record is the single permitted final record ahead of a valid witness | LedgerCommittedUnacknowledged | The ledger commit exists; independent acknowledgement is absent. It must not be counted as ACK. |
| Record ID is absent from the selected healthy owner | None | No matching record in this owner. This is not authority to re-sign, resubmit, dispatch or write. |
| Record ID exists but predecessor, event kind, canonical request or original evidence differs | Error | Identity conflict; never a fallback to another record or fresh signature. |
| Witness remains poisoned after an I/O failure, either backend is unreadable, or ledger/witness ancestry is invalid | Error | The query cannot infer a trustworthy state and does not repair it. |

The authorized owner may reopen its files through the existing lifecycle. After that existing recovery has restored a readable witness, this query distinguishes a durable ACK from the allowed final unacknowledged commit. The query itself never reopens files, truncates tails, syncs data, advances a witness or applies a prepared append. Existing qualification-only ACK repair stays qualification-only.

HistoricalAppendReceiptV1 contains the state, actual ledger binding digest, the original append sequence/event digest/chain digest, and the validated witness frontier. Its nested append disposition is IdempotentReplay to mark an existing historical record, not an additional write.

## Exact identity without new authority

The implementation reads the existing owner's historical index through LearningLedger::record_by_id and validates the real current ledger/witness frontiers using the same validate_witness_state function used by the production writer.

It matches the original predecessor, record kind, principal role and principal ID, the canonical original signing payload digest, and the complete stored signed-evidence commitment (including signature bytes). It reconstructs the complete V2 event using the retained historical identity metadata and supplied original request, then requires the existing immutable LearningLedger::prepare result to be IdempotentReplay and exactly equal to the retained record.

This reuses existing canonical event identity. Candidate IDs are normalized by the existing ledger as well as the signing payload, so a permutation that the original append treats as equivalent remains equivalent. A candidate-set or other semantic change is rejected. An early implementation compared unnormalized request order; the new tests exposed it, and the final implementation uses the original canonicalizer. No new raw-order identity contract was invented.

Current trust rotation, signer revocation or source withdrawal does not erase historical facts. The new query does not validate a fresh signature against retired credentials, substitute a new signer, or reactivate a revoked dataset. Current training/use still requires the existing independent source, trust and ledger eligibility checks. A newly valid re-signature with a different evidence ID is deliberately not the original historical evidence.

## Patch and source identity

The frozen patch is evidence/ledger-historical-receipts.patch:

- SHA256 cb63fdec529bc96bc3dd8a1ea189b3e912eecc4937b86a89f1d4f3090286c8e0
- 31,360 bytes
- Five files, 778 inserted lines: 210 production implementation, 558 regression tests, 10 module/export lines.

The original source is canonical hepta-private-ci commit a679b4e66d102b004f54533893b50f3fa1d55a00. The isolated projection Git HEAD is 94d0db46c0ad45b1536b149dfe57da94cbb61a1d; it is a projection identity, not upstream ancestry. base-source.json records the Git blob and SHA256 of the 60 original source/context files. All original Ledger crate files also matched the already qualified private validation copy. That reduced validation workspace has dependencies based on 5a56dcd08da438ee17a79e60ba2001e04d3f7db6; it is not a claim that the whole current workspace was independently tested here.

The only modified existing files register the production child module, publicly export the two receipt types, and register a sibling regression-test module. Normal append, trust rotation, witness advancement, feature gates, dependency manifests and lockfiles are unchanged.

Final source SHA256:

| Path under codex-rs/hepta-learning-ledger/src | SHA256 |
| --- | --- |
| historical_append.rs | 0c15ee47e27f1b293e83545c436fd31a32be382d0a690053ca9b5fdfbe77db0b |
| historical_append_tests.rs | 677b27fa07b1f2284df2cf3235fab44ffa690eb4591a3fdbf67bf25b75e2218c |
| production.rs | dbeed43a3393711f4ffe757e5127f9937be6820153fbd8008f95a0ee08f46db6 |
| production_tests.rs | 79265ced3318e8405d9306043ecbabfe06ca3405fa272cacde75432c81ae8d70 |
| lib.rs | 72ab35b46c526d7d139787e178ff9d80e0d3b58b9e0fe0e33930cf5e4ed822a3 |

## Executed regression gate

Command:

    just test -p codex-hepta-learning-ledger --lib --locked --offline

Durable job 1a22a1b549a-ffbe-61f1 succeeded: 129 passed, 1 existing skipped/ignored item. All five added regressions passed against actual durable files, independent witness, root-activated trust and the original production writer. Test keys are qualification fixtures, never production issuer material.

The new tests cover:

1. A normal idempotent retry before expiry; failed normal retries after expiry; successful exact historical Decision/Outcome queries both before and after owner reopen; repeated queries with identical persistent bytes, snapshot and witness state.
2. Absent records, conflicting payloads, predecessor/type substitution, and canonical candidate permutations under the original event identity rules.
3. Every SignedLearningEvidenceV1 identity/signature dimension, plus a newly valid re-signature that must not match the original retained evidence.
4. A real read-only witness file that causes the typed writer to commit the Outcome and fail witness advancement. The live poisoned witness rejects both old-ACK and new-unACK queries. Reopening restores the previously witnessed Decision as ACK and the final Outcome as committed/unacknowledged. Expired retry and all queries leave ledger/witness bytes and sequence unchanged.
5. Real UnlearningAuthority withdrawal followed by a root-signed trust rotation revoking the original Generator/Observer. Historical receipts remain readable, the dataset remains ineligible, and new admission under revoked authority fails.

Earlier attempted runs and logs are retained: the first failed compile for one missing enum import; the next exposed the new test's incorrect raw candidate-order assumption. No earlier failed attempt is reported as passing.

## Lint and formatting

Scoped lint command:

    just fix -p codex-hepta-learning-ledger --allow-no-vcs --locked --offline

Durable job 1a22a1cb369-ffbe-61f3 succeeded. There were no production changes and no changes outside this patch. Clippy removed one redundant outcome.clone() at the test object's final consumption; the exact diff is evidence/test-clippy-fix.diff. Existing third-party curve25519-dalek warnings remain and are not represented as a zero-warning build.

Project just fmt and git diff --check succeeded in durable job 1a22a1e0c9b-ffbe-61f4. Formatting changed only the new implementation/test layouts. No tests were rerun after fix/fmt, following the repository workflow; the native integration owner is now testing these final bytes in the complete canonical checkout. ledger-freeze.json records the exact pre-test, post-lint and final hashes and evidence files.

## Native caller handoff and remaining scope

The Agentd owner adds explicit HistoricalDecision/HistoricalOutcome requests through the same bounded typed channel and the same selected production sink. The caller must preserve the original request/evidence/predecessor. Its reply must retain the historical state distinctly, including committed/unacknowledged. No caller may convert None or an historical receipt into new authorization.

Independent review of the native v3 source confirmed that configuration and run both compare Arc identity with the real production intuition sink; every Memory await occurs outside the synchronous writer mutex; native time is sampled in Unix milliseconds after acquiring that mutex; and witness failure is separated from acknowledgement. The root/native owner is responsible for the final integrated actor gate after importing this patch.

This closes a bounded confirmation gap, not all operational recovery: a confirmed unacknowledged commit still requires an existing authorized repair/admission path before it can become ACK. This patch does not widen qualification-only repair, create replacement signatures, authorize external-agent capture, provide an independent observer, establish useful learning, adopt a candidate or pay a Chain reward.
