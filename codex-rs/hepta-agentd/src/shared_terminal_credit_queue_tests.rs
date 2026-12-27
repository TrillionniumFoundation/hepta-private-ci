//! Exercise the actual queue boundary with short values and oversized owners.
//! This is a storage test; the receiver grants no ledger or signing authority.

use std::future::Future;
use std::task::Context;
use std::task::Waker;

use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
use codex_hepta_learning_ledger::finalize_credit_batch;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::*;

fn oversized_id(value: &str) -> StableId {
    let mut owned = String::with_capacity(/*capacity*/ 1 << 20);
    owned.push_str(value);
    assert!(owned.capacity() >= 1 << 20);
    let pointer = owned.as_ptr();
    let id = StableId::new(owned).expect("valid short ID");
    assert_eq!(id.as_str().as_ptr(), pointer);
    id
}

fn id_pointers(batch: &CreditAllocationBatchV1, evidence: &SignedLearningEvidenceV1) -> [usize; 7] {
    [
        &batch.batch_id,
        &batch.episode_id,
        &batch.outcome_id,
        &batch.allocator.principal_id,
        &batch.allocations[0].target_id,
        &evidence.evidence_id,
        &evidence.principal_id,
    ]
    .map(|id| id.as_str().as_ptr() as usize)
}

#[tokio::test]
async fn credit_queue_compacts_reserved_capacity_without_changing_signed_payloads() {
    for historical in [false, true] {
        let digest = Digest32::of_bytes(b"credit-queue-fixture");
        let mut allocations = Vec::with_capacity(/*capacity*/ 8192);
        allocations.push(CreditAllocationV1 {
            target_id: oversized_id("target"),
            credit: FixedQ32::from_raw(/*raw*/ 110),
        });
        assert!(allocations.capacity() >= 8192);
        let batch = CreditAllocationBatchV1 {
            batch_id: oversized_id("batch"),
            episode_id: oversized_id("episode"),
            outcome_id: oversized_id("outcome"),
            allocator: AuthenticatedPrincipalV1 {
                principal_id: oversized_id("allocator"),
                credential_chain_digest: digest,
                signing_key_digest: digest,
                scope_digest: digest,
                authority_epoch: 1,
                authenticated_at: 1,
                expires_at: 1000,
            },
            terminal_outcome: FixedQ32::from_raw(/*raw*/ 120),
            allocations,
            conservation_residual: FixedQ32::from_raw(/*raw*/ 10),
            support_digest: digest,
            finalized: true,
        };
        let finalized = finalize_credit_batch(batch.clone(), /*now*/ 50).expect("valid batch");
        let payload = credit_batch_signing_payload_v2(&batch, finalized.batch_digest);
        let evidence = SignedLearningEvidenceV1 {
            evidence_id: oversized_id("evidence"),
            principal_id: oversized_id("allocator"),
            role: LearningEvidenceRoleV1::CreditAllocator,
            trust_digest: digest,
            scope_digest: digest,
            objective_digest: digest,
            authority_epoch: 1,
            issued_at: 1,
            expires_at: 1000,
            payload_digest: Digest32::of_bytes(&payload),
            signature: [17; 64],
        };
        let previous_pointers = id_pointers(&batch, &evidence);
        let expected_batch = batch.clone();
        let expected_evidence = evidence.clone();
        let request = if historical {
            SharedTerminalRuntimeRequestV1::HistoricalCredit {
                ledger_binding_digest: digest,
                predecessor: digest,
                batch: Box::new(batch),
                evidence: Box::new(evidence),
            }
        } else {
            SharedTerminalRuntimeRequestV1::Credit {
                ledger_binding_digest: digest,
                predecessor: digest,
                batch: Box::new(batch),
                evidence: Box::new(evidence),
            }
        };
        let (sender, mut receiver) = mpsc::channel(/*buffer*/ 1);
        let handle = SharedTerminalRuntimeHandleV1 { sender };
        let mut pending = Box::pin(handle.call(request));
        assert!(
            pending
                .as_mut()
                .poll(&mut Context::from_waker(Waker::noop()))
                .is_pending()
        );
        let command = receiver.try_recv().expect("actual queued command");
        let (batch, evidence) = match &command.request {
            SharedTerminalRuntimeRequestV1::Credit {
                batch, evidence, ..
            }
            | SharedTerminalRuntimeRequestV1::HistoricalCredit {
                batch, evidence, ..
            } => (batch.as_ref(), evidence.as_ref()),
            _ => panic!("credit request retained"),
        };
        assert_eq!(batch.allocations.capacity(), 1);
        assert_eq!(batch, &expected_batch);
        assert_eq!(evidence, &expected_evidence);
        assert_eq!(
            credit_batch_signing_payload_v2(batch, finalized.batch_digest),
            payload
        );
        assert_eq!(evidence.signing_bytes(), expected_evidence.signing_bytes());
        for (before, after) in previous_pointers
            .into_iter()
            .zip(id_pointers(batch, evidence))
        {
            assert_ne!(
                before, after,
                "queue retained the caller's oversized String allocation"
            );
        }
        assert!(
            command
                .response
                .send(Err(SharedTerminalRuntimeErrorV1::NotReady))
                .is_ok()
        );
        assert!(matches!(
            pending.await,
            Err(SharedTerminalRuntimeErrorV1::NotReady)
        ));
    }
}
