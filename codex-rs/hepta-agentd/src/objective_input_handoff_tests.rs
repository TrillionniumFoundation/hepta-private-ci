//! Synthetic owner association controls; no live AuthBus or native ACK claim.
use super::*;
use crate::AgentdIntelligenceAdmittedOutcomeV1;
use crate::intelligence_product::synthetic_handoff_fixture;
use crate::intuition_policy_service::finish_canonical_admission;

fn owner(identity: &AgentdIdentity) -> AgentdObjectiveInputOwnerV1 {
    AgentdObjectiveInputOwnerV1::new(
        identity.agent_id.clone(),
        identity.spawn_generation,
        ObjectiveInputCapacityV1 {
            maximum_records: 1,
            maximum_objective_bytes: 1_048_576,
        },
    )
    .expect("owner")
}

fn admitted(outcome: AgentdIntelligenceAdmittedOutcomeV1) -> CanonicalIntuitionAdmissionV2 {
    finish_canonical_admission(Ok(outcome), /*policy_receipt*/ None)
        .expect("explicit compatibility; not a production qualification")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_handoff_retains_the_exact_parent_and_actual_admitted_tuple() {
    let (_directory, identity, record, publication, outcome) = synthetic_handoff_fixture().await;
    let owner = owner(&identity);
    owner
        .observe(&identity, record.snapshot.generation, &record, &publication)
        .expect("observe");
    let before = owner
        .get(&record.snapshot.run_id)
        .expect("lookup")
        .expect("parent");
    assert!(before.canonical_handoff().is_none());
    let admission = admitted(outcome);
    owner
        .observe_canonical_handoff(&identity, &record, &publication, &admission)
        .expect("associate");
    let after = owner
        .get(&record.snapshot.run_id)
        .expect("lookup")
        .expect("parent");
    assert_eq!(after.record(), before.record());
    assert_eq!(after.observation_digest(), before.observation_digest());
    assert!(before.canonical_handoff().is_none());
    let handoff = after.canonical_handoff().expect("associated source");
    let payload: serde_json::Value =
        serde_json::from_slice(handoff.payload_bytes()).expect("payload");
    let (prepared, receipt) = admission.ready().expect("ready");
    assert_eq!(
        payload["snapshot"],
        serde_json::to_value(prepared.run_snapshot()).expect("snapshot")
    );
    assert_eq!(
        payload["attachment"],
        serde_json::to_value(prepared.context_attachment()).expect("attachment")
    );
    assert_eq!(
        payload["run_receipt"],
        serde_json::json!({
            "run_id": receipt.run_id, "revision": receipt.revision, "phase": "context_attached",
            "context_digest": receipt.context_digest,
            "compilation_receipt_digest": receipt.compilation_receipt_digest,
            "authority_epoch": receipt.authority_epoch, "generation": receipt.generation,
            "fence_digest": receipt.fence_digest, "deadline_ms": receipt.deadline_ms,
            "cancel_reason": receipt.cancel_reason, "cancel_ack_deadline_ms": receipt.cancel_ack_deadline_ms,
            "terminal_observed": receipt.terminal_observed, "idempotent": receipt.idempotent,
        })
    );
    assert_eq!(
        payload["objective_observation_digest"],
        before.observation_digest().to_string()
    );
    assert_eq!(payload["owner"], identity.agent_id.as_str());
    assert_eq!(payload["spawn_generation"], identity.spawn_generation);
    assert_ne!(identity.spawn_generation, receipt.generation);
    assert!(payload["admission_policy_binding_digest"].is_null());
    assert!(payload["policy_service_receipt_digest"].is_null());
    assert_eq!(handoff.authority(), AuthorityPosture::DENY_ALL);
    assert!(handoff.payload_bytes().len() <= 8192);
    assert_eq!(
        handoff.digest(),
        Digest32::of_parts(&[
            b"hepta.agentd.observed-canonical-handoff.v1",
            before.observation_digest().as_array(),
            handoff.payload_bytes(),
        ])
    );
    owner
        .observe_canonical_handoff(&identity, &record, &publication, &admission)
        .expect("exact replay");
    assert_eq!(
        owner.get(&record.snapshot.run_id).expect("lookup"),
        Some(after.clone())
    );
    assert_eq!(
        owner.take(&record.snapshot.run_id).expect("drain"),
        Some(after)
    );
    owner
        .observe_canonical_handoff(&identity, &record, &publication, &admission)
        .expect("missing parent");
    assert!(
        owner
            .get(&record.snapshot.run_id)
            .expect("lookup")
            .is_none()
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_handoff_rejects_changed_publication_and_all_malformed_admission_prefixes() {
    let (_directory, identity, record, publication, outcome) = synthetic_handoff_fixture().await;
    let owner = owner(&identity);
    owner
        .observe(&identity, record.snapshot.generation, &record, &publication)
        .expect("observe");
    let before = owner
        .get(&record.snapshot.run_id)
        .expect("lookup")
        .expect("parent");
    let admission = admitted(outcome.clone());
    let mut changed = publication.clone();
    changed.record_digest = Digest32::of_bytes(b"changed record");
    assert!(
        owner
            .observe_canonical_handoff(&identity, &record, &changed, &admission)
            .is_err()
    );
    let mut changed_record = record.clone();
    changed_record.snapshot.model_tuple_digest =
        Digest32::of_bytes(b"changed original model table");
    assert!(
        owner
            .observe_canonical_handoff(&identity, &changed_record, &publication, &admission)
            .is_err()
    );
    for case in 0..7 {
        let mut invalid = outcome.clone();
        let AgentdIntelligenceAdmittedOutcomeV1::Ready {
            prepared,
            run_receipt,
        } = &mut invalid
        else {
            panic!("ready fixture");
        };
        match case {
            0 => run_receipt.revision = 0,
            1 => run_receipt.phase = RunPhase::Dispatched,
            2 => run_receipt.generation += 1,
            3 => run_receipt.context_digest = Some("foreign context".to_string()),
            4 => run_receipt.terminal_observed = true,
            5 => run_receipt.cancel_reason = Some("cancelled".to_string()),
            6 => prepared.envelope.context_receipt_digest = Digest32::of_bytes(b"foreign envelope"),
            _ => unreachable!(),
        }
        assert!(
            owner
                .observe_canonical_handoff(&identity, &record, &publication, &admitted(invalid),)
                .is_err()
        );
        assert_eq!(
            owner.get(&record.snapshot.run_id).expect("lookup"),
            Some(before.clone())
        );
    }
    for outcome in [
        AgentdIntelligenceAdmittedOutcomeV1::Abstained,
        AgentdIntelligenceAdmittedOutcomeV1::SlowPath,
    ] {
        owner
            .observe_canonical_handoff(&identity, &record, &publication, &admitted(outcome))
            .expect("non-ready has no handoff");
        assert_eq!(
            owner.get(&record.snapshot.run_id).expect("lookup"),
            Some(before.clone())
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_handoff_keeps_the_first_receipt_when_a_retry_changes_metadata() {
    let (_directory, identity, record, publication, outcome) = synthetic_handoff_fixture().await;
    let owner = owner(&identity);
    owner
        .observe(&identity, record.snapshot.generation, &record, &publication)
        .expect("observe");
    owner
        .observe_canonical_handoff(&identity, &record, &publication, &admitted(outcome.clone()))
        .expect("associate");
    let first = owner.get(&record.snapshot.run_id).expect("lookup");
    let mut changed = outcome;
    let AgentdIntelligenceAdmittedOutcomeV1::Ready { run_receipt, .. } = &mut changed else {
        panic!("ready fixture");
    };
    run_receipt.idempotent = !run_receipt.idempotent;
    assert!(
        owner
            .observe_canonical_handoff(&identity, &record, &publication, &admitted(changed),)
            .is_err()
    );
    assert_eq!(owner.get(&record.snapshot.run_id).expect("lookup"), first);
}
