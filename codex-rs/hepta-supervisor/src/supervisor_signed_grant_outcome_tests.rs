use std::time::Instant;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::ReleaseId;
use pretty_assertions::assert_eq;

use super::AUTHORITY_EPOCH;
use super::FakeControl;
use super::FakeDriver;
use super::NOW_UNIX_SECONDS;
use super::SignedOperation;
use super::Supervisor;
use super::TestFleet;
use super::admitted_release;
use super::config;
use super::finish_release_drain;
use super::signed_operation;
use crate::AgentRelease;
use crate::ControlRuntimePhase;
use crate::SupervisorError;
use crate::TickReport;
use crate::release_transaction::ReleaseTransactionPhase;
use crate::release_transaction::read_release_transaction;
use crate::signed_authority::H7H89ProductionTransition;
use crate::signed_intent::SignedIntentError;
use crate::signed_intent::SignedIntentStatus;
use crate::signed_intent::read_intent;
use crate::signed_intent::write_intent;
use crate::supervisor::SignedGrantAdmission;

struct RunningGrant {
    fleet: TestFleet,
    control: FakeControl,
    supervisor: Supervisor<FakeDriver>,
    now: Instant,
    operation: SignedOperation,
}

fn running_grant(transition: H7H89ProductionTransition) -> Result<RunningGrant, SupervisorError> {
    let fleet = TestFleet::new()?;
    let control = FakeControl::default();
    let now = Instant::now();
    let (mut supervisor, _) =
        Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
    let first = admitted_release(&fleet, &fleet.first, "outcome-source")?;
    let second = admitted_release(&fleet, &fleet.first, "outcome-target")?;
    supervisor.start_release(&fleet.first, first.clone(), now)?;
    control.set_healthy(&fleet.first);
    assert_eq!(supervisor.tick(now), TickReport::default());
    if transition == H7H89ProductionTransition::Rollback {
        let upgrade = signed_operation(
            &supervisor,
            &fleet.first,
            &first,
            &second,
            H7H89ProductionTransition::Upgrade,
        )?;
        supervisor.apply_production_grant(
            &fleet.first,
            &upgrade.grant,
            &upgrade.envelope,
            &upgrade.verifier,
            AUTHORITY_EPOCH,
            NOW_UNIX_SECONDS,
            now,
        )?;
        finish_release_drain(&mut supervisor, &control, &fleet.first, now);
        control.set_healthy(&fleet.first);
        assert_eq!(supervisor.tick(now), TickReport::default());
    }
    let (source, target) = match transition {
        H7H89ProductionTransition::Upgrade => (&first, &second),
        H7H89ProductionTransition::Rollback => (&second, &first),
    };
    let operation = signed_operation(&supervisor, &fleet.first, source, target, transition)?;
    Ok(RunningGrant {
        fleet,
        control,
        supervisor,
        now,
        operation,
    })
}

#[derive(Clone, Copy, Debug)]
enum QueuedPublication {
    NotPublished,
    Published,
}

#[derive(Clone, Copy, Debug)]
enum PreparedPublication {
    NotPublished,
    Published,
}

#[derive(Clone, Copy, Debug)]
enum RecoveryPersistence {
    Stored,
    Unavailable,
}

#[test]
fn queued_write_errors_preserve_recovery_and_live_evidence() -> Result<(), SupervisorError> {
    for transition in [
        H7H89ProductionTransition::Upgrade,
        H7H89ProductionTransition::Rollback,
    ] {
        for (publication, recovery) in [
            (QueuedPublication::NotPublished, RecoveryPersistence::Stored),
            (QueuedPublication::Published, RecoveryPersistence::Stored),
            (
                QueuedPublication::NotPublished,
                RecoveryPersistence::Unavailable,
            ),
            (
                QueuedPublication::Published,
                RecoveryPersistence::Unavailable,
            ),
        ] {
            let RunningGrant {
                fleet,
                control,
                mut supervisor,
                now,
                operation,
            } = running_grant(transition)?;
            let before = supervisor.snapshot(&fleet.first).expect("running snapshot");
            let peer = supervisor.snapshot(&fleet.second).expect("peer snapshot");
            let counts = control.counts(&fleet.first);
            let spawns = control.spawn_count(&fleet.first);
            let record = supervisor.record(&fleet.first)?;
            let mut writes = Vec::new();
            let mut prepared = None;
            let mut journal_at_queue = None;
            let error = supervisor
                .apply_production_grant_with_writer(
                    SignedGrantAdmission {
                        agent_id: &fleet.first,
                        grant: &operation.grant,
                        h7_envelope: &operation.envelope,
                        verifier: &operation.verifier,
                        expected_authority_epoch: AUTHORITY_EPOCH,
                        now_unix_seconds: NOW_UNIX_SECONDS,
                        now,
                    },
                    |run_root, intent| {
                        writes.push(intent.status);
                        match intent.status {
                            SignedIntentStatus::Prepared => {
                                prepared = Some(intent.clone());
                                write_intent(run_root, intent)
                            }
                            SignedIntentStatus::Queued => {
                                assert_eq!(
                                    control.counts(&fleet.first),
                                    (counts.0 + 1, counts.1, counts.2)
                                );
                                let journal = read_release_transaction(run_root)
                                    .expect("read effect journal")
                                    .expect("effect journal");
                                assert_eq!(journal.phase, ReleaseTransactionPhase::Draining);
                                assert_eq!(
                                    journal.grant_sha256.as_ref(),
                                    Some(operation.grant.digest())
                                );
                                journal_at_queue = Some(journal);
                                if let QueuedPublication::Published = publication {
                                    write_intent(run_root, intent)?;
                                }
                                Err(SignedIntentError::Io(std::io::Error::other(
                                    "queued fixture error",
                                )))
                            }
                            SignedIntentStatus::RecoveryRequired => match recovery {
                                RecoveryPersistence::Stored => write_intent(run_root, intent),
                                RecoveryPersistence::Unavailable => Err(SignedIntentError::Io(
                                    std::io::Error::other("recovery fixture error"),
                                )),
                            },
                            SignedIntentStatus::Committed
                            | SignedIntentStatus::RolledBack
                            | SignedIntentStatus::Aborted => panic!("unexpected terminal write"),
                        }
                    },
                )
                .expect_err("ambiguous queue persistence must not return an accepted receipt");
            assert!(
                matches!(error, SupervisorError::SignedMutationIndeterminate(id) if id == fleet.first)
            );
            assert_eq!(
                writes,
                vec![
                    SignedIntentStatus::Prepared,
                    SignedIntentStatus::Queued,
                    SignedIntentStatus::RecoveryRequired,
                ]
            );
            let prepared = prepared.expect("published Prepared intent");
            let expected_recovery = prepared
                .with_status(SignedIntentStatus::RecoveryRequired)
                .expect("valid recovery status");
            assert_eq!(
                supervisor
                    .slots
                    .get(&fleet.first)
                    .expect("slot reinserted")
                    .signed_intent,
                Some(expected_recovery),
            );
            let durable_status = match (publication, recovery) {
                (
                    QueuedPublication::NotPublished | QueuedPublication::Published,
                    RecoveryPersistence::Stored,
                ) => SignedIntentStatus::RecoveryRequired,
                (QueuedPublication::NotPublished, RecoveryPersistence::Unavailable) => {
                    SignedIntentStatus::Prepared
                }
                (QueuedPublication::Published, RecoveryPersistence::Unavailable) => {
                    SignedIntentStatus::Queued
                }
            };
            assert_eq!(
                read_intent(record.layout.run_root()).expect("read retained intent"),
                Some(
                    prepared
                        .with_status(durable_status)
                        .expect("expected durable status")
                ),
            );
            assert!(supervisor.production_recovery_required(&fleet.first)?);
            assert!(supervisor.any_production_recovery_required());
            assert_eq!(
                read_release_transaction(record.layout.run_root()).expect("read retained journal"),
                journal_at_queue,
            );
            let after = supervisor.snapshot(&fleet.first).expect("slot snapshot");
            assert_eq!(
                (
                    after.control_revision,
                    after.process_system_id,
                    after.active_release,
                    after.runtime_phase,
                    after.release_change_pending
                ),
                (
                    before.control_revision + 1,
                    before.process_system_id,
                    before.active_release,
                    Some(ControlRuntimePhase::Draining),
                    true
                ),
            );
            assert_eq!(
                supervisor.record(&fleet.first)?.lifecycle.lifecycle,
                AgentLifecycle::Draining
            );
            assert_eq!(
                control.counts(&fleet.first),
                (counts.0 + 1, counts.1, counts.2)
            );
            assert_eq!(control.spawn_count(&fleet.first), spawns);
            assert_eq!(supervisor.snapshot(&fleet.second), Some(peer));
        }
    }
    Ok(())
}

#[test]
fn prepared_write_errors_preserve_recovery_without_starting_lifecycle()
-> Result<(), SupervisorError> {
    for transition in [
        H7H89ProductionTransition::Upgrade,
        H7H89ProductionTransition::Rollback,
    ] {
        for (publication, recovery) in [
            (
                PreparedPublication::NotPublished,
                RecoveryPersistence::Stored,
            ),
            (PreparedPublication::Published, RecoveryPersistence::Stored),
            (
                PreparedPublication::NotPublished,
                RecoveryPersistence::Unavailable,
            ),
            (
                PreparedPublication::Published,
                RecoveryPersistence::Unavailable,
            ),
        ] {
            let RunningGrant {
                fleet,
                control,
                mut supervisor,
                now,
                operation,
            } = running_grant(transition)?;
            let before = supervisor.snapshot(&fleet.first).expect("running snapshot");
            let peer = supervisor.snapshot(&fleet.second).expect("peer snapshot");
            let record = supervisor.record(&fleet.first)?;
            let before_intent = read_intent(record.layout.run_root()).expect("original intent");
            let before_journal =
                read_release_transaction(record.layout.run_root()).expect("original journal");
            let counts = control.counts(&fleet.first);
            let spawns = control.spawn_count(&fleet.first);
            let mut writes = Vec::new();
            let mut prepared = None;
            let error = supervisor
                .apply_production_grant_with_writer(
                    SignedGrantAdmission {
                        agent_id: &fleet.first,
                        grant: &operation.grant,
                        h7_envelope: &operation.envelope,
                        verifier: &operation.verifier,
                        expected_authority_epoch: AUTHORITY_EPOCH,
                        now_unix_seconds: NOW_UNIX_SECONDS,
                        now,
                    },
                    |run_root, intent| {
                        writes.push(intent.status);
                        match intent.status {
                            SignedIntentStatus::Prepared => {
                                prepared = Some(intent.clone());
                                if let PreparedPublication::Published = publication {
                                    write_intent(run_root, intent)?;
                                }
                                Err(SignedIntentError::Io(std::io::Error::other(
                                    "prepared fixture error",
                                )))
                            }
                            SignedIntentStatus::RecoveryRequired => match recovery {
                                RecoveryPersistence::Stored => write_intent(run_root, intent),
                                RecoveryPersistence::Unavailable => Err(SignedIntentError::Io(
                                    std::io::Error::other("recovery fixture error"),
                                )),
                            },
                            SignedIntentStatus::Queued
                            | SignedIntentStatus::Committed
                            | SignedIntentStatus::RolledBack
                            | SignedIntentStatus::Aborted => {
                                panic!("Prepared error must not queue or terminalize a lifecycle")
                            }
                        }
                    },
                )
                .expect_err("Prepared writer error requires refresh and recovery");
            assert!(
                matches!(error, SupervisorError::SignedMutationIndeterminate(id) if id == fleet.first)
            );
            assert_eq!(
                writes,
                vec![
                    SignedIntentStatus::Prepared,
                    SignedIntentStatus::RecoveryRequired
                ],
            );
            let prepared = prepared.expect("attempted Prepared intent");
            let expected_recovery = Some(
                prepared
                    .with_status(SignedIntentStatus::RecoveryRequired)
                    .expect("valid recovery status"),
            );
            assert_eq!(
                supervisor
                    .slots
                    .get(&fleet.first)
                    .expect("reinserted slot")
                    .signed_intent,
                expected_recovery,
            );
            let durable_intent = match (publication, recovery) {
                (
                    PreparedPublication::NotPublished | PreparedPublication::Published,
                    RecoveryPersistence::Stored,
                ) => expected_recovery.clone(),
                (PreparedPublication::Published, RecoveryPersistence::Unavailable) => {
                    Some(prepared)
                }
                (PreparedPublication::NotPublished, RecoveryPersistence::Unavailable) => {
                    before_intent
                }
            };
            assert_eq!(
                read_intent(record.layout.run_root()).expect("actual durable intent"),
                durable_intent,
            );
            let mut expected = before;
            expected.control_revision += 1;
            assert_eq!(supervisor.snapshot(&fleet.first), Some(expected.clone()));
            assert_eq!(supervisor.record(&fleet.first)?.lifecycle, record.lifecycle);
            assert_eq!(
                read_release_transaction(record.layout.run_root()).expect("unchanged journal"),
                before_journal,
            );
            assert_eq!(control.counts(&fleet.first), counts);
            assert_eq!(control.spawn_count(&fleet.first), spawns);
            assert_eq!(supervisor.snapshot(&fleet.second), Some(peer));
            assert!(supervisor.production_recovery_required(&fleet.first)?);
            assert!(supervisor.any_production_recovery_required());

            // A freshly signed grant with the new revision must still encounter
            // the retained intent gate before another writer can run.
            let source = supervisor
                .slots
                .get(&fleet.first)
                .expect("retained slot")
                .active_release
                .clone()
                .expect("retained active release");
            let target_id = ReleaseId::parse(operation.grant.target_release.clone())?;
            let target = AgentRelease::try_from(
                supervisor
                    .registry
                    .resolve_release(&fleet.first, &target_id)?,
            )?;
            let retry = signed_operation(&supervisor, &fleet.first, &source, &target, transition)?;
            let retry_error = supervisor
                .apply_production_grant_with_writer(
                    SignedGrantAdmission {
                        agent_id: &fleet.first,
                        grant: &retry.grant,
                        h7_envelope: &retry.envelope,
                        verifier: &retry.verifier,
                        expected_authority_epoch: AUTHORITY_EPOCH,
                        now_unix_seconds: NOW_UNIX_SECONDS,
                        now,
                    },
                    |_run_root, _intent| panic!("unresolved intent must block the next writer"),
                )
                .expect_err("fresh authority does not erase an unresolved intent");
            assert!(
                matches!(retry_error, SupervisorError::SignedIntentRecoveryRequired(id) if id == fleet.first)
            );
            assert_eq!(supervisor.snapshot(&fleet.first), Some(expected));
            assert_eq!(
                read_intent(record.layout.run_root()).expect("intent after blocked retry"),
                durable_intent,
            );
            assert_eq!(
                read_release_transaction(record.layout.run_root())
                    .expect("journal after blocked retry"),
                before_journal,
            );
            assert_eq!(control.counts(&fleet.first), counts);

            // Reopen only the cases that actually left this new durable intent.
            // Two failed pre-publication writes cannot supply a cold witness.
            if matches!(publication, PreparedPublication::Published)
                || matches!(recovery, RecoveryPersistence::Stored)
            {
                drop(supervisor);
                let (recovered, report) =
                    Supervisor::recover(fleet.registry.clone(), control.driver(), config(), now)?;
                assert_eq!(report, TickReport::default());
                assert!(recovered.production_recovery_required(&fleet.first)?);
                assert_eq!(
                    read_intent(record.layout.run_root()).expect("cold recovery intent"),
                    expected_recovery,
                );
                assert_eq!(
                    recovered
                        .slots
                        .get(&fleet.first)
                        .expect("recovered slot")
                        .signed_intent,
                    expected_recovery,
                );
                assert_eq!(
                    read_release_transaction(record.layout.run_root())
                        .expect("cold retained journal"),
                    before_journal,
                );
            }
        }
    }
    Ok(())
}

#[test]
fn authority_rejection_before_the_writer_preserves_pre_admission_state()
-> Result<(), SupervisorError> {
    for transition in [
        H7H89ProductionTransition::Upgrade,
        H7H89ProductionTransition::Rollback,
    ] {
        let RunningGrant {
            fleet,
            control,
            mut supervisor,
            now,
            operation,
        } = running_grant(transition)?;
        let before = supervisor.snapshot(&fleet.first).expect("running snapshot");
        let record = supervisor.record(&fleet.first)?;
        let before_intent = read_intent(record.layout.run_root()).expect("original intent");
        let before_journal =
            read_release_transaction(record.layout.run_root()).expect("original journal");
        let counts = control.counts(&fleet.first);
        let error = supervisor
            .apply_production_grant_with_writer(
                SignedGrantAdmission {
                    agent_id: &fleet.first,
                    grant: &operation.grant,
                    h7_envelope: &operation.envelope,
                    verifier: &operation.verifier,
                    expected_authority_epoch: AUTHORITY_EPOCH + 1,
                    now_unix_seconds: NOW_UNIX_SECONDS,
                    now,
                },
                |_run_root, _intent| panic!("authority rejection must precede all writes"),
            )
            .expect_err("mismatched authority epoch is rejected before persistence");
        assert!(matches!(error, SupervisorError::ProductionAuthority(_)));
        assert_eq!(supervisor.snapshot(&fleet.first), Some(before));
        assert_eq!(supervisor.record(&fleet.first)?.lifecycle, record.lifecycle);
        assert_eq!(
            read_intent(record.layout.run_root()).expect("retained intent"),
            before_intent
        );
        assert_eq!(
            read_release_transaction(record.layout.run_root()).expect("retained journal"),
            before_journal,
        );
        assert_eq!(control.counts(&fleet.first), counts);
        assert!(!supervisor.production_recovery_required(&fleet.first)?);
    }
    Ok(())
}

#[test]
fn revalidation_after_admission_keeps_the_recovery_boundary() -> Result<(), SupervisorError> {
    let RunningGrant {
        fleet,
        control,
        mut supervisor,
        now,
        operation,
    } = running_grant(H7H89ProductionTransition::Upgrade)?;
    let before = supervisor.snapshot(&fleet.first).expect("running snapshot");
    let record = supervisor.record(&fleet.first)?;
    let before_journal =
        read_release_transaction(record.layout.run_root()).expect("original journal");
    let counts = control.counts(&fleet.first);
    let mut writes = Vec::new();
    let error = supervisor
        .apply_production_grant_with_writer(
            SignedGrantAdmission {
                agent_id: &fleet.first,
                grant: &operation.grant,
                h7_envelope: &operation.envelope,
                verifier: &operation.verifier,
                expected_authority_epoch: AUTHORITY_EPOCH,
                now_unix_seconds: NOW_UNIX_SECONDS,
                now,
            },
            |run_root, intent| {
                writes.push(intent.status);
                write_intent(run_root, intent)?;
                if intent.status == SignedIntentStatus::Prepared {
                    fleet
                        .registry
                        .compare_and_transition(
                            &fleet.first,
                            record.lifecycle.generation,
                            AgentLifecycle::Draining,
                        )
                        .expect("ordinary competing lifecycle transition");
                }
                Ok(())
            },
        )
        .expect_err("post-admission revalidation does not erase the admitted intent");
    assert!(matches!(error, SupervisorError::SignedMutationIndeterminate(id) if id == fleet.first));
    assert_eq!(
        writes,
        vec![
            SignedIntentStatus::Prepared,
            SignedIntentStatus::RecoveryRequired
        ]
    );
    assert!(supervisor.production_recovery_required(&fleet.first)?);
    let durable = read_intent(record.layout.run_root())
        .expect("read recovery")
        .expect("recovery");
    assert_eq!(durable.status, SignedIntentStatus::RecoveryRequired);
    assert_eq!(
        supervisor
            .slots
            .get(&fleet.first)
            .expect("slot reinserted")
            .signed_intent,
        Some(durable),
    );
    let after = supervisor.snapshot(&fleet.first).expect("retained slot");
    let mut expected = before;
    expected.control_revision += 1;
    assert_eq!(after, expected);
    assert_eq!(
        supervisor.record(&fleet.first)?.lifecycle.lifecycle,
        AgentLifecycle::Draining
    );
    assert_eq!(
        read_release_transaction(record.layout.run_root()).expect("retained journal"),
        before_journal,
    );
    assert_eq!(control.counts(&fleet.first), counts);
    Ok(())
}
