//! Public API classification regressions. All observations and digests below
//! are synthetic; these tests do not produce physical fault-injection evidence.

use codex_hepta_learning_artifacts::DurabilityBoundaryV1;
use codex_hepta_learning_artifacts::DurabilityCaseEvidenceV1;
use codex_hepta_learning_artifacts::DurabilityEvidenceIdentityV1;
use codex_hepta_learning_artifacts::DurabilityFaultV1;
use codex_hepta_learning_artifacts::DurabilityObservationV1;
use codex_hepta_learning_artifacts::DurabilityQualificationReportV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const PHYSICAL_FAULTS: [DurabilityFaultV1; 3] = [
    DurabilityFaultV1::ForcedUnmount,
    DurabilityFaultV1::VmPowerCut,
    DurabilityFaultV1::DelayedWrite,
];

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn complete_pre_ack_matrix() -> DurabilityQualificationReportV1 {
    DurabilityQualificationReportV1 {
        identity: DurabilityEvidenceIdentityV1 {
            source_commit: digest("synthetic commit"),
            source_tree: digest("synthetic tree"),
            binary_digest: digest("synthetic binary"),
            runner_image_digest: digest("synthetic runner"),
            kernel_profile_digest: digest("synthetic kernel"),
            filesystem_profile_digest: digest("synthetic filesystem"),
            block_device_profile_digest: digest("synthetic block device"),
            target_host_id: StableId::new("synthetic-classification-host").expect("host ID"),
        },
        attempt_id: StableId::new("synthetic-classification-attempt").expect("attempt ID"),
        started_at: 10,
        completed_at: 20,
        cases: DurabilityBoundaryV1::ALL
            .into_iter()
            .flat_map(|boundary| {
                DurabilityFaultV1::ALL
                    .into_iter()
                    .map(move |fault| DurabilityCaseEvidenceV1 {
                        boundary,
                        fault,
                        observation: if matches!(
                            fault,
                            DurabilityFaultV1::OldDirectorySnapshotRestore
                                | DurabilityFaultV1::OldSingleFileRestore
                        ) {
                            DurabilityObservationV1::RollbackRejected
                        } else {
                            DurabilityObservationV1::RecoveryRequired
                        },
                        operation_digest: digest("synthetic operation"),
                        pre_fault_state_digest: digest("synthetic before"),
                        post_restart_state_digest: digest("synthetic after"),
                        retained_log_digest: digest("synthetic retained log"),
                        acknowledgement_returned_before_fault: false,
                        independently_observed: fault.requires_external_host_control(),
                    })
            })
            .collect(),
        independent_operator_digest: digest("synthetic operator"),
    }
}

fn case_mut(
    report: &mut DurabilityQualificationReportV1,
    boundary: DurabilityBoundaryV1,
    fault: DurabilityFaultV1,
) -> &mut DurabilityCaseEvidenceV1 {
    report
        .cases
        .iter_mut()
        .find(|case| case.boundary == boundary && case.fault == fault)
        .expect("closed matrix contains the requested case")
}

fn supplied_post_ack_recovery_matrix() -> DurabilityQualificationReportV1 {
    let mut report = complete_pre_ack_matrix();
    for fault in PHYSICAL_FAULTS {
        let case = case_mut(&mut report, DurabilityBoundaryV1::RestartReopen, fault);
        case.acknowledgement_returned_before_fault = true;
        case.observation = DurabilityObservationV1::ExactStateRecovered;
        case.post_restart_state_digest = case.pre_fault_state_digest;
    }
    report
}

#[test]
fn complete_pre_ack_matrix_does_not_classify_as_physical_durability() {
    for observation in [
        DurabilityObservationV1::RecoveryRequired,
        DurabilityObservationV1::RejectedBeforeEffect,
    ] {
        let mut report = complete_pre_ack_matrix();
        for case in &mut report.cases {
            case.observation = observation;
        }
        assert_eq!(report.validate_complete(), Ok(()));
        assert!(!report.external_physical_durability_proved());
    }
}

#[test]
fn every_physical_fault_needs_its_own_post_ack_recovery() {
    for missing_fault in PHYSICAL_FAULTS {
        let mut report = supplied_post_ack_recovery_matrix();
        let case = case_mut(
            &mut report,
            DurabilityBoundaryV1::RestartReopen,
            missing_fault,
        );
        case.acknowledgement_returned_before_fault = false;
        case.observation = DurabilityObservationV1::RecoveryRequired;
        assert_eq!(report.validate_complete(), Ok(()));
        assert!(!report.external_physical_durability_proved());
    }
}

#[test]
fn pre_ack_boundary_cannot_supply_required_post_ack_recovery() {
    for fault in PHYSICAL_FAULTS {
        let mut report = supplied_post_ack_recovery_matrix();
        let after_ack = case_mut(&mut report, DurabilityBoundaryV1::RestartReopen, fault);
        after_ack.acknowledgement_returned_before_fault = false;
        after_ack.observation = DurabilityObservationV1::RecoveryRequired;
        let before_ack = case_mut(&mut report, DurabilityBoundaryV1::FileSync, fault);
        before_ack.acknowledgement_returned_before_fault = true;
        before_ack.observation = DurabilityObservationV1::ExactStateRecovered;
        before_ack.post_restart_state_digest = before_ack.pre_fault_state_digest;
        assert_eq!(report.validate_complete(), Ok(()));
        assert!(!report.external_physical_durability_proved());
    }
}

#[test]
fn acknowledged_recovery_requires_identical_state_digests() {
    for fault in PHYSICAL_FAULTS {
        let mut report = supplied_post_ack_recovery_matrix();
        let case = case_mut(&mut report, DurabilityBoundaryV1::RestartReopen, fault);
        case.post_restart_state_digest = digest("different recovered state");
        assert_eq!(report.validate_complete(), Ok(()));
        assert!(!report.external_physical_durability_proved());
    }
}

#[test]
fn every_acknowledged_physical_case_requires_exact_recovery() {
    for fault in PHYSICAL_FAULTS {
        for observation in [
            DurabilityObservationV1::ExactRetryReturnedOriginalReceipt,
            DurabilityObservationV1::RollbackRejected,
            DurabilityObservationV1::ExactStateRecovered,
        ] {
            let mut report = supplied_post_ack_recovery_matrix();
            let case = case_mut(&mut report, DurabilityBoundaryV1::Acknowledgement, fault);
            case.acknowledgement_returned_before_fault = true;
            case.observation = observation;
            if observation != DurabilityObservationV1::ExactStateRecovered {
                case.post_restart_state_digest = case.pre_fault_state_digest;
            }
            // Matching state digests cannot upgrade a non-recovery outcome;
            // an exact-state label cannot override different state digests.
            assert_eq!(report.validate_complete(), Ok(()));
            assert!(!report.external_physical_durability_proved());
        }
    }
}

#[test]
fn consistent_supplied_post_ack_reports_are_eligible_for_classification() {
    for boundary in [
        DurabilityBoundaryV1::Acknowledgement,
        DurabilityBoundaryV1::RestartReopen,
    ] {
        let mut report = complete_pre_ack_matrix();
        for fault in PHYSICAL_FAULTS {
            let case = case_mut(&mut report, boundary, fault);
            case.acknowledgement_returned_before_fault = true;
            case.observation = DurabilityObservationV1::ExactStateRecovered;
            case.post_restart_state_digest = case.pre_fault_state_digest;
        }
        assert_eq!(report.validate_complete(), Ok(()));
        assert!(report.external_physical_durability_proved());
    }
}

#[test]
fn rollback_rejection_remains_independent_of_physical_recovery() {
    let mut report = supplied_post_ack_recovery_matrix();
    for case in &mut report.cases {
        if matches!(
            case.fault,
            DurabilityFaultV1::OldDirectorySnapshotRestore
                | DurabilityFaultV1::OldSingleFileRestore
        ) {
            case.acknowledgement_returned_before_fault = true;
            assert_eq!(case.observation, DurabilityObservationV1::RollbackRejected);
        }
    }
    assert_eq!(report.validate_complete(), Ok(()));
    assert!(report.external_physical_durability_proved());
}

#[test]
fn indeterminate_external_faults_never_classify_as_physical_proof() {
    for fault in DurabilityFaultV1::ALL {
        if !fault.requires_external_host_control() {
            continue;
        }
        let mut report = supplied_post_ack_recovery_matrix();
        case_mut(&mut report, DurabilityBoundaryV1::Write, fault).observation =
            DurabilityObservationV1::EffectIndeterminate;
        assert_eq!(report.validate_complete(), Ok(()));
        assert!(!report.external_physical_durability_proved());
    }
}
