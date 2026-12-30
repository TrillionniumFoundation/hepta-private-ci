//! Current Evidence preparation remains external to the retained launcher.
use std::os::unix::fs::PermissionsExt;

use anyhow::Context;
use anyhow::Result;
use codex_hepta_fleet::AgentLifecycle;
use pretty_assertions::assert_eq;

use super::super::SingleInstanceLock;
use super::super::prepare;
use super::super::tests::Fixture;
use super::super::write_private_new;

#[test]
fn launcher_recovery_observations_are_not_startup_authority() -> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    assert!(prepared.recovery.observe(&prepared.registry)?.is_none());
    write_private_new(&fixture.root.join("frontier.json"), b"{}")?;
    assert!(prepared.recovery.observe(&prepared.registry)?.is_none());
    write_private_new(&fixture.root.join("frontier-trust.json"), b"{}")?;
    let handoff = prepared
        .recovery
        .observe(&prepared.registry)?
        .context("complete fixture observations")?;
    assert_eq!(
        handoff.receipt()["file_observation_is_startup_authority"],
        false
    );
    let mut arguments = Vec::new();
    handoff.append_arguments(&mut arguments);
    assert_eq!(
        arguments,
        vec![
            "--evidence-recovery-frontier-file".into(),
            fixture.root.join("frontier.json").into_os_string(),
            "--evidence-recovery-frontier-trust-file".into(),
            fixture.root.join("frontier-trust.json").into_os_string(),
        ]
    );
    assert!(!fixture.root.join("task/launch-ready.json").exists());
    Ok(())
}

#[test]
fn launcher_recovery_rejects_preexisting_and_internal_authority_paths() -> Result<()> {
    let fixture = Fixture::new()?;
    write_private_new(&fixture.root.join("frontier.json"), b"{}")?;
    assert!(prepare(fixture.options()?).is_err());
    assert!(!fixture.root.join("task").exists());

    let fixture = Fixture::new()?;
    let mut options = fixture.options()?;
    options.recovery.frontier = options.task_root.join("frontier.json");
    assert!(prepare(options).is_err());
    assert!(!fixture.root.join("task").exists());
    Ok(())
}

#[test]
fn launcher_recovery_rejects_partial_and_replaced_publications() -> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    write_private_new(&fixture.root.join("frontier.json"), b"{")?;
    assert!(prepared.recovery.observe(&prepared.registry).is_err());

    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    write_private_new(&fixture.root.join("frontier.json"), b"{}")?;
    write_private_new(&fixture.root.join("frontier-trust.json"), b"{}")?;
    let handoff = prepared
        .recovery
        .observe(&prepared.registry)?
        .context("published files")?;
    let frontier = fixture.root.join("frontier.json");
    std::fs::rename(&frontier, fixture.root.join("old-frontier.json"))?;
    write_private_new(&frontier, b"{}")?;
    assert!(handoff.require_current().is_err());
    assert!(!fixture.root.join("task/launch-ready.json").exists());
    Ok(())
}

#[test]
fn launcher_recovery_rejects_generation_drift_before_launch() -> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    prepared.registry.compare_and_transition(
        &prepared.options.agent_id,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    assert!(prepared.recovery.observe(&prepared.registry).is_err());
    assert!(!fixture.root.join("task/launch-ready.json").exists());
    Ok(())
}

#[tokio::test]
async fn launcher_external_preparation_uses_the_original_writer_without_releasing_supervisor()
-> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    let image = codex_hepta_agentd::prepare_evidence_recovery_image(
        &fixture.root.join("task/fleet"),
        &prepared.options.agent_id,
        /*expected_generation*/ 0,
        codex_hepta_agentd::EvidenceRecoveryImageMode::Initialize,
    )
    .await?;
    assert_eq!(image.agent_id, prepared.options.agent_id);
    assert_eq!(image.registry_generation, 0);
    assert_eq!(
        image.mode,
        codex_hepta_agentd::EvidenceRecoveryImageMode::Initialize
    );
    assert_eq!(image.bound_store_id, None);
    prepared
        .recovery
        .require_stopped_record(&prepared.registry)?;
    assert!(matches!(
        SingleInstanceLock::acquire(prepared.registry.layout().supervisor_lock()),
        Err(crate::SupervisorError::Io(error)) if error.kind() == std::io::ErrorKind::AddrInUse
    ));
    assert!(prepared.recovery.observe(&prepared.registry)?.is_none());
    assert!(!fixture.root.join("task/launch-ready.json").exists());
    Ok(())
}

#[tokio::test]
async fn launcher_external_publication_does_not_reset_the_startup_deadline() -> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    let mut terminate = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())?;
    let mut interrupt = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::interrupt())?;
    let result = super::wait_for_publication(
        &prepared,
        std::time::Instant::now(),
        &mut terminate,
        &mut interrupt,
    )
    .await;
    assert!(result.is_err());
    assert!(!fixture.root.join("task/launch-ready.json").exists());
    Ok(())
}

#[test]
fn launcher_external_publication_rejects_exposed_files() -> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    let path = fixture.root.join("frontier.json");
    write_private_new(&path, b"{}")?;
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o644))?;
    assert!(prepared.recovery.observe(&prepared.registry).is_err());
    Ok(())
}
