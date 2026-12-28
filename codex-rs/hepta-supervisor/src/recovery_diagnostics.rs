//! Actionable inspection of fail-closed supervisor recovery state.
//!
//! This module is read-only. It never terminalizes a transaction, changes a
//! Fleet release state, kills a process, or manufactures authority. It turns
//! durable ambiguity into bounded blocker classes and explicit operator work.
//! The durable records and caller observations are not an atomic snapshot; this
//! diagnostic is advisory and is never authority to act.

use std::path::Path;

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use crate::ReleaseTransactionPhase;
use crate::SignedIntentStatus;
use crate::lease::read_lease;
use crate::read_signed_intent;
use crate::release_transaction::read_release_transaction;

#[derive(Clone, Copy, Debug, Deserialize, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum RecoveryBlockerKind {
    ProcessAmbiguity,
    ReleaseStateAmbiguity,
    IntentMismatch,
    FrontierDrift,
    AuthorityEpochChange,
    DurabilityFailure,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum RecoveryOperatorAction {
    FenceExactProcessAndObserveExit,
    ReconcileFleetReleaseCas,
    InspectExactIntentAndTransactionDigests,
    RefreshAdmissionFrontierAndRejectStaleGrant,
    ReissueDecisionFromCurrentAuthorityEpoch,
    PreserveBytesAndRepairDurableStorage,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RecoveryBlockerDiagnostic {
    pub kind: RecoveryBlockerKind,
    pub detail: String,
    pub operator_action: RecoveryOperatorAction,
}

#[derive(Clone, Debug, Default, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RecoveryDiagnosticContext {
    pub live_process_present: bool,
    pub observed_release: Option<String>,
    pub current_authority_epoch: Option<u64>,
    pub current_admission_frontier_sha256: Option<Sha256Digest>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RecoveryDiagnostic {
    pub agent_id: Option<String>,
    pub recovery_required: bool,
    pub intent_status: Option<SignedIntentStatus>,
    pub release_transaction_phase: Option<ReleaseTransactionPhase>,
    pub intent_sha256: Option<Sha256Digest>,
    pub release_transaction_sha256: Option<Sha256Digest>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub process_exit_witness_phase: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub process_exit_witness_sha256: Option<Sha256Digest>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub process_launch_witness_phase: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub process_launch_witness_sha256: Option<Sha256Digest>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub process_absence_witness_phase: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub process_absence_witness_sha256: Option<Sha256Digest>,
    pub blockers: Vec<RecoveryBlockerDiagnostic>,
}

pub fn diagnose_recovery(
    run_root: &Path,
    context: &RecoveryDiagnosticContext,
) -> RecoveryDiagnostic {
    let mut diagnostic = RecoveryDiagnostic {
        agent_id: None,
        recovery_required: false,
        intent_status: None,
        release_transaction_phase: None,
        intent_sha256: None,
        release_transaction_sha256: None,
        process_exit_witness_phase: None,
        process_exit_witness_sha256: None,
        process_launch_witness_phase: None,
        process_launch_witness_sha256: None,
        process_absence_witness_phase: None,
        process_absence_witness_sha256: None,
        blockers: Vec::new(),
    };

    match crate::legacy_process_exit_witness::read(run_root) {
        Ok(Some(witness)) => {
            diagnostic.process_exit_witness_phase = Some(format!("{:?}", witness.phase));
            diagnostic.process_exit_witness_sha256 = Some(witness.record_sha256.clone());
            // An exact published lease with a caller-observed live owner is normal.
            let recovery = match witness.phase {
                crate::legacy_process_exit_witness::ProcessExitWitnessPhase::LeasePublished => {
                    !context.live_process_present
                }
                crate::legacy_process_exit_witness::ProcessExitWitnessPhase::Completed
                | crate::legacy_process_exit_witness::ProcessExitWitnessPhase::AbortedBeforeOwner => {
                    false
                }
                crate::legacy_process_exit_witness::ProcessExitWitnessPhase::LaunchPrepared
                | crate::legacy_process_exit_witness::ProcessExitWitnessPhase::OwnerBound
                | crate::legacy_process_exit_witness::ProcessExitWitnessPhase::ExitObserved => true,
            };
            if recovery {
                diagnostic.recovery_required = true;
                push_blocker(
                    &mut diagnostic,
                    RecoveryBlockerKind::ProcessAmbiguity,
                    "an exact launch or exit witness requires durable reconciliation",
                    RecoveryOperatorAction::FenceExactProcessAndObserveExit,
                );
            }
        }
        Ok(None) => {}
        Err(_) => {
            diagnostic.recovery_required = true;
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::DurabilityFailure,
                "the process launch or exit witness cannot be read and validated",
                RecoveryOperatorAction::PreserveBytesAndRepairDurableStorage,
            );
        }
    }

    // Modern fields describe the current format when both histories are present.
    // Every legacy blocker above remains in the diagnostic.
    #[cfg(unix)]
    inspect_process_witnesses(run_root, &mut diagnostic);

    let intent = match read_signed_intent(run_root) {
        Ok(intent) => intent,
        Err(_) => {
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::DurabilityFailure,
                "the signed intent cannot be read and validated",
                RecoveryOperatorAction::PreserveBytesAndRepairDurableStorage,
            );
            diagnostic.recovery_required = true;
            None
        }
    };
    let transaction = match read_release_transaction(run_root) {
        Ok(transaction) => transaction,
        Err(_) => {
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::DurabilityFailure,
                "the release transaction cannot be read and validated",
                RecoveryOperatorAction::PreserveBytesAndRepairDurableStorage,
            );
            diagnostic.recovery_required = true;
            None
        }
    };
    let intent_pending = intent.as_ref().is_some_and(|intent| {
        intent.requires_recovery()
            || matches!(
                intent.status,
                SignedIntentStatus::Prepared | SignedIntentStatus::Queued
            )
    });
    let release_pending = transaction
        .as_ref()
        .is_some_and(|transaction| !transaction.phase.terminal());
    diagnostic.recovery_required |= intent_pending || release_pending;

    // A persisted lease is evidence of unresolved process identity, not proof
    // of liveness. Preserve the diagnostic's existing terminal/unsigned rules
    // by observing it only while a signed transition remains unresolved.
    let process_lease_present = if intent_pending {
        match read_lease(run_root) {
            Ok(lease) => lease.is_some(),
            Err(_) => {
                push_blocker(
                    &mut diagnostic,
                    RecoveryBlockerKind::DurabilityFailure,
                    "the process lease cannot be read and decoded",
                    RecoveryOperatorAction::PreserveBytesAndRepairDurableStorage,
                );
                diagnostic.recovery_required = true;
                false
            }
        }
    } else {
        false
    };

    if let Some(intent) = intent.as_ref() {
        diagnostic.agent_id = Some(intent.agent_id.clone());
        diagnostic.intent_status = Some(intent.status);
        diagnostic.intent_sha256 = Some(intent.intent_sha256.clone());
        if (context.live_process_present || process_lease_present) && intent_pending {
            let detail = if context.live_process_present {
                "a live process still overlaps an unresolved signed transition"
            } else {
                "a durable process lease overlaps an unresolved signed transition; exact process liveness is unproven"
            };
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::ProcessAmbiguity,
                detail,
                RecoveryOperatorAction::FenceExactProcessAndObserveExit,
            );
        }
        if intent_pending
            && context
                .current_authority_epoch
                .is_some_and(|epoch| epoch != intent.authority_epoch)
        {
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::AuthorityEpochChange,
                "the durable intent was issued under a different daemon authority epoch",
                RecoveryOperatorAction::ReissueDecisionFromCurrentAuthorityEpoch,
            );
            diagnostic.recovery_required = true;
        }
    }

    if let Some(transaction) = transaction.as_ref() {
        diagnostic
            .agent_id
            .get_or_insert_with(|| transaction.agent_id.clone());
        diagnostic.release_transaction_phase = Some(transaction.phase);
        diagnostic.release_transaction_sha256 = Some(transaction.transaction_sha256.clone());
        if transaction.phase == ReleaseTransactionPhase::RecoveryRequired {
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::ReleaseStateAmbiguity,
                "the release transaction has no independently proven terminal CAS outcome",
                RecoveryOperatorAction::ReconcileFleetReleaseCas,
            );
        }
        if release_pending
            && let Some(observed_release) = context.observed_release.as_deref()
            && observed_release != transaction.source_release
            && observed_release != transaction.target_release
        {
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::ReleaseStateAmbiguity,
                "the observed release is neither the durable source nor target",
                RecoveryOperatorAction::ReconcileFleetReleaseCas,
            );
            diagnostic.recovery_required = true;
        }
        if release_pending
            && let Some(frontier) = context.current_admission_frontier_sha256.as_ref()
        {
            let drifted = [
                transaction.source_binding.as_ref(),
                transaction.target_binding.as_ref(),
            ]
            .into_iter()
            .flatten()
            .any(|binding| binding.admission_frontier_sha256 != frontier.as_str());
            if drifted {
                push_blocker(
                    &mut diagnostic,
                    RecoveryBlockerKind::FrontierDrift,
                    "the current Fleet admission frontier differs from the transaction witness",
                    RecoveryOperatorAction::RefreshAdmissionFrontierAndRejectStaleGrant,
                );
                diagnostic.recovery_required = true;
            }
        }
    }

    // Terminal records may describe different operations. An unsigned release
    // transaction is not required to have a signed intent.
    match (intent.as_ref(), transaction.as_ref()) {
        (Some(intent), Some(transaction))
            if intent_pending || (release_pending && transaction.grant_sha256.is_some()) =>
        {
            let mismatch = intent.agent_id != transaction.agent_id
                || intent.source_release != transaction.source_release
                || intent.target_release != transaction.target_release
                || transaction.grant_sha256.as_ref() != Some(&intent.grant_sha256)
                || transaction.authority_epoch != Some(intent.authority_epoch);
            if mismatch {
                push_blocker(
                    &mut diagnostic,
                    RecoveryBlockerKind::IntentMismatch,
                    "the signed intent and release transaction do not bind the same operation",
                    RecoveryOperatorAction::InspectExactIntentAndTransactionDigests,
                );
                diagnostic.recovery_required = true;
            }
        }
        (Some(_), None) if intent_pending => {
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::IntentMismatch,
                "an unresolved signed intent has no matching durable release transaction",
                RecoveryOperatorAction::InspectExactIntentAndTransactionDigests,
            );
            diagnostic.recovery_required = true;
        }
        (None, Some(transaction)) if release_pending && transaction.grant_sha256.is_some() => {
            push_blocker(
                &mut diagnostic,
                RecoveryBlockerKind::IntentMismatch,
                "a non-terminal release transaction has no matching signed intent",
                RecoveryOperatorAction::InspectExactIntentAndTransactionDigests,
            );
            diagnostic.recovery_required = true;
        }
        _ => {}
    }

    diagnostic.blockers.sort_by_key(|blocker| blocker.kind);
    diagnostic
}

#[cfg(unix)]
type ProcessWitnessObservation = (&'static str, String, bool);

#[cfg(unix)]
fn inspect_process_witnesses(run_root: &Path, diagnostic: &mut RecoveryDiagnostic) {
    let launch = crate::process_launch_witness::read(run_root).and_then(|record| {
        let Some(record) = record else {
            return Ok(None);
        };
        let completed =
            record.completed() && (!record.has_recovery_fence() || read_lease(run_root)?.is_none());
        Ok(Some((
            record.phase_label(),
            record.record_sha256().to_owned(),
            completed,
        )))
    });
    if let Some((phase, digest)) =
        inspect_process_witness(diagnostic, /*label*/ "main launch", launch)
    {
        diagnostic.process_launch_witness_phase = Some(phase);
        diagnostic.process_launch_witness_sha256 = Some(digest);
    }
    let exit = crate::process_exit_witness::read(run_root).map(|record| {
        record.map(|record| {
            (
                record.phase_label(),
                record.record_sha256().to_owned(),
                record.completed(),
            )
        })
    });
    if let Some((phase, digest)) =
        inspect_process_witness(diagnostic, /*label*/ "observed exit", exit)
    {
        diagnostic.process_exit_witness_phase = Some(phase);
        diagnostic.process_exit_witness_sha256 = Some(digest);
    }
    let absence = crate::process_absence_witness::read(run_root).map(|record| {
        record.map(|record| {
            (
                record.phase_label(),
                record.record_sha256().to_owned(),
                record.completed(),
            )
        })
    });
    if let Some((phase, digest)) =
        inspect_process_witness(diagnostic, /*label*/ "observed absence", absence)
    {
        diagnostic.process_absence_witness_phase = Some(phase);
        diagnostic.process_absence_witness_sha256 = Some(digest);
    }
}

#[cfg(unix)]
fn inspect_process_witness(
    diagnostic: &mut RecoveryDiagnostic,
    label: &str,
    observation: Result<Option<ProcessWitnessObservation>, crate::SupervisorError>,
) -> Option<(String, Sha256Digest)> {
    let (phase, raw_digest, completed) = match observation {
        Ok(Some(observation)) => observation,
        Ok(None) => return None,
        Err(_) => {
            diagnostic.recovery_required = true;
            push_blocker(
                diagnostic,
                RecoveryBlockerKind::DurabilityFailure,
                &format!("the {label} witness cannot be read and validated"),
                RecoveryOperatorAction::PreserveBytesAndRepairDurableStorage,
            );
            return None;
        }
    };
    let digest = match serde_json::from_value(serde_json::Value::String(raw_digest)) {
        Ok(digest) => digest,
        Err(_) => {
            diagnostic.recovery_required = true;
            push_blocker(
                diagnostic,
                RecoveryBlockerKind::DurabilityFailure,
                &format!("the {label} witness digest is invalid"),
                RecoveryOperatorAction::PreserveBytesAndRepairDurableStorage,
            );
            return None;
        }
    };
    if !completed {
        diagnostic.recovery_required = true;
        push_blocker(
            diagnostic,
            RecoveryBlockerKind::ProcessAmbiguity,
            &format!("the exact {label} witness has not reached durable completion"),
            RecoveryOperatorAction::FenceExactProcessAndObserveExit,
        );
    }
    Some((phase.to_owned(), digest))
}

fn push_blocker(
    diagnostic: &mut RecoveryDiagnostic,
    kind: RecoveryBlockerKind,
    detail: &str,
    operator_action: RecoveryOperatorAction,
) {
    if diagnostic
        .blockers
        .iter()
        .any(|blocker| blocker.kind == kind)
    {
        return;
    }
    diagnostic.blockers.push(RecoveryBlockerDiagnostic {
        kind,
        detail: detail.to_string(),
        operator_action,
    });
}

#[cfg(test)]
mod tests {
    use codex_hepta_contracts::AgentId;

    use super::*;
    use crate::DurableReleaseTransaction;
    use crate::H7H89ProductionTransition;
    use crate::ReleaseTransactionKind;
    use crate::SignedSupervisorIntent;
    use crate::release_transaction::write_release_transaction;
    use crate::signed_intent::write_intent;

    pub(super) fn unresolved_state(
        run_root: &Path,
    ) -> (SignedSupervisorIntent, DurableReleaseTransaction) {
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("fixed agent");
        let intent = SignedSupervisorIntent::new(
            Sha256Digest::for_bytes(b"grant"),
            agent.to_string(),
            H7H89ProductionTransition::Upgrade,
            "release-v1",
            "release-v2",
            /*expected_control_revision*/ 3,
            /*expected_lifecycle_generation*/ 7,
            /*authority_epoch*/ 11,
            SignedIntentStatus::RecoveryRequired,
        )
        .expect("intent");
        let transaction = DurableReleaseTransaction::new(
            agent.to_string(),
            ReleaseTransactionKind::Upgrade,
            "release-v1",
            "release-v2",
            Some("release-v1".to_string()),
            /*source_binding*/ None,
            /*target_binding*/ None,
            /*expected_release_state_generation*/ 4,
            /*expected_lifecycle_generation*/ 7,
        )
        .expect("transaction")
        .with_authority(intent.grant_sha256.clone(), intent.authority_epoch)
        .expect("authority")
        .with_phase(ReleaseTransactionPhase::RecoveryRequired)
        .expect("recovery phase");
        write_intent(run_root, &intent).expect("write intent");
        write_release_transaction(run_root, &transaction).expect("write transaction");
        (intent, transaction)
    }

    #[test]
    fn classifies_process_release_and_authority_blockers() {
        let dir = tempfile::tempdir().expect("temporary directory");
        unresolved_state(dir.path());
        let diagnostic = diagnose_recovery(
            dir.path(),
            &RecoveryDiagnosticContext {
                live_process_present: true,
                observed_release: Some("unknown-release".to_string()),
                current_authority_epoch: Some(12),
                current_admission_frontier_sha256: None,
            },
        );
        assert!(diagnostic.recovery_required);
        for kind in [
            RecoveryBlockerKind::ProcessAmbiguity,
            RecoveryBlockerKind::ReleaseStateAmbiguity,
            RecoveryBlockerKind::AuthorityEpochChange,
        ] {
            assert!(
                diagnostic
                    .blockers
                    .iter()
                    .any(|blocker| blocker.kind == kind)
            );
        }
    }

    #[test]
    fn corrupted_intent_maps_to_durability_failure_without_leaking_bytes() {
        let dir = tempfile::tempdir().expect("temporary directory");
        std::fs::write(dir.path().join(crate::SIGNED_INTENT_FILE), b"{truncated")
            .expect("corrupt intent");
        let diagnostic = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
        assert!(diagnostic.recovery_required);
        assert!(diagnostic.blockers.iter().any(|blocker| {
            blocker.kind == RecoveryBlockerKind::DurabilityFailure
                && !blocker.detail.contains("truncated")
        }));
    }

    #[test]
    fn empty_run_root_is_clean() {
        let dir = tempfile::tempdir().expect("temporary directory");
        let diagnostic = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
        assert!(!diagnostic.recovery_required);
        assert!(diagnostic.blockers.is_empty());
    }

    #[test]
    fn unsigned_release_recovery_does_not_require_a_signed_intent() {
        let dir = tempfile::tempdir().expect("temporary directory");
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("fixed agent");
        let transaction = DurableReleaseTransaction::new(
            agent.to_string(),
            ReleaseTransactionKind::Upgrade,
            "release-v1",
            "release-v2",
            Some("release-v1".to_string()),
            /*source_binding*/ None,
            /*target_binding*/ None,
            /*expected_release_state_generation*/ 4,
            /*expected_lifecycle_generation*/ 7,
        )
        .expect("unsigned transaction")
        .with_phase(ReleaseTransactionPhase::RecoveryRequired)
        .expect("recovery phase");
        write_release_transaction(dir.path(), &transaction).expect("write transaction");

        let diagnostic = diagnose_recovery(dir.path(), &RecoveryDiagnosticContext::default());
        assert!(diagnostic.recovery_required);
        assert_eq!(
            diagnostic
                .blockers
                .iter()
                .map(|blocker| blocker.kind)
                .collect::<Vec<_>>(),
            vec![RecoveryBlockerKind::ReleaseStateAmbiguity],
        );
    }
}

#[cfg(test)]
#[path = "recovery_diagnostic_lease_tests.rs"]
mod lease_tests;

#[cfg(test)]
#[path = "process_exit_diagnostic_tests.rs"]
mod original_process_exit_tests;
