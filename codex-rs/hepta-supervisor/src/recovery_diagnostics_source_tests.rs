use super::*;
use crate::DurableReleaseTransaction;
use crate::ReleaseTransactionKind;
use crate::release_transaction::write_release_transaction;

fn durable_bytes(run_root: &Path) -> (Vec<u8>, Option<Vec<u8>>) {
    (
        std::fs::read(run_root.join(crate::SIGNED_INTENT_FILE)).expect("signed intent bytes"),
        std::fs::read(run_root.join(crate::release_transaction::RELEASE_TRANSACTION_FILE)).ok(),
    )
}

#[test]
fn classifies_process_authority_and_independent_decision_blockers() {
    let dir = tempfile::tempdir().expect("temporary directory");
    super::tests::unresolved_state(dir.path());
    let before = durable_bytes(dir.path());
    let process = diagnose_recovery(
        dir.path(),
        &RecoveryDiagnosticContext {
            live_process_present: true,
            ..RecoveryDiagnosticContext::default()
        },
    );
    assert!(process.recovery_required);
    assert!(process.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::ProcessAmbiguity
            && blocker.operator_action == RecoveryOperatorAction::FenceExactProcessAndObserveExit
    }));
    let authority = diagnose_recovery(
        dir.path(),
        &RecoveryDiagnosticContext {
            current_authority_epoch: Some(12),
            ..RecoveryDiagnosticContext::default()
        },
    );
    assert!(authority.recovery_required);
    assert!(authority.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::AuthorityEpochChange
            && blocker.operator_action
                == RecoveryOperatorAction::ReissueDecisionFromCurrentAuthorityEpoch
    }));
    let independent = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(independent.recovery_required);
    assert_eq!(
        independent.intent_status,
        Some(SignedIntentStatus::RecoveryRequired)
    );
    assert_eq!(
        independent.release_transaction_phase,
        Some(ReleaseTransactionPhase::RecoveryRequired)
    );
    assert!(independent.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::ReleaseStateAmbiguity
            && blocker.operator_action == RecoveryOperatorAction::ReconcileFleetReleaseCas
    }));
    assert_eq!(durable_bytes(dir.path()), before);
}

#[test]
fn missing_or_mismatched_transaction_is_actionable() {
    let dir = tempfile::tempdir().expect("temporary directory");
    let (intent, _) = super::tests::unresolved_state(dir.path());
    let transaction_path = dir
        .path()
        .join(crate::release_transaction::RELEASE_TRANSACTION_FILE);
    std::fs::remove_file(&transaction_path).expect("fixture removes transaction");
    let before_missing = durable_bytes(dir.path());
    let missing = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(missing.recovery_required);
    assert!(missing.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::IntentMismatch
            && blocker.operator_action
                == RecoveryOperatorAction::InspectExactIntentAndTransactionDigests
    }));
    assert_eq!(durable_bytes(dir.path()), before_missing);

    // Produce a valid but different operation through the real writer. An invalid
    // digest would exercise storage corruption instead of the identity mismatch.
    let other = DurableReleaseTransaction::new(
        "019153a4-3088-7e03-a56a-9b1964f75dd3",
        ReleaseTransactionKind::Upgrade,
        intent.source_release.clone(),
        intent.target_release.clone(),
        Some(intent.source_release.clone()),
        None,
        None,
        4,
        7,
    )
    .expect("different registered agent identity")
    .with_authority(intent.grant_sha256.clone(), intent.authority_epoch)
    .expect("original grant")
    .with_phase(ReleaseTransactionPhase::Draining)
    .expect("nonterminal transaction");
    write_release_transaction(dir.path(), &other).expect("real transaction writer");
    let before_mismatch = durable_bytes(dir.path());
    let mismatch = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
    assert!(mismatch.recovery_required);
    assert!(mismatch.blockers.iter().any(|blocker| {
        blocker.kind == RecoveryBlockerKind::IntentMismatch
            && blocker.operator_action
                == RecoveryOperatorAction::InspectExactIntentAndTransactionDigests
    }));
    assert_eq!(durable_bytes(dir.path()), before_mismatch);
}
