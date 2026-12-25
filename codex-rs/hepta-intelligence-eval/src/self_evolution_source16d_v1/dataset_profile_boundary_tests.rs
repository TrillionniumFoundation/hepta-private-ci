use super::dataset_membership::verify_dataset_snapshot_receipt_against_ledger_v3 as verify_source16d;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::CandidateSetCompleteness;
use codex_hepta_learning_ledger::DatasetFreezeRequestV1;
use codex_hepta_learning_ledger::DatasetReceiptError;
use codex_hepta_learning_ledger::EpisodeDecision;
use codex_hepta_learning_ledger::LearningLedger;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::freeze_dataset_receipt_v3;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_against_ledger_v3 as verify_current;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("synthetic fixture id")
}
// Match the original Source16d ingress data model without fabricating a
// Current authenticated decision/outcome or an authority-bearing admission.
fn fixture() -> (DatasetFreezeRequestV1, LedgerSnapshot) {
    let mut ledger = LearningLedger::new();
    ledger
        .append(LedgerEvent::Decision(EpisodeDecision {
            record_id: id("source-decision"),
            episode_id: id("source-episode"),
            objective_digest: digest("objective"),
            policy_id: id("source-policy"),
            candidate_ids: vec![id("observed-action"), id("abstain")],
            selected_candidate_id: id("observed-action"),
            selected_propensity: ProbabilityQ32::ONE,
            completeness: CandidateSetCompleteness::Complete,
            support_digest: digest("synthetic-source-support"),
        }))
        .expect("original legacy decision");
    let snapshot = ledger.snapshot();
    let request = DatasetFreezeRequestV1 {
        snapshot_id: id("historical-dataset"),
        producer: AuthenticatedPrincipalV1 {
            principal_id: id("historical-producer"),
            credential_chain_digest: digest("credential"),
            signing_key_digest: digest("signing-key"),
            scope_digest: digest("scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 100,
        },
        ledger_head_digest: snapshot.head_digest,
        objective_digest: digest("objective"),
        eligible_frontier: 1,
        outcome_watermark: 50,
        correction_cut_digest: digest("corrections"),
        revocation_cut_digest: digest("revocations"),
        inclusion_policy_digest: digest("inclusion"),
        source_record_digests: snapshot
            .records()
            .iter()
            .map(|row| row.event_digest)
            .collect(),
        pending_outcomes: 0,
        censored_outcomes: 0,
    };
    (request, snapshot)
}
#[test]
fn historical_membership_does_not_satisfy_current_authenticated_projection() {
    let (request, snapshot) = fixture();
    let original = snapshot.clone();
    let receipt = freeze_dataset_receipt_v3(request, 70).expect("original Source16d receipt");
    assert_eq!(verify_source16d(&receipt, &snapshot, 70), Ok(()));
    assert_eq!(
        verify_current(&receipt, &snapshot, 70),
        Err(DatasetReceiptError::LedgerSourceSetMismatch)
    );
    assert_eq!(snapshot, original);
    assert!(!receipt.snapshot.authority.grants_any());
}
#[test]
fn historical_membership_still_requires_exact_head_frontier_sources_and_receipt() {
    let (request, snapshot) = fixture();
    let mut wrong_head = request.clone();
    wrong_head.ledger_head_digest = digest("another-ledger-head");
    let wrong_head = freeze_dataset_receipt_v3(wrong_head, 70).expect("self-consistent receipt");
    assert_eq!(
        verify_source16d(&wrong_head, &snapshot, 70),
        Err(DatasetReceiptError::LedgerHeadMismatch)
    );
    let mut absent_source = request.clone();
    absent_source.source_record_digests = vec![digest("absent-ledger-record")];
    let absent_source =
        freeze_dataset_receipt_v3(absent_source, 70).expect("self-consistent receipt");
    assert_eq!(
        verify_source16d(&absent_source, &snapshot, 70),
        Err(DatasetReceiptError::LedgerSourceSetMismatch)
    );
    let mut future_frontier = request.clone();
    future_frontier.eligible_frontier = 2;
    let future_frontier =
        freeze_dataset_receipt_v3(future_frontier, 70).expect("self-consistent receipt");
    assert_eq!(
        verify_source16d(&future_frontier, &snapshot, 70),
        Err(DatasetReceiptError::InvalidFrontier)
    );
    let mut changed_receipt = freeze_dataset_receipt_v3(request, 70).expect("original receipt");
    changed_receipt.snapshot.outcome_watermark += 1;
    assert_eq!(
        verify_source16d(&changed_receipt, &snapshot, 70),
        Err(DatasetReceiptError::DigestMismatch)
    );
}
