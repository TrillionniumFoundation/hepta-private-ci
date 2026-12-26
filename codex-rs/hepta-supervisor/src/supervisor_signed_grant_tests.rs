use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_memory::H7ArtifactSigner;
use codex_hepta_memory::H7QualificationRuntime;
use codex_hepta_memory::H7SignedArtifactEnvelope;
use codex_hepta_memory::H7SignedArtifactTransition;
use codex_hepta_memory::H7TrajectoryEvent;
use pretty_assertions::assert_eq;

use super::FakeControl;
use super::FakeDriver;
use super::Supervisor;
use super::TestFleet;
use super::admitted_release;
use super::config;
use super::finish_release_drain;
use crate::AgentRelease;
use crate::SupervisorError;
use crate::TickReport;
use crate::release_transaction::DurableReleaseTransaction;
use crate::release_transaction::ReleaseTransactionKind;
use crate::release_transaction::ReleaseTransactionPhase;
use crate::release_transaction::read_release_transaction;
use crate::runtime::ReleaseChange;
use crate::runtime::ReleaseChangePhase;
use crate::signed_authority::H7H89ProductionGrant;
use crate::signed_authority::H7H89ProductionGrantSigner;
use crate::signed_authority::H7H89ProductionGrantVerifier;
use crate::signed_authority::H7H89ProductionTransition;
use crate::signed_authority::ProductionMutationReceipt;
use crate::signed_authority::ProductionMutationStatus;
use crate::signed_intent::SignedIntentStatus;
use crate::signed_intent::read_intent;

const AUTHORITY_EPOCH: u64 = 1;
const NOW_UNIX_SECONDS: u64 = 150;

struct SignedOperation {
    grant: H7H89ProductionGrant,
    envelope: H7SignedArtifactEnvelope,
    verifier: H7H89ProductionGrantVerifier,
}

fn signed_operation(
    supervisor: &Supervisor<FakeDriver>,
    agent_id: &AgentId,
    source: &AgentRelease,
    target: &AgentRelease,
    transition: H7H89ProductionTransition,
) -> Result<SignedOperation, SupervisorError> {
    let mut runtime = H7QualificationRuntime::new();
    let event = H7TrajectoryEvent::new(
        "signed-grant-trajectory",
        /*event_seq*/ 1,
        "release-ready",
        /*reward_bps*/ 100,
        /*safety_ok*/ true,
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        Sha256Digest::for_bytes(b"signed-grant-fixture-fence"),
    )
    .expect("valid trajectory event");
    runtime
        .append_trajectory_event(event)
        .expect("append event");
    runtime
        .evaluate_trajectory("signed-grant-trajectory")
        .expect("evaluate trajectory");
    let artifact_v1 = runtime
        .propose_artifact(
            "signed-grant-artifact-v1",
            "signed-grant-trajectory",
            /*generation*/ 1,
        )
        .expect("artifact v1");
    let artifact_v2 = runtime
        .propose_artifact(
            "signed-grant-artifact-v2",
            "signed-grant-trajectory",
            /*generation*/ 2,
        )
        .expect("artifact v2");
    let (artifact, h7_transition, runtime_generation, predecessor) = match transition {
        H7H89ProductionTransition::Upgrade => (
            &artifact_v2,
            H7SignedArtifactTransition::Reload,
            1,
            artifact_v1.body_sha256.clone(),
        ),
        H7H89ProductionTransition::Rollback => (
            &artifact_v1,
            H7SignedArtifactTransition::Rollback,
            2,
            artifact_v2.body_sha256.clone(),
        ),
    };
    let h7_signer = H7ArtifactSigner::from_seed(
        "signed-grant-h7-authority",
        /*signer_epoch*/ 1,
        /*seed*/ [7; 32],
    )
    .expect("H7 signer");
    let envelope = h7_signer
        .sign(
            artifact,
            /*ope*/ None,
            h7_transition,
            runtime_generation,
            Some(predecessor),
            /*issued_at_unix_seconds*/ 100,
            /*expires_at_unix_seconds*/ 200,
        )
        .expect("signed H7 envelope");
    let signer = H7H89ProductionGrantSigner::from_seed(
        "signed-grant-production-authority",
        /*signer_epoch*/ 1,
        /*seed*/ [9; 32],
    )
    .expect("production signer");
    let verifier = H7H89ProductionGrantVerifier::new_with_h7_verifier(
        signer.signer_id(),
        signer.signer_epoch(),
        signer.verifying_key(),
        h7_signer.verifier(),
    )
    .expect("independently pinned verifiers");
    let record = supervisor.record(agent_id)?;
    let snapshot = supervisor.snapshot(agent_id).expect("agent slot");
    let grant = signer
        .sign(
            agent_id,
            source.identity(),
            target.identity(),
            transition,
            &envelope,
            snapshot.control_revision,
            record.lifecycle.generation,
            AUTHORITY_EPOCH,
            /*issued_at_unix_seconds*/ 100,
            /*expires_at_unix_seconds*/ 200,
        )
        .expect("signed production grant");
    Ok(SignedOperation {
        grant,
        envelope,
        verifier,
    })
}

#[test]
fn signed_upgrade_and_rollback_use_the_owned_slot() -> Result<(), SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    let release_v1 = admitted_release(&fleet, &fleet.first, "signed-release-v1")?;
    let release_v2 = admitted_release(&fleet, &fleet.first, "signed-release-v2")?;
    supervisor.start_release(&fleet.first, release_v1.clone(), now)?;
    supervisor.start_release(
        &fleet.second,
        admitted_release(&fleet, &fleet.second, "signed-peer-release")?,
        now,
    )?;
    control.set_healthy(&fleet.first);
    control.set_healthy(&fleet.second);
    assert_eq!(supervisor.tick(now), TickReport::default());
    let peer_before = supervisor.snapshot(&fleet.second).expect("peer snapshot");
    let peer_spawns = control.spawn_count(&fleet.second);

    for (source, target, transition, terminal_status) in [
        (
            &release_v1,
            &release_v2,
            H7H89ProductionTransition::Upgrade,
            ProductionMutationStatus::Committed,
        ),
        (
            &release_v2,
            &release_v1,
            H7H89ProductionTransition::Rollback,
            ProductionMutationStatus::RolledBack,
        ),
    ] {
        supervisor.preflight_upgrade(&fleet.first, target)?;
        let operation = signed_operation(&supervisor, &fleet.first, source, target, transition)?;
        let before = supervisor.snapshot(&fleet.first).expect("source snapshot");
        let receipt = supervisor.apply_production_grant(
            &fleet.first,
            &operation.grant,
            &operation.envelope,
            &operation.verifier,
            AUTHORITY_EPOCH,
            NOW_UNIX_SECONDS,
            now,
        )?;
        let mut expected_receipt = ProductionMutationReceipt {
            grant_sha256: operation.grant.digest().clone(),
            agent_id: fleet.first.to_string(),
            transition,
            source_release: source.identity().to_string(),
            target_release: target.identity().to_string(),
            control_revision: before.control_revision + 1,
            status: ProductionMutationStatus::Queued,
            production_authority: true,
            external_effects: true,
            operator_acceptance: true,
            promotion: true,
        };
        assert_eq!(receipt, expected_receipt);
        let queued = supervisor
            .production_mutation_state(&fleet.first)?
            .expect("queued durable mutation");
        assert_eq!(queued.receipt, expected_receipt);
        let record = supervisor.record(&fleet.first)?;
        let intent = read_intent(record.layout.run_root())
            .expect("read queued intent")
            .expect("queued intent");
        assert_eq!(intent.status, SignedIntentStatus::Queued);
        let transaction = read_release_transaction(record.layout.run_root())
            .expect("read release journal")
            .expect("draining release journal");
        assert_eq!(transaction.phase, ReleaseTransactionPhase::Draining);
        assert_eq!(
            transaction.grant_sha256.as_ref(),
            Some(operation.grant.digest())
        );
        assert_eq!(
            queued.release_transaction_sha256,
            Some(transaction.transaction_sha256)
        );
        assert_eq!(control.counts(&fleet.first), (1, 0, 0));
        let queued_snapshot = supervisor.snapshot(&fleet.first).expect("slot reinserted");
        assert_eq!(queued_snapshot.control_revision, receipt.control_revision);
        assert_eq!(
            queued_snapshot.active_release.as_deref(),
            Some(source.identity())
        );

        finish_release_drain(&mut supervisor, &control, &fleet.first, now);
        control.set_healthy(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
        expected_receipt.status = terminal_status;
        assert_eq!(
            supervisor
                .production_mutation_state(&fleet.first)?
                .expect("terminal durable mutation")
                .receipt,
            expected_receipt
        );
        let expected_phase = match transition {
            H7H89ProductionTransition::Upgrade => ReleaseTransactionPhase::Committed,
            H7H89ProductionTransition::Rollback => ReleaseTransactionPhase::RolledBack,
        };
        assert_eq!(
            read_release_transaction(record.layout.run_root())
                .expect("read terminal journal")
                .expect("terminal journal")
                .phase,
            expected_phase
        );
        let terminal = supervisor
            .snapshot(&fleet.first)
            .expect("terminal snapshot");
        assert_eq!(terminal.active_release.as_deref(), Some(target.identity()));
        assert_eq!(
            terminal.previous_release.as_deref(),
            Some(source.identity())
        );
        assert!(!terminal.release_change_pending);
    }

    let peer_after = supervisor.snapshot(&fleet.second).expect("peer snapshot");
    assert_eq!(peer_after.process_system_id, peer_before.process_system_id);
    assert_eq!(peer_after.spawn_generation, peer_before.spawn_generation);
    assert_eq!(peer_after.control_revision, peer_before.control_revision);
    assert_eq!(peer_after.active_release, peer_before.active_release);
    assert_eq!(control.spawn_count(&fleet.second), peer_spawns);
    assert_eq!(control.counts(&fleet.second), (0, 0, 0));
    assert_eq!(control.spawn_count(&fleet.first), 3);
    Ok(())
}

#[derive(Clone, Copy, Debug)]
enum PreflightBlock {
    RestartPending,
    ReleaseChangePending,
    TransactionPending,
    NotRunning,
    StaleRuntime,
    MissingRuntime,
}

#[test]
fn signed_grant_retains_preflight_rejections_before_intent() -> Result<(), SupervisorError> {
    for block in [
        PreflightBlock::RestartPending,
        PreflightBlock::ReleaseChangePending,
        PreflightBlock::TransactionPending,
        PreflightBlock::NotRunning,
        PreflightBlock::StaleRuntime,
        PreflightBlock::MissingRuntime,
    ] {
        let fleet = TestFleet::new()?;
        let control = FakeControl::default();
        let now = Instant::now();
        let (mut supervisor, _) =
            Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
        let source = admitted_release(&fleet, &fleet.first, "blocked-source")?;
        let target = admitted_release(&fleet, &fleet.first, "blocked-target")?;
        supervisor.start_release(&fleet.first, source.clone(), now)?;
        control.set_healthy(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
        let record = supervisor.record(&fleet.first)?;
        match block {
            PreflightBlock::NotRunning => {
                fleet.registry.compare_and_transition(
                    &fleet.first,
                    record.lifecycle.generation,
                    AgentLifecycle::Draining,
                )?;
            }
            PreflightBlock::TransactionPending => {
                let transaction = DurableReleaseTransaction::new(
                    fleet.first.to_string(),
                    ReleaseTransactionKind::Upgrade,
                    source.identity(),
                    target.identity(),
                    /*rollback_predecessor*/ None,
                    Some(
                        fleet
                            .registry
                            .resolve_release_binding(&fleet.first, source.release_id())?,
                    ),
                    Some(
                        fleet
                            .registry
                            .resolve_release_binding(&fleet.first, target.release_id())?,
                    ),
                    record.release_state.generation,
                    record.lifecycle.generation,
                )
                .expect("valid pending release transaction");
                supervisor
                    .slots
                    .get_mut(&fleet.first)
                    .expect("slot")
                    .release_transaction = Some(transaction);
            }
            PreflightBlock::RestartPending => {
                supervisor
                    .slots
                    .get_mut(&fleet.first)
                    .expect("slot")
                    .restart_pending = true;
            }
            PreflightBlock::ReleaseChangePending => {
                supervisor
                    .slots
                    .get_mut(&fleet.first)
                    .expect("slot")
                    .release_change = Some(ReleaseChange {
                    origin: source.clone(),
                    target: target.clone(),
                    prior_previous: None,
                    phase: ReleaseChangePhase::WaitingForTargetExit,
                    explicit_rollback: false,
                });
            }
            PreflightBlock::StaleRuntime => {
                supervisor
                    .slots
                    .get_mut(&fleet.first)
                    .expect("slot")
                    .runtime
                    .as_mut()
                    .expect("runtime")
                    .generation += 1;
            }
            PreflightBlock::MissingRuntime => {
                supervisor
                    .slots
                    .get_mut(&fleet.first)
                    .expect("slot")
                    .runtime = None;
            }
        }
        let operation = signed_operation(
            &supervisor,
            &fleet.first,
            &source,
            &target,
            H7H89ProductionTransition::Upgrade,
        )?;
        let before = supervisor.snapshot(&fleet.first).expect("source snapshot");
        let record_before = supervisor.record(&fleet.first)?;
        let journal_before = read_release_transaction(record_before.layout.run_root())
            .expect("read original journal");
        let error = supervisor
            .apply_production_grant(
                &fleet.first,
                &operation.grant,
                &operation.envelope,
                &operation.verifier,
                AUTHORITY_EPOCH,
                NOW_UNIX_SECONDS,
                now,
            )
            .expect_err("state gate must reject");
        match block {
            PreflightBlock::RestartPending
            | PreflightBlock::ReleaseChangePending
            | PreflightBlock::TransactionPending => assert!(matches!(
                error,
                SupervisorError::ReleaseChangePending(agent_id) if agent_id == fleet.first
            )),
            PreflightBlock::NotRunning | PreflightBlock::MissingRuntime => {
                assert!(matches!(error, SupervisorError::Invalid(_)));
            }
            PreflightBlock::StaleRuntime => assert!(matches!(
                error,
                SupervisorError::GenerationFence { agent_id, runtime, registry }
                    if agent_id == fleet.first
                        && runtime == record_before.lifecycle.generation + 1
                        && registry == record_before.lifecycle.generation
            )),
        }
        let after = supervisor
            .snapshot(&fleet.first)
            .expect("rejected slot reinserted");
        assert_eq!(after.control_revision, before.control_revision);
        assert_eq!(after.process_system_id, before.process_system_id);
        assert_eq!(after.active_release, before.active_release);
        assert_eq!(after.restart_pending, before.restart_pending);
        assert_eq!(after.release_change_pending, before.release_change_pending);
        assert_eq!(
            supervisor.record(&fleet.first)?.lifecycle.generation,
            record_before.lifecycle.generation
        );
        assert!(
            supervisor
                .production_mutation_state(&fleet.first)?
                .is_none()
        );
        assert!(
            read_intent(record_before.layout.run_root())
                .expect("read absent intent")
                .is_none()
        );
        assert_eq!(
            read_release_transaction(record_before.layout.run_root()).expect("unchanged journal"),
            journal_before
        );
        assert_eq!(control.counts(&fleet.first), (0, 0, 0));
        assert_eq!(control.spawn_count(&fleet.first), 1);
    }
    Ok(())
}

#[path = "supervisor_signed_grant_outcome_tests.rs"]
mod outcome;
