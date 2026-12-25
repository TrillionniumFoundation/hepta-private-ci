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
    let dir = tempfile::tempdir()?;
    let (intent, transaction) = tests::unresolved_state(dir.path());
    write_intent(
        dir.path(),
        &intent.with_status(SignedIntentStatus::Committed)?,
    )?;
    write_release_transaction(
        dir.path(),
        &transaction.with_phase(ReleaseTransactionPhase::Committed)?,
    )?;
    let context = RecoveryDiagnosticContext::default();
    let baseline = diagnose_recovery(dir.path(), &context);
    assert!(!baseline.recovery_required);
    assert!(baseline.blockers.is_empty());
    write_lease(dir.path(), &ordinary_lease(&intent)?)?;
    let before = run_snapshot(dir.path())?;
    assert_eq!(diagnose_recovery(dir.path(), &context), baseline);
    assert_eq!(run_snapshot(dir.path())?, before);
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
fn historical_pending_records_remain_actionable_without_external_observation() -> anyhow::Result<()>
{
    let dir = tempfile::tempdir()?;
    tests::unresolved_state(dir.path());
    let before = run_snapshot(dir.path())?;
    let pending = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(pending.recovery_required);
    assert!(pending.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::ReleaseStateAmbiguity
            && blocker.operator_action == RecoveryOperatorAction::ReconcileFleetReleaseCas
    }));
    let changed_epoch = diagnose_recovery(
        dir.path(),
        &RecoveryDiagnosticContext {
            current_authority_epoch: Some(12),
            ..RecoveryDiagnosticContext::default()
        },
    );
    assert!(changed_epoch.recovery_required);
    assert!(changed_epoch.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::AuthorityEpochChange
            && blocker.operator_action
                == RecoveryOperatorAction::ReissueDecisionFromCurrentAuthorityEpoch
    }));
    assert_eq!(run_snapshot(dir.path())?, before);
    Ok(())
}

#[test]
fn historical_missing_or_foreign_transaction_remains_actionable() -> anyhow::Result<()> {
    let dir = tempfile::tempdir()?;
    let (intent, _) = tests::unresolved_state(dir.path());
    write_intent(dir.path(), &intent.with_status(SignedIntentStatus::Queued)?)?;
    std::fs::remove_file(
        dir.path()
            .join(crate::release_transaction::RELEASE_TRANSACTION_FILE),
    )?;
    let before_missing = run_snapshot(dir.path())?;
    let missing = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(missing.recovery_required);
    assert!(missing.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::IntentMismatch
            && blocker.operator_action
                == RecoveryOperatorAction::InspectExactIntentAndTransactionDigests
    }));
    assert_eq!(run_snapshot(dir.path())?, before_missing);
    let foreign_agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?;
    let foreign = DurableReleaseTransaction::new(
        foreign_agent.to_string(),
        ReleaseTransactionKind::Upgrade,
        intent.source_release.clone(),
        intent.target_release.clone(),
        Some(intent.source_release.clone()),
        /*source_binding*/ None,
        /*target_binding*/ None,
        /*expected_release_state_generation*/ 4,
        intent.expected_lifecycle_generation,
    )?
    .with_authority(intent.grant_sha256.clone(), intent.authority_epoch)?
    .with_phase(ReleaseTransactionPhase::Draining)?;
    write_release_transaction(dir.path(), &foreign)?;
    let before_foreign = run_snapshot(dir.path())?;
    let mismatched = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(mismatched.recovery_required);
    assert!(mismatched.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::IntentMismatch
            && blocker.operator_action
                == RecoveryOperatorAction::InspectExactIntentAndTransactionDigests
    }));
    assert_eq!(run_snapshot(dir.path())?, before_foreign);
    Ok(())
}

#[test]
fn legacy_aborted_label_keeps_recovery_and_process_lease_observation() -> anyhow::Result<()> {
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
    let before = run_snapshot(dir.path())?;
    let legacy = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(legacy.recovery_required);
    assert_eq!(legacy.intent_status, Some(SignedIntentStatus::Aborted));
    assert!(legacy.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::IntentMismatch
            && blocker.operator_action
                == RecoveryOperatorAction::InspectExactIntentAndTransactionDigests
    }));
    assert_eq!(run_snapshot(dir.path())?, before);
    write_lease(dir.path(), &ordinary_lease(&intent)?)?;
    let before_lease = run_snapshot(dir.path())?;
    let with_lease = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(with_lease.recovery_required);
    assert!(with_lease.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::ProcessAmbiguity
            && blocker.operator_action == RecoveryOperatorAction::FenceExactProcessAndObserveExit
    }));
    let mut without_process = with_lease;
    without_process
        .blockers
        .retain(|blocker| blocker.kind != RecoveryBlockerKind::ProcessAmbiguity);
    assert_eq!(without_process, legacy);
    assert_eq!(run_snapshot(dir.path())?, before_lease);
    Ok(())
}
