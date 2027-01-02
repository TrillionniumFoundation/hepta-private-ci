use std::time::Instant;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_memory::H7ArtifactSigner;
use codex_hepta_memory::H7QualificationRuntime;
use codex_hepta_memory::H7SignedArtifactTransition;
use codex_hepta_memory::H7TrajectoryEvent;
use pretty_assertions::assert_eq;

use super::FakeControl;
use super::TestFleet;
use super::admitted_release;
use super::config;
use crate::DurableReleaseTransaction;
use crate::H7H89ProductionGrantSigner;
use crate::H7H89ProductionGrantVerifier;
use crate::H7H89ProductionTransition;
use crate::ProductionMutationReceipt;
use crate::ProductionMutationStatus;
use crate::ReleaseTransactionKind;
use crate::ReleaseTransactionPhase;
use crate::SignedIntentStatus;
use crate::SignedSupervisorIntent;
use crate::Supervisor;
use crate::SupervisorError;
use crate::TickReport;
use crate::read_signed_intent;
use crate::release_transaction::read_release_transaction;

#[test]
fn authorized_signed_upgrade_queues_using_the_borrowed_agent_slot() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let source = admitted_release(&fleet, &fleet.first, "release-v1")?;
    let target = admitted_release(&fleet, &fleet.first, "release-v2")?;
    let now = Instant::now();
    let (mut supervisor, recovered) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    assert_eq!(recovered, TickReport::default());
    supervisor.start_release(&fleet.first, source.clone(), now)?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());

    let record = supervisor.record(&fleet.first)?;
    assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Running);
    let snapshot = supervisor.snapshot(&fleet.first).expect("running slot");
    let source_binding = fleet
        .registry
        .resolve_release_binding(&fleet.first, source.release_id())?;
    let target_binding = fleet
        .registry
        .resolve_release_binding(&fleet.first, target.release_id())?;

    // The H7 evidence and independent production authority are both valid.
    // FakeDriver models the ordinary drain without executing an agent process.
    let mut runtime = H7QualificationRuntime::new();
    let event = H7TrajectoryEvent::new(
        "production-trajectory",
        /*event_seq*/ 1,
        "reload",
        /*reward_bps*/ 100,
        /*safety_ok*/ true,
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        Sha256Digest::for_bytes(b"fence"),
    )
    .expect("valid trajectory event");
    runtime
        .append_trajectory_event(event)
        .expect("append event");
    runtime
        .evaluate_trajectory("production-trajectory")
        .expect("evaluate fixture");
    let artifact = runtime
        .propose_artifact(
            "artifact-production",
            "production-trajectory",
            /*generation*/ 1,
        )
        .expect("qualified artifact");
    let h7_signer =
        H7ArtifactSigner::from_seed("h7-signer", /*signer_epoch*/ 1, [7; 32]).expect("H7 signer");
    let envelope = h7_signer
        .sign(
            &artifact,
            /*ope*/ None,
            H7SignedArtifactTransition::Reload,
            /*expected_runtime_generation*/ 0,
            /*predecessor_artifact_sha256*/ None,
            /*issued_at_unix_seconds*/ 100,
            /*expires_at_unix_seconds*/ 200,
        )
        .expect("signed H7 envelope");
    let signer =
        H7H89ProductionGrantSigner::from_seed("operator", /*signer_epoch*/ 4, [9; 32])
            .expect("production signer");
    let authority_epoch = 3;
    let grant = signer
        .sign(
            &fleet.first,
            source.identity(),
            target.identity(),
            H7H89ProductionTransition::Upgrade,
            &envelope,
            snapshot.control_revision,
            record.lifecycle.generation,
            authority_epoch,
            /*issued_at_unix_seconds*/ 100,
            /*expires_at_unix_seconds*/ 200,
        )
        .expect("signed production grant");
    let verifier = H7H89ProductionGrantVerifier::new_with_h7_verifier(
        "operator",
        /*signer_epoch*/ 4,
        signer.verifying_key(),
        h7_signer.verifier(),
    )
    .expect("independently pinned verifier");
    let receipt = supervisor.apply_production_grant(
        &fleet.first,
        &grant,
        &envelope,
        &verifier,
        authority_epoch,
        /*now_unix_seconds*/ 150,
        now,
    )?;

    assert_eq!(
        receipt,
        ProductionMutationReceipt {
            grant_sha256: grant.digest().clone(),
            agent_id: fleet.first.to_string(),
            transition: H7H89ProductionTransition::Upgrade,
            source_release: source.identity().to_string(),
            target_release: target.identity().to_string(),
            control_revision: snapshot.control_revision + 1,
            status: ProductionMutationStatus::Queued,
            production_authority: true,
            external_effects: true,
            operator_acceptance: true,
            promotion: true,
        }
    );
    let expected_intent = SignedSupervisorIntent::new(
        grant.digest().clone(),
        fleet.first.to_string(),
        H7H89ProductionTransition::Upgrade,
        source.identity(),
        target.identity(),
        snapshot.control_revision,
        record.lifecycle.generation,
        authority_epoch,
        SignedIntentStatus::Queued,
    )
    .expect("queued intent");
    assert_eq!(
        read_signed_intent(record.layout.run_root()).expect("durable intent"),
        Some(expected_intent)
    );
    let expected_transaction = DurableReleaseTransaction::new(
        fleet.first.to_string(),
        ReleaseTransactionKind::Upgrade,
        source.identity(),
        target.identity(),
        snapshot.previous_release,
        Some(source_binding),
        Some(target_binding),
        record.release_state.generation,
        record.lifecycle.generation,
    )
    .expect("prepared transaction")
    .with_authority(grant.digest().clone(), authority_epoch)
    .expect("bound authority")
    .with_phase(ReleaseTransactionPhase::Draining)
    .expect("draining phase");
    assert_eq!(
        read_release_transaction(record.layout.run_root()).expect("durable transaction"),
        Some(expected_transaction)
    );
    let queued = supervisor.snapshot(&fleet.first).expect("slot restored");
    assert_eq!(queued.active_release, Some(source.identity().to_string()));
    assert_eq!(queued.control_revision, receipt.control_revision);
    assert!(queued.release_change_pending);
    assert_eq!(control.counts(&fleet.first), (1, 0, 0));
    assert_eq!(control.spawn_count(&fleet.first), 1);
    Ok(())
}
