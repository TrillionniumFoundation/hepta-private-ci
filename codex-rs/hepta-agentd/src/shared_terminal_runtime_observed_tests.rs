//! Extend the existing native Fleet/Memory/ledger fixture with observed fitting.
//! This helper is invoked by its existing full publication/load/current-use test.

use codex_hepta_bellman_operator::LearnedOperatorError;
use codex_hepta_bellman_operator::StrictLearnedOperatorError;
use codex_hepta_bellman_operator::TerminalCellError;
use codex_hepta_bellman_operator::TerminalCellFitCostErrorV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_types::AuthorityPosture;

use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;
use super::super::support::Fixture;

enum Case { Success, ShortBudget, Cancelled, InsufficientSamples, MissingRelation }

pub(super) async fn exercise(
    fixture: &Fixture,
    policy_id: &Sha256Digest,
    dataset: &DatasetSnapshotReceiptV3,
    profile: &TerminalCellProfileV1,
    bindings: &[SignedDecisionReplayBindingV1],
    original: &SharedTerminalCandidateV1,
) {
    let before = fixture.learning.with_writer(|writer| writer.snapshot())
        .expect("actual owner").expect("snapshot");
    for case in [Case::Success, Case::ShortBudget, Case::Cancelled,
        Case::InsufficientSamples, Case::MissingRelation] {
        let maximum = if matches!(case, Case::ShortBudget) { 3 } else { 4 };
        let (control, cancellation) = WorkControlV1::new(60_000, maximum).expect("bounded work");
        if matches!(case, Case::Cancelled) { cancellation.cancel(); }
        let mut selected_profile = profile.clone();
        if matches!(case, Case::InsufficientSamples) {
            selected_profile.minimum_samples_per_action = 2;
        }
        let mut selected_bindings = bindings.to_vec();
        if matches!(case, Case::MissingRelation) { selected_bindings.pop(); }
        let attempt_id = super::super::support::id(match case {
            Case::Success => "observed-success", Case::ShortBudget => "observed-short-budget",
            Case::Cancelled => "observed-cancelled", Case::InsufficientSamples => "observed-insufficient",
            Case::MissingRelation => "observed-missing-relation",
        });
        let Reply::TrainingAttempt(attempt) = fixture.train(attempt_id, Request::TrainBoundObserved {
            policy_id: policy_id.clone(),
            dataset: Box::new(dataset.clone()),
            profile: selected_profile,
            source_bindings: selected_bindings,
            control,
        }).await.expect("native attempt reply") else { panic!("expected observed attempt") };
        match case {
            Case::Success => {
                let candidate = attempt.outcome().expect("actual fitted candidate");
                assert_eq!(candidate.artifact(), original.artifact());
                assert_eq!(candidate.source_use_digest(), original.source_use_digest());
                assert_eq!(candidate.artifact().authority, AuthorityPosture::DENY_ALL);
                let work = attempt.fit_work().expect("fit entered");
                assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (2, 2));
                assert_eq!(work.dataset_digest(), dataset.snapshot.dataset_digest);
                assert_eq!(work.artifact_id(), &profile.artifact_id);
                assert_eq!(work.generation(), profile.generation);
                assert_eq!(work.required_units(), Some(4));
                assert_eq!(work.require_cell_update_memory(), Err(TerminalCellFitCostErrorV1::MemoryUnobserved));
                let micros = u128::from(work.elapsed_micros_ceil().expect("elapsed representable"));
                assert_eq!(micros, work.elapsed().as_nanos().div_ceil(1_000));
                let retained = work.clone();
                // Exercise the exact post-admission conversion with a real attempt;
                // this is not a synthetic race or a claimed live Fleet transition.
                let Error::ObservedTrainingAdmissionChanged(refused) =
                    SharedTerminalRuntimeOwnerV1::admission_changed_reply(Reply::TrainingAttempt(attempt))
                    else { panic!("expected retained admission refusal") };
                assert!(matches!(refused.outcome(), Err(SharedTerminalCellError::Binding("native owner admission changed"))));
                assert_eq!(refused.fit_work(), Some(&retained));
            }
            Case::ShortBudget => {
                assert!(matches!(attempt.outcome(), Err(SharedTerminalCellError::Cell(
                    TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                        LearnedOperatorError::WorkControl(WorkControlError::OperationBudgetExceeded)))))));
                let work = attempt.fit_work().expect("fit admission measured");
                assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (0, 0));
                assert_eq!(work.required_units(), Some(4));
            }
            Case::Cancelled => {
                assert!(matches!(attempt.outcome(), Err(SharedTerminalCellError::Cell(
                    TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                        LearnedOperatorError::WorkControl(WorkControlError::Cancelled)))))));
                assert!(attempt.fit_work().is_none(), "fit was never entered");
            }
            Case::InsufficientSamples => {
                let work = attempt.fit_work().expect("actual partial work");
                assert_eq!((work.completed_sample_units(), work.completed_cell_units()), (2, 0));
                let retained = work.clone();
                let Error::ObservedTrainingAdmissionChanged(refused) =
                    SharedTerminalRuntimeOwnerV1::admission_changed_reply(Reply::TrainingAttempt(attempt))
                    else { panic!("expected retained admission refusal") };
                assert!(matches!(refused.outcome(), Err(SharedTerminalCellError::Cell(
                    TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                        LearnedOperatorError::InsufficientCellSamples { .. }))))));
                assert_eq!(refused.fit_work(), Some(&retained), "original error and work survive");
            }
            Case::MissingRelation => {
                assert!(matches!(attempt.outcome(), Err(SharedTerminalCellError::SourceRelation(_))));
                assert!(attempt.fit_work().is_none(), "signed relation rejected before fitting");
            }
        }
        let after = fixture.learning.with_writer(|writer| writer.snapshot())
            .expect("actual owner").expect("snapshot");
        assert_eq!(after, before, "training does not rewrite the source ledger");
    }
}
