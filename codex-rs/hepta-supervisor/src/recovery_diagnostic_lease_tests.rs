use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ReleaseId;
use pretty_assertions::assert_eq;

use super::*;
use crate::ProcessIdentity;
use crate::SignedSupervisorIntent;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::remove_lease;
use crate::lease::write_lease;
use crate::release_transaction::DurableReleaseTransaction;
use crate::release_transaction::ReleaseTransactionKind;
use crate::release_transaction::write_release_transaction;
use crate::signed_intent::write_intent;

fn ordinary_lease(intent: &SignedSupervisorIntent) -> anyhow::Result<ProcessLease> {
    Ok(ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: AgentId::parse(intent.agent_id.clone())?,
        spawn_generation: intent.expected_lifecycle_generation,
        release_id: ReleaseId::parse(intent.source_release.clone())?,
        identity: ProcessIdentity::new(/*system_id*/ 1, "diagnostic-fixture")?,
    })
}

fn run_snapshot(run_root: &Path) -> std::io::Result<BTreeMap<PathBuf, Option<Vec<u8>>>> {
    std::fs::read_dir(run_root)?
        .map(|entry| {
            let entry = entry?;
            let bytes = if entry.file_type()?.is_file() {
                Some(std::fs::read(entry.path())?)
            } else {
                None
            };
            Ok((entry.path(), bytes))
        })
        .collect()
}

#[test]
fn lease_publication_and_removal_are_fresh_read_only_observations() -> anyhow::Result<()> {
    let dir = tempfile::tempdir()?;
    let (intent, _) = tests::unresolved_state(dir.path());
    let context = RecoveryDiagnosticContext::default();
    let baseline = diagnose_recovery(dir.path(), &context);
    assert!(
        baseline
            .blockers
            .iter()
            .all(|blocker| blocker.kind != RecoveryBlockerKind::ProcessAmbiguity)
    );
    let lease = ordinary_lease(&intent)?;
    write_lease(dir.path(), &lease)?;
    let before = run_snapshot(dir.path())?;
    let diagnostic = diagnose_recovery(dir.path(), &context);
    assert_eq!(run_snapshot(dir.path())?, before);
    let process = diagnostic
        .blockers
        .iter()
        .find(|blocker| blocker.kind == RecoveryBlockerKind::ProcessAmbiguity)
        .ok_or_else(|| anyhow::anyhow!("persisted lease did not produce process ambiguity"))?;
    assert_eq!(
        process,
        &RecoveryBlockerDiagnostic {
            kind: RecoveryBlockerKind::ProcessAmbiguity,
            detail: "a durable process lease overlaps an unresolved signed transition; exact process liveness is unproven".to_string(),
            operator_action: RecoveryOperatorAction::FenceExactProcessAndObserveExit,
        }
    );
    let mut without_process = diagnostic;
    without_process
        .blockers
        .retain(|blocker| blocker.kind != RecoveryBlockerKind::ProcessAmbiguity);
    assert_eq!(without_process, baseline);
    remove_lease(dir.path(), &lease)?;
    assert_eq!(diagnose_recovery(dir.path(), &context), baseline);
    Ok(())
}

#[test]
fn lease_read_error_retains_other_blockers_without_exposing_filesystem_detail() -> anyhow::Result<()>
{
    let dir = tempfile::tempdir()?;
    tests::unresolved_state(dir.path());
    let context = RecoveryDiagnosticContext::default();
    let baseline = diagnose_recovery(dir.path(), &context);
    std::fs::create_dir(dir.path().join("supervisor-process.json"))?;
    let before = run_snapshot(dir.path())?;
    let diagnostic = diagnose_recovery(dir.path(), &context);
    assert_eq!(run_snapshot(dir.path())?, before);
    let durability = diagnostic
        .blockers
        .iter()
        .find(|blocker| blocker.kind == RecoveryBlockerKind::DurabilityFailure)
        .ok_or_else(|| anyhow::anyhow!("lease type error did not produce durability blocker"))?;
    assert_eq!(
        durability,
        &RecoveryBlockerDiagnostic {
            kind: RecoveryBlockerKind::DurabilityFailure,
            detail: "the process lease cannot be read and decoded".to_string(),
            operator_action: RecoveryOperatorAction::PreserveBytesAndRepairDurableStorage,
        }
    );
    let mut without_durability = diagnostic;
    without_durability
        .blockers
        .retain(|blocker| blocker.kind != RecoveryBlockerKind::DurabilityFailure);
    assert_eq!(without_durability, baseline);
    Ok(())
}

#[test]
fn terminal_records_keep_their_existing_diagnostic_with_a_lease() -> anyhow::Result<()> {
    for (status, phase) in [
        (
            SignedIntentStatus::Committed,
            ReleaseTransactionPhase::Committed,
        ),
        (
            SignedIntentStatus::RolledBack,
            ReleaseTransactionPhase::RolledBack,
        ),
    ] {
        let dir = tempfile::tempdir()?;
        let (intent, transaction) = tests::unresolved_state(dir.path());
        write_intent(dir.path(), &intent.with_status(status)?)?;
        write_release_transaction(dir.path(), &transaction.with_phase(phase)?)?;
        let context = RecoveryDiagnosticContext::default();
        let baseline = diagnose_recovery(dir.path(), &context);
        assert!(!baseline.recovery_required);
        assert!(baseline.blockers.is_empty());
        write_lease(dir.path(), &ordinary_lease(&intent)?)?;
        let before = run_snapshot(dir.path())?;
        assert_eq!(diagnose_recovery(dir.path(), &context), baseline);
        assert_eq!(run_snapshot(dir.path())?, before);
    }
    Ok(())
}

#[test]
fn unsigned_transaction_keeps_its_existing_diagnostic_with_a_lease() -> anyhow::Result<()> {
    let dir = tempfile::tempdir()?;
    let (intent, _) = tests::unresolved_state(dir.path());
    let transaction = DurableReleaseTransaction::new(
        intent.agent_id.clone(),
        ReleaseTransactionKind::Upgrade,
        intent.source_release.clone(),
        intent.target_release.clone(),
        /*rollback_predecessor*/ None,
        /*source_binding*/ None,
        /*target_binding*/ None,
        /*expected_release_state_generation*/ 4,
        intent.expected_lifecycle_generation,
    )?
    .with_phase(ReleaseTransactionPhase::RecoveryRequired)?;
    write_release_transaction(dir.path(), &transaction)?;
    std::fs::remove_file(dir.path().join(crate::SIGNED_INTENT_FILE))?;
    let context = RecoveryDiagnosticContext::default();
    let baseline = diagnose_recovery(dir.path(), &context);
    assert!(baseline.recovery_required);
    assert_eq!(
        baseline
            .blockers
            .iter()
            .map(|blocker| blocker.kind)
            .collect::<Vec<_>>(),
        vec![RecoveryBlockerKind::ReleaseStateAmbiguity]
    );
    write_lease(dir.path(), &ordinary_lease(&intent)?)?;
    let before = run_snapshot(dir.path())?;
    assert_eq!(diagnose_recovery(dir.path(), &context), baseline);
    assert_eq!(run_snapshot(dir.path())?, before);
    Ok(())
}

#[test]
fn legacy_aborted_intent_remains_pending_with_a_process_lease() -> anyhow::Result<()> {
    let dir = tempfile::tempdir()?;
    let (intent, transaction) = tests::unresolved_state(dir.path());
    write_intent(
        dir.path(),
        &intent.with_status(SignedIntentStatus::Aborted)?,
    )?;
    write_release_transaction(
        dir.path(),
        &transaction.with_phase(ReleaseTransactionPhase::Aborted)?,
    )?;
    let context = RecoveryDiagnosticContext::default();
    let baseline = diagnose_recovery(dir.path(), &context);
    assert!(baseline.recovery_required);
    assert!(baseline.blockers.is_empty());
    write_lease(dir.path(), &ordinary_lease(&intent)?)?;
    let before = run_snapshot(dir.path())?;
    let observed = diagnose_recovery(dir.path(), &context);
    assert!(observed.recovery_required);
    assert!(
        observed
            .blockers
            .iter()
            .any(|blocker| { blocker.kind == RecoveryBlockerKind::ProcessAmbiguity })
    );
    assert_eq!(run_snapshot(dir.path())?, before);
    Ok(())
}
