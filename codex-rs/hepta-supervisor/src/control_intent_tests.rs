use super::*;

use anyhow::Result;
use pretty_assertions::assert_eq;

fn identity(label: &str) -> Result<ProcessIdentity> {
    Ok(ProcessIdentity::new(/*system_id*/ 41, label)?)
}

fn agent() -> Result<AgentId> {
    Ok(AgentId::parse("00000000-0000-4000-8000-000000000001")?)
}

#[test]
fn stop_retry_preserves_original_deadline_and_recovers_exact_target() -> Result<()> {
    let dir = tempfile::tempdir().expect("temp");
    prepare_stop(
        dir.path(),
        &agent()?,
        /*target_spawn_generation*/ 7,
        &identity("incarnation-a")?,
        /*expected_lifecycle_generation*/ 8,
        Duration::from_secs(/*secs*/ 5),
    )
    .expect("prepare");
    let prepared = read_control_intent(dir.path())
        .expect("read")
        .expect("intent");
    prepare_stop(
        dir.path(),
        &agent()?,
        /*target_spawn_generation*/ 7,
        &identity("incarnation-a")?,
        /*expected_lifecycle_generation*/ 8,
        Duration::from_secs(/*secs*/ 60),
    )
    .expect("idempotent retry");
    let replayed = read_control_intent(dir.path())
        .expect("read")
        .expect("intent");
    assert_eq!(replayed.operation_sha256, prepared.operation_sha256);
    assert_eq!(
        replayed.stop_deadline_unix_ms,
        prepared.stop_deadline_unix_ms
    );
    assert!(matches!(
        recover_pending(
            dir.path(),
            &agent()?,
            /*spawn_generation*/ 7,
            &identity("incarnation-a")?,
            Instant::now(),
        )
        .expect("recover"),
        Some(PendingControl::Stop {
            spawn_generation: 7,
            ..
        })
    ));
    assert!(
        recover_pending(
            dir.path(),
            &agent()?,
            /*spawn_generation*/ 7,
            &identity("incarnation-b")?,
            Instant::now(),
        )
        .is_err()
    );
    Ok(())
}

#[test]
fn tampering_is_rejected() -> Result<()> {
    let dir = tempfile::tempdir().expect("temp");
    prepare_kill(
        dir.path(),
        &agent()?,
        /*target_spawn_generation*/ 7,
        &identity("incarnation-a")?,
        /*expected_lifecycle_generation*/ 8,
    )
    .expect("prepare");
    let path = dir.path().join(CONTROL_INTENT_FILE);
    let mut value: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&path).expect("read")).expect("json");
    value["target_spawn_generation"] = serde_json::json!(9);
    std::fs::write(path, serde_json::to_vec(&value).expect("encode")).expect("write");
    assert!(matches!(
        read_control_intent(dir.path()),
        Err(DurableControlIntentError::DigestMismatch)
    ));
    Ok(())
}

#[test]
fn kill_supersedes_stop_only_for_same_process_and_absence_completes() -> Result<()> {
    let dir = tempfile::tempdir().expect("temp");
    prepare_stop(
        dir.path(),
        &agent()?,
        /*target_spawn_generation*/ 7,
        &identity("incarnation-a")?,
        /*expected_lifecycle_generation*/ 8,
        Duration::from_secs(/*secs*/ 5),
    )
    .expect("stop");
    prepare_kill(
        dir.path(),
        &agent()?,
        /*target_spawn_generation*/ 7,
        &identity("incarnation-a")?,
        /*expected_lifecycle_generation*/ 8,
    )
    .expect("dominant kill");
    assert!(matches!(
        prepare_kill(
            dir.path(),
            &agent()?,
            /*target_spawn_generation*/ 7,
            &identity("incarnation-b")?,
            /*expected_lifecycle_generation*/ 8,
        ),
        Err(DurableControlIntentError::Unresolved)
    ));
    reconcile_absent(dir.path(), &agent()?, AgentLifecycle::Stopped).expect("terminal absence");
    assert!(!has_unresolved(dir.path()).expect("status"));
    Ok(())
}

#[test]
fn a_visible_prepare_is_not_an_acknowledged_publication() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let agent = agent()?;
    let identity = identity("lost-ack")?;
    crate::durability::with_qualification_fault(
        "control_intent.publication_ack",
        std::io::ErrorKind::Other,
        || {
            assert!(
                prepare_stop(
                    dir.path(),
                    &agent,
                    /*target_spawn_generation*/ 7,
                    &identity,
                    /*expected_lifecycle_generation*/ 8,
                    Duration::from_secs(/*secs*/ 5),
                )
                .is_err()
            );
        },
    );
    let before = read_control_intent(dir.path())?.ok_or_else(|| anyhow::anyhow!("prepared"))?;
    crate::durability::with_qualification_fault(
        "control_intent.publication_ack",
        std::io::ErrorKind::Other,
        || {
            assert!(
                prepare_stop(
                    dir.path(),
                    &agent,
                    /*target_spawn_generation*/ 7,
                    &identity,
                    /*expected_lifecycle_generation*/ 8,
                    Duration::from_secs(/*secs*/ 60),
                )
                .is_err()
            );
        },
    );
    prepare_stop(
        dir.path(),
        &agent,
        /*target_spawn_generation*/ 7,
        &identity,
        /*expected_lifecycle_generation*/ 8,
        Duration::from_secs(/*secs*/ 60),
    )?;
    assert_eq!(
        read_control_intent(dir.path())?.expect("same operation"),
        before
    );
    Ok(())
}
