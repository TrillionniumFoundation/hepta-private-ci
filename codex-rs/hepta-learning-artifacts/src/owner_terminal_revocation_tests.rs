//! Shared request preparation for terminal-history/revocation integration tests.
//! The notice, registry successor and CURRENT signature use the real owner path.

use super::*;

pub(super) fn prepared_revocation(
    service: &LearningArtifactOwnerService,
    dataset: &str,
    operation: &str,
    now: u64,
) -> (crate::DatasetRevocationRequest, SignedCurrentArtifactHeadV1) {
    let frontier = service.withdrawal_registry().snapshot();
    let notice = frontier
        .records()
        .iter()
        .find(|record| record.notice.dataset_digest == digest(dataset))
        .fixture("installed matching withdrawal notice");
    let request = crate::DatasetRevocationRequest {
        operation_id: id(operation),
        dataset_digest: digest(dataset),
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let prepared = service
        .prepare_dataset_revocation(&request, now)
        .fixture("prepare actual committed dataset relation");
    assert!(prepared.summary().appended > 0);
    let current = service
        .host
        .discover_current_head(now)
        .fixture("authenticate current head")
        .fixture("published current head");
    let mut successor = current.signed.clone();
    successor.witness.generation = current
        .signed
        .witness
        .generation
        .next()
        .fixture("revocation generation");
    successor.witness.predecessor_head_digest = current.signed.witness.head_digest;
    successor.witness.head_digest = prepared.summary().after_head;
    successor.witness.issued_at = now;
    successor.signature = key().sign(&successor.signing_bytes()).to_bytes();
    (request, successor)
}
