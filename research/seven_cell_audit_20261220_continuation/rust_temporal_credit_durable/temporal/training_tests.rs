use crate::source_fixture::Fixture;
use crate::source_fixture::NOW;
use crate::training_authority_fixture::revoke;
use crate::training_fixture::Case;
use crate::*;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::TemporalCreditError;
use pretty_assertions::assert_eq;
use std::fs;
use std::sync::atomic::Ordering;

fn complete(case: Case) -> ScalarCreditCompletionV1 {
    let mut journal = case.create();
    let mut authority = case.authority();
    authority.issue(&journal.preview(case.material.clone()).unwrap());
    let permit = journal
        .admit(case.material.clone(), &mut authority)
        .unwrap();
    case.snapshot("admitted");
    let mut loaded = case.fixture.load();
    let completion = permit.run(case.fixture.owners(), &mut loaded, NOW).unwrap();
    assert_eq!(completion.attempt.credit_calls_attempted, 1);
    assert_eq!(authority.consumer_entries, 1);
    case.snapshot("completed");
    let status = journal.readback().unwrap();
    assert!(
        matches!(&status,TemporalCreditStatusV1::Completed {completion:c,..} if **c==completion)
    );
    drop(journal);
    let mut cold = case.cold();
    assert_eq!(cold.readback().unwrap(), status);
    assert!(matches!(
        cold.admit(case.material.clone(), &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert_eq!(authority.consumer_entries, 1);
    println!(
        "DURABLE_COMPLETED {:?} original_credit_calls=1 cold_additional_calls=0",
        case.directory
    );
    completion
}
#[test]
fn actual_candidate_is_durable_and_cold_data_cannot_reissue() {
    let completion = complete(Case::new("candidate", Fixture::new(None)));
    assert!(matches!(
        completion.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    assert!(completion.candidate_payload.is_some());
}
#[test]
fn original_no_update_and_credit_error_are_retained_as_their_original_outcomes() {
    let mut zero = Fixture::new(None);
    zero.rows[0].modulator_q24 = 0;
    let completion = complete(Case::new("no-update", zero));
    assert_eq!(completion.attempt.result, Ok(CellUpdateOutcomeV1::NoUpdate));
    let mut invalid = Fixture::new(None);
    invalid.rows[0].available_sequence = 3;
    let completion = complete(Case::new("credit-error", invalid));
    assert_eq!(
        completion.attempt.credit_error,
        Some(TemporalCreditError::FutureFeedback)
    );
    assert!(completion.attempt.result.is_err());
}
#[test]
fn current_source_and_both_authorities_are_rechecked_before_the_actual_proposal() {
    for kind in ["source", "model", "current"] {
        let case = Case::new(&format!("precheck-{kind}"), Fixture::new(None));
        let mut journal = case.create();
        let mut authority = case.authority();
        authority.issue(&journal.preview(case.material.clone()).unwrap());
        let permit = journal
            .admit(case.material.clone(), &mut authority)
            .unwrap();
        case.snapshot("admitted");
        let mut loaded = case.fixture.load();
        let now = if kind == "current" {
            case.clock.store(5001, Ordering::SeqCst);
            5001
        } else {
            revoke(&case.policy_path(), kind == "source");
            NOW
        };
        let failure = permit
            .run(case.fixture.owners(), &mut loaded, now)
            .unwrap_err();
        if kind == "source" {
            assert!(matches!(
                &failure.error,
                TemporalCreditTrainingErrorV1::Storage(E::SourceUseDenied)
            ));
        } else if kind == "model" {
            assert!(matches!(
                &failure.error,
                TemporalCreditTrainingErrorV1::Storage(E::ModelUpdateDenied)
            ));
        } else {
            assert!(matches!(
                &failure.error,
                TemporalCreditTrainingErrorV1::Source(_)
            ));
        }
        assert!(failure.observed_completion.is_none());
        assert_eq!(failure.proposal_entries, 0);
        assert_eq!(failure.source_consumer_entries, 0);
        assert_eq!(failure.model_consumer_entries, u32::from(kind == "current"));
        assert!(matches!(
            journal.readback().unwrap(),
            TemporalCreditStatusV1::AdmittedUnknown(_)
        ));
        case.record_failure(&failure);
        case.snapshot("after-rejection");
        drop(journal);
        let mut cold = case.cold();
        assert!(matches!(
            cold.readback().unwrap(),
            TemporalCreditStatusV1::AdmittedUnknown(_)
        ));
        assert!(matches!(
            cold.admit(case.material.clone(), &mut authority),
            Err(E::AttemptAlreadyAdmitted)
        ));
        println!(
            "CURRENT_RUN_REJECTED kind={kind} proposal_entries=0 this_run_credit_calls=0 historical_calls=unknown"
        );
    }
}
#[test]
fn admission_ack_uncertainty_never_returns_or_recovers_a_permit() {
    let case = Case::new("admission-ack", Fixture::new(None));
    let mut journal = case.create_lost_ack(1);
    let mut authority = case.authority();
    authority.issue(&journal.preview(case.material.clone()).unwrap());
    assert!(matches!(
        journal.admit(case.material.clone(), &mut authority),
        Err(E::CommitUncertain)
    ));
    assert_eq!(authority.consumer_entries, 0);
    assert_eq!(journal.readback(), Err(E::CommitUncertain));
    case.snapshot("admission-uncertain");
    let bytes = fs::read(case.directory.join("training")).unwrap();
    let witness = fs::read(case.directory.join("training-witness")).unwrap();
    journal.recover().unwrap();
    assert!(matches!(
        journal.readback().unwrap(),
        TemporalCreditStatusV1::AdmittedUnknown(_)
    ));
    assert_eq!(fs::read(case.directory.join("training")).unwrap(), bytes);
    assert_eq!(
        fs::read(case.directory.join("training-witness")).unwrap(),
        witness
    );
    assert!(matches!(
        journal.admit(case.material.clone(), &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    case.snapshot("admitted-recovered");
    drop(journal);
    let mut cold = case.cold();
    assert!(matches!(
        cold.readback().unwrap(),
        TemporalCreditStatusV1::AdmittedUnknown(_)
    ));
    assert!(matches!(
        cold.admit(case.material.clone(), &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert_eq!(authority.consumer_entries, 0);
    println!(
        "ADMISSION_ACK_UNCERTAIN permit_returned=false this_admission_consumer_entries=0 historical_calls=unknown"
    );
}
#[test]
fn completion_ack_uncertainty_recovers_the_exact_original_attempt_without_credit() {
    let case = Case::new("completion-ack", Fixture::new(None));
    let mut journal = case.create_lost_ack(2);
    let mut authority = case.authority();
    authority.issue(&journal.preview(case.material.clone()).unwrap());
    let permit = journal
        .admit(case.material.clone(), &mut authority)
        .unwrap();
    case.snapshot("admitted");
    let mut loaded = case.fixture.load();
    let failure = permit
        .run(case.fixture.owners(), &mut loaded, NOW)
        .unwrap_err();
    assert!(matches!(
        &failure.error,
        TemporalCreditTrainingErrorV1::Storage(E::CommitUncertain)
    ));
    assert_eq!(
        (
            failure.model_consumer_entries,
            failure.source_consumer_entries,
            failure.proposal_entries
        ),
        (1, 1, 1)
    );
    let original = failure
        .observed_completion
        .as_ref()
        .unwrap()
        .as_ref()
        .clone();
    assert_eq!(original.attempt.credit_calls_attempted, 1);
    assert_eq!(journal.readback(), Err(E::CommitUncertain));
    case.record_failure(&failure);
    case.snapshot("completion-uncertain");
    journal.recover().unwrap();
    assert!(
        matches!(journal.readback().unwrap(),TemporalCreditStatusV1::Completed {completion,..} if *completion==original)
    );
    case.snapshot("completed-recovered");
    drop(journal);
    let mut cold = case.cold();
    assert!(
        matches!(cold.readback().unwrap(),TemporalCreditStatusV1::Completed {completion,..} if *completion==original)
    );
    assert!(matches!(
        cold.admit(case.material.clone(), &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert_eq!(authority.consumer_entries, 1);
    println!("COMPLETION_ACK_UNCERTAIN original_credit_calls=1 cold_additional_calls=0");
}
#[test]
fn cold_empty_is_data_only_even_with_a_new_original_empty_file() {
    let case = Case::new("cold-empty", Fixture::new(None));
    let mut journal = case.cold_empty();
    let mut authority = case.authority();
    assert_eq!(journal.readback().unwrap(), TemporalCreditStatusV1::Empty);
    assert!(matches!(
        journal.preview(case.material.clone()),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert!(matches!(
        journal.admit(case.material.clone(), &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert_eq!(
        (
            authority.source_reads,
            authority.model_reads,
            authority.consumer_entries
        ),
        (0, 0, 0)
    );
    case.snapshot("empty");
    drop(journal);
    let mut cold = case.cold();
    assert_eq!(cold.readback().unwrap(), TemporalCreditStatusV1::Empty);
    assert!(matches!(
        cold.admit(case.material.clone(), &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    println!("COLD_EMPTY permit_returned=false authorization_reads=0");
}
