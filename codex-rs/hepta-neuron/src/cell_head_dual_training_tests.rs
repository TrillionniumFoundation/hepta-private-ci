use super::*;
use crate::cell_head_training::tests::support::Temp;
use crate::*;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
#[path = "cell_head_dual_update_test_support.rs"]
mod numerical;
use numerical::TestResult;
#[path = "cell_head_dual_training_test_support.rs"]
mod support;
use support::*;
#[path = "cell_head_dual_training_postcheck_tests.rs"]
mod postcheck;
#[path = "cell_head_dual_training_recovery_tests.rs"]
mod recovery;

#[test]
fn dual_journal_actual_1024_fit_durable_record_and_guarded_cold_read() -> TestResult {
    let temp = Temp::new()?;
    let f = numerical::fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        numerical::Prior::Zero,
    )?;
    let owners = owners(&f)?;
    let mut journal = open(&temp, owners.clone())?;
    let mut learner = f.learner()?;
    let request = numerical::request(&learner)?;
    assert_eq!(request::decode(&request::encode(&request)?)?, request);
    let preview = journal.preview(&learner, &request)?;
    assert_eq!(preview.inputs().binding.feature_width, 1024);
    assert_eq!(preview.inputs().request.action_mask().scalar_count(), 6150);
    let mut authority = Authority::install(&temp, &preview)?;
    let out = journal
        .admit(&mut learner, &request, &mut authority)?
        .run_with(|entry| entry.usage().digest())?;
    assert_eq!(out.storage, Ok(()));
    assert_eq!(out.model_scope_exit, Ok(()));
    assert_eq!(out.qualification, Ok(()));
    assert_eq!(out.consumer, Some(preview.digest()));
    let attempt = out
        .recorded_outcome
        .attempt
        .as_ref()
        .ok_or("missing actual attempt")?;
    assert!(attempt.fit_attempted && attempt.numerical.is_some());
    assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        out.recorded_outcome
            .artifact
            .as_ref()
            .ok_or("missing candidate")?
            .head()
            .input_width(),
        1024
    );
    assert_eq!(authority.reads, [5, 5, 6]);
    let recorded = journal.readback(&request)?;
    assert!(matches!(
        &recorded,
        CellHeadDualTrainingStatusV1::OutcomeRecorded { .. }
    ));
    let bytes = std::fs::read(temp.0.join("dual-training"))?;
    let witness_bytes = std::fs::read(temp.0.join("dual-witness"))?;
    let mut duplicate = f.learner()?;
    assert_eq!(
        journal
            .admit(&mut duplicate, &request, &mut authority)
            .map(|_| ()),
        Err(E::AttemptAlreadyAdmitted)
    );
    assert!(duplicate.attempt_receipt().is_none());
    assert_eq!(std::fs::read(temp.0.join("dual-training"))?, bytes);
    assert_eq!(std::fs::read(temp.0.join("dual-witness"))?, witness_bytes);
    drop(journal);
    let mut cold = open(&temp, owners)?;
    assert_eq!(cold.readback(&request)?, recorded);
    let used = cold.with_recorded_completion(&request, &mut authority, |entry| {
        entry.outcome().attempt.clone()
    })?;
    assert_eq!(used.qualification, Ok(()));
    assert_eq!(used.model_scope_exit, Ok(()));
    assert_eq!(used.consumer, Some(Some(attempt.clone())));
    assert_eq!(std::fs::read(temp.0.join("dual-training"))?, bytes);
    assert_eq!(std::fs::read(temp.0.join("dual-witness"))?, witness_bytes);
    Ok(())
}

#[test]
fn dual_journal_complete_row_mask_plan_and_owner_bindings_are_cold_checked() -> TestResult {
    let temp = Temp::new()?;
    let f = numerical::fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        numerical::Prior::Zero,
    )?;
    let owners = owners(&f)?;
    let mut journal = open(&temp, owners.clone())?;
    let learner = f.learner()?;
    let request = numerical::request(&learner)?;
    let preview = journal.preview(&learner, &request)?;
    for mutation in 0..5 {
        let mut inputs = preview.inputs().clone();
        match mutation {
            0 => inputs.binding.spec.feature_input_width = 14,
            1 => {
                inputs.request.action_mask =
                    CellHeadDualActionMaskV1::from_shape(/*input*/ 1023, /*actions*/ 6)?
            }
            2 => {
                inputs.source_grants[0].rows.remove(0);
            }
            3 => inputs.material_observations[0] = b'[',
            4 => inputs.request.budget.maximum_steps -= 1,
            _ => unreachable!(),
        };
        assert!(material::validate_inputs(&owners, &inputs).is_err());
    }
    let mut wrong = request::encode(&request)?;
    wrong.push(b' ');
    assert!(request::decode(&wrong).is_err());
    let mut missing = owners;
    missing.sources.remove(0);
    assert!(material::validate_inputs(&missing, preview.inputs()).is_err());
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}
