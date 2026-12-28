use super::*;
use pretty_assertions::assert_eq;

#[test]
fn dual_journal_each_source_and_model_revocation_preserves_phase_and_actual_cost() -> TestResult {
    for round in 2..=5 {
        for index in 0..3 {
            let temp = Temp::new()?;
            let f = numerical::fixture(
                /*width*/ 1024,
                /*actions*/ 6,
                /*rows*/ 2,
                numerical::Prior::Zero,
            )?;
            let mut journal = open(&temp, owners(&f)?)?;
            let mut learner = f.learner()?;
            let request = numerical::request(&learner)?;
            let preview = journal.preview(&learner, &request)?;
            let mut authority = Authority::install(&temp, &preview)?;
            authority.mode = Mode::ChangeAt {
                round,
                index,
                revision: 0,
            };
            let out = journal
                .admit(&mut learner, &request, &mut authority)?
                .run_with(|entry| entry.usage().digest())?;
            let expected = if index < 2 {
                E::SourceUseDenied
            } else {
                E::ModelUpdateDenied
            };
            assert_eq!(out.storage, Ok(()), "phase {round}, owner {index}");
            assert_eq!(
                out.qualification,
                Err(expected),
                "phase {round}, owner {index}"
            );
            assert_eq!(out.recorded_outcome.attempt.is_some(), round >= 3);
            assert_eq!(out.consumer.is_some(), round == 5);
            assert_eq!(out.after_consumer.is_some(), round == 5);
            assert_eq!(authority.reads[0], authority.reads[1]);
            assert_eq!(authority.reads[2], authority.reads[0] + 1);
            if let Some(attempt) = &out.recorded_outcome.attempt {
                assert!(attempt.fit_attempted && attempt.fitter_call_elapsed_nanos > 0);
                assert!(attempt.numerical.is_some());
                assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
            }
            let status = journal.readback(&request)?;
            let CellHeadDualTrainingStatusV1::OutcomeRecorded { outcome, .. } = status else {
                return Err("missing historical outcome".into());
            };
            assert_eq!(*outcome, out.recorded_outcome);
            let used = journal.with_recorded_completion(
                &request,
                &mut authority,
                |_| "should not enter",
            )?;
            assert!(used.qualification.is_err());
            assert!(used.consumer.is_none());
        }
    }
    Ok(())
}

#[test]
fn dual_journal_changed_but_current_grant_cannot_reauthorize_old_attempt() -> TestResult {
    for index in 0..3 {
        let temp = Temp::new()?;
        let f = numerical::fixture(
            /*width*/ 1024,
            /*actions*/ 6,
            /*rows*/ 2,
            numerical::Prior::Zero,
        )?;
        let mut journal = open(&temp, owners(&f)?)?;
        let mut learner = f.learner()?;
        let request = numerical::request(&learner)?;
        let preview = journal.preview(&learner, &request)?;
        let mut authority = Authority::install(&temp, &preview)?;
        authority.mode = Mode::ChangeAt {
            round: 3,
            index,
            revision: 2,
        };
        let out = journal
            .admit(&mut learner, &request, &mut authority)?
            .run_with(|_| "no")?;
        assert_eq!(out.storage, Ok(()));
        assert_eq!(out.qualification, Err(E::AuthorizationChanged));
        assert!(
            out.recorded_outcome
                .attempt
                .as_ref()
                .is_some_and(|a| a.fit_attempted)
        );
        assert!(
            out.recorded_outcome
                .before_record
                .sources
                .iter()
                .all(Result::is_ok)
        );
        assert!(out.recorded_outcome.before_record.model_update.is_ok());
        assert!(out.consumer.is_none());
        let used = journal.with_recorded_completion(&request, &mut authority, |_| "no")?;
        assert_eq!(used.qualification, Err(E::AuthorizationChanged));
        assert!(used.consumer.is_none());
    }
    Ok(())
}

#[test]
fn dual_journal_real_entry_fence_refusal_is_durable_without_a_fit() -> TestResult {
    let temp = Temp::new()?;
    let f = numerical::fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        numerical::Prior::Zero,
    )?;
    let mut journal = open(&temp, owners(&f)?)?;
    let mut learner = f.learner()?;
    let request = numerical::request(&learner)?;
    let preview = journal.preview(&learner, &request)?;
    let mut authority = Authority::install(&temp, &preview)?;
    authority.mode = Mode::EntryClosed;
    let out = journal
        .admit(&mut learner, &request, &mut authority)?
        .run_with(|_| "no")?;
    assert_eq!(out.storage, Ok(()));
    assert_eq!(out.qualification, Err(E::ModelUpdateDenied));
    assert_eq!(out.model_scope_exit, Err(E::ModelUpdateDenied));
    assert!(out.recorded_outcome.attempt.is_none() && learner.attempt_receipt().is_none());
    assert!(out.consumer.is_none());
    assert_eq!(authority.entries, 0);
    assert_eq!(authority.reads, [4, 4, 5]);
    assert!(matches!(
        journal.readback(&request)?,
        CellHeadDualTrainingStatusV1::OutcomeRecorded { .. }
    ));
    Ok(())
}

#[test]
fn dual_journal_wrapper_exit_denial_keeps_executed_fit_and_consumer_value() -> TestResult {
    let temp = Temp::new()?;
    let f = numerical::fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        numerical::Prior::Zero,
    )?;
    let mut journal = open(&temp, owners(&f)?)?;
    let mut learner = f.learner()?;
    let request = numerical::request(&learner)?;
    let preview = journal.preview(&learner, &request)?;
    let mut authority = Authority::install(&temp, &preview)?;
    authority.mode = Mode::ExitRevokes;
    let out = journal
        .admit(&mut learner, &request, &mut authority)?
        .run_with(|entry| entry.usage().digest())?;
    assert_eq!(out.storage, Ok(()));
    assert_eq!(out.consumer, Some(preview.digest()));
    assert_eq!(out.model_scope_exit, Err(E::ModelUpdateDenied));
    assert_eq!(out.qualification, Err(E::ModelUpdateDenied));
    let attempt = out
        .recorded_outcome
        .attempt
        .ok_or("wrapper hid numerical attempt")?;
    assert!(attempt.fit_attempted && attempt.numerical.is_some());
    assert_eq!(authority.reads, [5, 5, 7]);
    let CellHeadDualTrainingStatusV1::OutcomeRecorded { outcome, .. } =
        journal.readback(&request)?
    else {
        return Err("lost outcome".into());
    };
    assert_eq!(outcome.attempt, Some(attempt));
    Ok(())
}
