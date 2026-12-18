//! Invoked inside the existing signed native owner/publication fixture.
//! Actual Linux proc observations are used; no mocked meter or RSS difference.

use codex_hepta_bellman_operator::LearnedOperatorError;
use codex_hepta_bellman_operator::StrictLearnedOperatorError;
use codex_hepta_bellman_operator::TerminalCellError;
use codex_hepta_bellman_operator::TerminalCellFitCostErrorV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_types::Digest32;

use crate::ProcessMemoryObservationErrorV2;
use crate::ProcessMemoryRefusalV2;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalProcessBudgetV2;
use crate::SharedTerminalProcessTrainingErrorV2 as ProcessError;
use crate::SharedTerminalProcessTrainingRequestV2;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;
use super::super::support::Fixture;

enum Case { Success, PreviousProcessPeak, Cancelled, InsufficientSamples }

pub(super) async fn exercise(
    fixture: &Fixture,
    policy_id: &Sha256Digest,
    dataset: &DatasetSnapshotReceiptV3,
    profile: &TerminalCellProfileV1,
    bindings: &[SignedDecisionReplayBindingV1],
    original: &SharedTerminalCandidateV1,
) {
    let before = fixture.learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap();
    for case in [Case::Success, Case::PreviousProcessPeak, Case::Cancelled, Case::InsufficientSamples] {
        let (control, cancel) = WorkControlV1::new(60_000, 4).unwrap();
        if matches!(case, Case::Cancelled) { cancel.cancel(); }
        let mut profile = profile.clone();
        if matches!(case, Case::InsufficientSamples) { profile.minimum_samples_per_action = 2; }
        let limit = if matches!(case, Case::PreviousProcessPeak) { 1 } else { u64::MAX };
        let attempt_id = super::super::support::id(match case {
            Case::Success => "process-success", Case::PreviousProcessPeak => "process-old-peak",
            Case::Cancelled => "process-cancelled", Case::InsufficientSamples => "process-insufficient",
        });
        let Reply::ProcessTrainingAttemptV2(attempt) = fixture.train(attempt_id,
            Request::TrainBoundProcessObservedV2(Box::new(SharedTerminalProcessTrainingRequestV2 {
                policy_id: policy_id.clone(), dataset: Box::new(dataset.clone()),
                profile, source_bindings: bindings.to_vec(), control,
                process_budget: SharedTerminalProcessBudgetV2::new(limit).unwrap(),
            })),
        ).await.expect("actual native process-observed request") else { panic!("attempt reply") };
        if !cfg!(target_os = "linux") {
            assert!(matches!(attempt.outcome(), Err(ProcessError::Memory(ProcessMemoryRefusalV2::Unobserved))));
            assert_eq!(attempt.process_work().before(), &Err(ProcessMemoryObservationErrorV2::UnsupportedPlatform));
            assert_eq!(attempt.process_work().after(), &Err(ProcessMemoryObservationErrorV2::UnsupportedPlatform));
            assert!(attempt.fit_work().is_none());
        } else {
            for sample in [attempt.process_work().before(), attempt.process_work().after()] {
                let sample = sample.as_ref().expect("real proc observation");
                assert_eq!(sample.pid(), std::process::id());
                assert_eq!(sample.status_digest(), Digest32::of_bytes(sample.raw_status()));
                assert!(sample.reported_peak_bytes() >= sample.reported_resident_bytes());
                assert!(sample.reported_resident_bytes() > 0);
            }
            match case {
                Case::Success => {
                    let candidate = attempt.outcome().expect("actual fitted artifact");
                    assert_eq!(candidate.artifact(), original.artifact());
                    assert_eq!(candidate.source_use_digest(), original.source_use_digest());
                    let work = attempt.fit_work().expect("actual fit");
                    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (2, 2));
                    assert_eq!(work.require_cell_update_memory(), Err(TerminalCellFitCostErrorV1::MemoryUnobserved));
                    assert_eq!(attempt.process_work().memory_admission(), Ok(()));
                    let retained_fit = work.clone();
                    let retained_process = attempt.process_work().clone();
                    let Error::ProcessTrainingAdmissionChangedV2(refused) =
                        SharedTerminalRuntimeOwnerV1::admission_changed_reply(Reply::ProcessTrainingAttemptV2(attempt))
                        else { panic!("retained process refusal") };
                    assert!(matches!(refused.outcome(), Err(ProcessError::AdmissionChanged)));
                    assert_eq!(refused.fit_work(), Some(&retained_fit));
                    assert_eq!(refused.process_work(), &retained_process);
                }
                Case::PreviousProcessPeak => {
                    assert!(matches!(attempt.outcome(), Err(ProcessError::Memory(ProcessMemoryRefusalV2::ReportedPeakExceeded))));
                    assert!(attempt.fit_work().is_none(), "the old process peak alone rejects before fit");
                }
                Case::Cancelled => {
                    assert!(matches!(attempt.outcome(), Err(ProcessError::Fit(SharedTerminalCellError::Cell(
                        TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                            LearnedOperatorError::WorkControl(WorkControlError::Cancelled))))))));
                    assert!(attempt.fit_work().is_none());
                }
                Case::InsufficientSamples => {
                    assert!(matches!(attempt.outcome(), Err(ProcessError::Fit(SharedTerminalCellError::Cell(
                        TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                            LearnedOperatorError::InsufficientCellSamples { .. })))))));
                    let work = attempt.fit_work().expect("actual partial fit");
                    assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (2, 0));
                }
            }
        }
        let after = fixture.learning.with_writer(|writer| writer.snapshot()).unwrap().unwrap();
        assert_eq!(after, before, "observation and training do not rewrite the source ledger");
    }
}
