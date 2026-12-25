//! Real-file replay and injected cuts; not power-loss qualification.
use super::*;
use crate::ProcessIdentity;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLeaseRemoval;
use anyhow::Result;
use codex_hepta_fleet::AgentLifecycle;
use pretty_assertions::assert_eq;
use std::io::ErrorKind;
fn lease() -> Result<ProcessLease> {
    Ok(ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        spawn_generation: 7,
        release_id: ReleaseId::parse("release-a")?,
        identity: ProcessIdentity::new(/*system_id*/ 41, "witness-owner")?,
    })
}
fn prepared(root: &Path, lease: &ProcessLease) -> Result<()> {
    prepare(
        root,
        &lease.agent_id,
        lease.spawn_generation,
        &lease.release_id,
    )?;
    Ok(())
}
#[test]
fn prepared_launch_and_foreign_owner_remain_blocked() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let lease = lease()?;
    prepared(dir.path(), &lease)?;
    assert!(matches!(
        ensure_startable(dir.path(), &lease.agent_id),
        Err(ProcessExitWitnessError::Unresolved)
    ));
    bind_owner(dir.path(), &lease)?;
    let path = dir.path().join(PROCESS_EXIT_WITNESS_FILE);
    let bytes = std::fs::read(&path)?;
    let foreign = ProcessLease {
        identity: ProcessIdentity::new(/*system_id*/ 42, "foreign-owner")?,
        ..lease.clone()
    };
    assert!(bind_owner(dir.path(), &foreign).is_err());
    assert!(
        abort_before_owner(
            dir.path(),
            &lease.agent_id,
            lease.spawn_generation,
            &lease.release_id
        )
        .is_err()
    );
    assert_eq!(std::fs::read(path)?, bytes);
    Ok(())
}
#[test]
fn definite_unowned_abort_is_terminal_but_generation_cannot_be_reused() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let lease = lease()?;
    prepared(dir.path(), &lease)?;
    abort_before_owner(
        dir.path(),
        &lease.agent_id,
        lease.spawn_generation,
        &lease.release_id,
    )?;
    ensure_startable(dir.path(), &lease.agent_id)?;
    assert!(prepared(dir.path(), &lease).is_err());
    prepare(
        dir.path(),
        &lease.agent_id,
        lease.spawn_generation + 1,
        &lease.release_id,
    )?;
    Ok(())
}
#[test]
fn exact_exit_and_cleanup_facts_survive_every_publication_retry() -> Result<()> {
    let cuts = [
        "process_exit_witness.file_write",
        "process_exit_witness.file_sync",
        "process_exit_witness.rename",
        #[cfg(unix)]
        "process_exit_witness.directory_sync",
    ];
    for cut in cuts {
        let dir = tempfile::tempdir()?;
        let lease = lease()?;
        prepared(dir.path(), &lease)?;
        bind_owner(dir.path(), &lease)?;
        mark_lease_published(dir.path(), &lease)?;
        let exit = ProcessExit {
            success: false,
            code: Some(9),
        };
        let cleanup = ExitCleanup {
            generation: 8,
            lifecycle: Some(AgentLifecycle::Failed),
        };
        let observed = observe(
            dir.path(),
            &lease,
            ProcessExitObservationKind::PolledExit,
            exit,
            cleanup,
        )?;
        assert!(
            observe(
                dir.path(),
                &lease,
                ProcessExitObservationKind::PolledExit,
                exit,
                ExitCleanup {
                    generation: 9,
                    ..cleanup
                }
            )
            .is_err()
        );
        for _ in 0..2 {
            let result =
                crate::durability::with_qualification_fault(cut, ErrorKind::StorageFull, || {
                    complete(dir.path(), &lease)
                });
            assert!(result.is_err(), "replay must acknowledge {cut}");
            let current = read(dir.path())?.expect("retained exact exit");
            assert_eq!(
                (current.exit(), current.cleanup),
                (observed.exit(), observed.cleanup)
            );
        }
        complete(dir.path(), &lease)?;
        ensure_bound_owner(dir.path(), &lease, LeasePublication::Published)?;
        let completed = read(dir.path())?.expect("completed witness");
        assert_eq!(completed.phase, ProcessExitWitnessPhase::Completed);
        assert_eq!(
            (completed.exit(), completed.cleanup),
            (Some(exit), Some(cleanup))
        );
        ensure_startable(dir.path(), &lease.agent_id)?;
    }
    Ok(())
}
#[test]
fn owner_and_published_replays_cannot_acknowledge_failed_sync() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let lease = lease()?;
    prepared(dir.path(), &lease)?;
    bind_owner(dir.path(), &lease)?;
    assert!(
        crate::durability::with_qualification_fault(
            "process_exit_witness.file_sync",
            ErrorKind::StorageFull,
            || bind_owner(dir.path(), &lease)
        )
        .is_err()
    );
    mark_lease_published(dir.path(), &lease)?;
    assert!(
        crate::durability::with_qualification_fault(
            "process_exit_witness.rename",
            ErrorKind::StorageFull,
            || mark_lease_published(dir.path(), &lease)
        )
        .is_err()
    );
    assert_eq!(
        read(dir.path())?.expect("published witness").phase,
        ProcessExitWitnessPhase::LeasePublished
    );
    Ok(())
}
#[test]
fn malformed_or_unbound_legacy_records_are_preserved_and_rejected() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let lease = lease()?;
    prepared(dir.path(), &lease)?;
    bind_owner(dir.path(), &lease)?;
    let path = dir.path().join(PROCESS_EXIT_WITNESS_FILE);
    let valid: serde_json::Value = serde_json::from_slice(&std::fs::read(&path)?)?;
    for field in ["schema_version", "spawn_generation"] {
        let mut invalid = valid.clone();
        invalid[field] = serde_json::json!(0);
        let bytes = serde_json::to_vec(&invalid)?;
        std::fs::write(&path, &bytes)?;
        assert!(read(dir.path()).is_err());
        assert!(ensure_startable(dir.path(), &lease.agent_id).is_err());
        assert_eq!(std::fs::read(&path)?, bytes);
    }
    let mut invalid = valid;
    invalid["process_identity"]["system_id"] = serde_json::json!(0);
    let invalid: DurableProcessExitWitness = serde_json::from_value(invalid)?;
    assert!(invalid.seal().is_err());
    Ok(())
}
#[cfg(unix)]
#[test]
fn witness_rejects_symlinks_hardlinks_and_writable_files() -> Result<()> {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;
    let dir = tempfile::tempdir()?;
    let lease = lease()?;
    prepared(dir.path(), &lease)?;
    let path = dir.path().join(PROCESS_EXIT_WITNESS_FILE);
    let original = dir.path().join("original.json");
    std::fs::rename(&path, &original)?;
    symlink(&original, &path)?;
    assert!(read(dir.path()).is_err());
    std::fs::remove_file(&path)?;
    std::fs::hard_link(&original, &path)?;
    assert!(read(dir.path()).is_err());
    std::fs::remove_file(&path)?;
    std::fs::rename(&original, &path)?;
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o622))?;
    assert!(read(dir.path()).is_err());
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))?;
    assert!(read(dir.path())?.is_some());
    Ok(())
}
#[test]
fn acknowledged_lease_cannot_use_failed_publication_absence_authority() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let lease = lease()?;
    let mut removal = ProcessLeaseRemoval::for_unacknowledged_launch(dir.path(), &lease);
    assert!(removal.is_unpublished_launch());
    assert!(!removal.absence_is_owned());
    assert!(removal.finish(dir.path(), &lease).is_err());
    Ok(())
}

#[test]
fn qualified_v2_records_keep_exact_serialization_and_digest_inputs() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let lease = lease()?;
    prepared(dir.path(), &lease)?;
    let path = dir.path().join(PROCESS_EXIT_WITNESS_FILE);
    let expected_prepared: &[u8] = b"{\"schema_version\":2,\"agent_id\":\"018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12\",\"spawn_generation\":7,\"release_id\":\"release-a\",\"process_identity\":null,\"phase\":\"launch_prepared\",\"observation_kind\":null,\"exit_success\":null,\"exit_code\":null,\"cleanup\":null,\"operation_sha256\":\"3d01a5494b0b6ddf91b7a08522865cfb9c491ca560409df114199a04c30a60ba\",\"record_sha256\":\"c223b566a622bcd87e3a4c3208326d0abbb188eb0e0931eb3925beec46a79295\"}\n";
    assert_eq!(std::fs::read(&path)?.as_slice(), expected_prepared);
    prepared(dir.path(), &lease)?;
    assert_eq!(std::fs::read(&path)?.as_slice(), expected_prepared);
    bind_owner(dir.path(), &lease)?;
    mark_lease_published(dir.path(), &lease)?;
    observe(
        dir.path(),
        &lease,
        ProcessExitObservationKind::PolledExit,
        ProcessExit {
            success: false,
            code: Some(9),
        },
        ExitCleanup {
            generation: 8,
            lifecycle: Some(AgentLifecycle::Failed),
        },
    )?;
    complete(dir.path(), &lease)?;
    let expected_completed: &[u8] = b"{\"schema_version\":2,\"agent_id\":\"018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12\",\"spawn_generation\":7,\"release_id\":\"release-a\",\"process_identity\":{\"system_id\":41,\"incarnation\":\"witness-owner\"},\"phase\":\"completed\",\"observation_kind\":\"polled_exit\",\"exit_success\":false,\"exit_code\":9,\"cleanup\":{\"generation\":8,\"lifecycle\":\"failed\"},\"operation_sha256\":\"3d01a5494b0b6ddf91b7a08522865cfb9c491ca560409df114199a04c30a60ba\",\"record_sha256\":\"8060ad9ebb493f83923a34a6fa0da93e4eed8c5cce977c219befafcde73a0647\"}\n";
    assert_eq!(std::fs::read(&path)?.as_slice(), expected_completed);
    let stored = read(dir.path())?.expect("legacy v2 complete");
    assert!(stored.observed_exit_bridge.is_none());
    complete(dir.path(), &lease)?;
    assert_eq!(std::fs::read(path)?.as_slice(), expected_completed);
    Ok(())
}
