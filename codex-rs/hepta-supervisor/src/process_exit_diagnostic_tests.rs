use super::*;
use crate::ProcessIdentity;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::legacy_process_exit_witness as process_exit_witness;
use anyhow::Result;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ReleaseId;
use pretty_assertions::assert_eq;

#[test]
fn exact_launch_and_exit_blockers_are_read_only_and_bound_to_record_digest() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let release = ReleaseId::parse("release-a")?;
    process_exit_witness::prepare(dir.path(), &agent, /*spawn_generation*/ 1, &release)?;
    let path = dir
        .path()
        .join(process_exit_witness::PROCESS_EXIT_WITNESS_FILE);
    let bytes = std::fs::read(&path)?;
    let witness = process_exit_witness::read(dir.path())?.expect("prepared witness");
    let diagnostic = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(diagnostic.recovery_required);
    assert_eq!(
        diagnostic.process_exit_witness_phase.as_deref(),
        Some("LaunchPrepared")
    );
    assert_eq!(
        diagnostic.process_exit_witness_sha256,
        Some(witness.record_sha256)
    );
    assert_eq!(
        diagnostic
            .blockers
            .iter()
            .map(|b| b.kind)
            .collect::<Vec<_>>(),
        vec![RecoveryBlockerKind::ProcessAmbiguity]
    );
    assert_eq!(std::fs::read(&path)?, bytes);
    let lease = ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: agent,
        spawn_generation: 1,
        release_id: release,
        identity: ProcessIdentity::new(/*system_id*/ 42, "diagnostic-owner")?,
    };
    process_exit_witness::bind_owner(dir.path(), &lease)?;
    process_exit_witness::mark_lease_published(dir.path(), &lease)?;
    let bytes = std::fs::read(&path)?;
    let live = diagnose_recovery(
        dir.path(),
        &RecoveryDiagnosticContext {
            live_process_present: true,
            ..RecoveryDiagnosticContext::default()
        },
    );
    assert!(!live.recovery_required);
    assert!(live.blockers.is_empty());
    assert_eq!(
        live.process_exit_witness_phase.as_deref(),
        Some("LeasePublished")
    );
    assert!(diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default()).recovery_required);
    assert_eq!(std::fs::read(&path)?, bytes);
    Ok(())
}
#[test]
fn corrupt_exit_record_is_an_explicit_storage_blocker_without_exposing_bytes() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let path = dir
        .path()
        .join(process_exit_witness::PROCESS_EXIT_WITNESS_FILE);
    std::fs::write(&path, b"{corrupt-owner-private-value")?;
    let diagnostic = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(diagnostic.recovery_required);
    assert_eq!(
        diagnostic
            .blockers
            .iter()
            .map(|b| b.kind)
            .collect::<Vec<_>>(),
        vec![RecoveryBlockerKind::DurabilityFailure]
    );
    assert!(!serde_json::to_string(&diagnostic)?.contains("private-value"));
    assert_eq!(std::fs::read(path)?, b"{corrupt-owner-private-value");
    Ok(())
}
