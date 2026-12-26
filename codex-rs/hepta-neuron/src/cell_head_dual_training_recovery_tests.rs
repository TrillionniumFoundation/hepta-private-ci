use super::*;
use pretty_assertions::assert_eq;

#[test]
fn dual_journal_unknown_admission_and_uncertain_witness_never_refit() -> TestResult {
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
    let preview = journal.preview(&learner, &request)?;
    let mut authority = Authority::install(&temp, &preview)?;
    drop(journal.admit(&mut learner, &request, &mut authority)?);
    assert!(learner.attempt_receipt().is_none());
    drop(journal);
    let mut cold = open(&temp, owners)?;
    assert!(matches!(
        cold.readback(&request)?,
        CellHeadDualTrainingStatusV1::AdmittedUnknown(_)
    ));
    assert_eq!(
        cold.admit(&mut learner, &request, &mut authority)
            .map(|_| ()),
        Err(E::AttemptAlreadyAdmitted)
    );
    assert_eq!(
        cold.with_recorded_completion(&request, &mut authority, |_| ())
            .map(|_| ()),
        Err(E::AttemptAlreadyAdmitted)
    );
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn dual_journal_lost_outcome_ack_keeps_cost_then_recovers_original_frame() -> TestResult {
    for fault in [
        WitnessFault::BeforeOutcomeAck,
        WitnessFault::AfterOutcomeAck,
    ] {
        let temp = Temp::new()?;
        let f = numerical::fixture(
            /*width*/ 1024,
            /*actions*/ 6,
            /*rows*/ 2,
            numerical::Prior::Zero,
        )?;
        let owners = owners(&f)?;
        let witness = FaultWitness {
            inner: witness(&temp, &owners)?,
            fault,
        };
        let mut journal = CellHeadDualTrainingJournalV1::open(
            temp.file("dual-training")?,
            witness,
            owners.clone(),
        )?;
        let mut learner = f.learner()?;
        let request = numerical::request(&learner)?;
        let preview = journal.preview(&learner, &request)?;
        let mut authority = Authority::install(&temp, &preview)?;
        let out = journal
            .admit(&mut learner, &request, &mut authority)?
            .run_with(|_| "not durable")?;
        assert_eq!(out.storage, Err(E::CommitUncertain));
        assert_eq!(out.qualification, Err(E::CommitUncertain));
        assert!(out.consumer.is_none());
        assert!(out.after_record.is_some());
        let original = out.recorded_outcome.clone();
        assert!(
            original
                .attempt
                .as_ref()
                .is_some_and(|a| a.fit_attempted && a.numerical.is_some())
        );
        let bytes = std::fs::read(temp.0.join("dual-training"))?;
        assert_eq!(journal.readback(&request), Err(E::CommitUncertain));
        drop(journal);
        let mut cold = open(&temp, owners)?;
        let CellHeadDualTrainingStatusV1::OutcomeRecorded { outcome, .. } =
            cold.readback(&request)?
        else {
            return Err("lost acknowledged original outcome".into());
        };
        assert_eq!(*outcome, original);
        assert_eq!(std::fs::read(temp.0.join("dual-training"))?, bytes);
        let used = cold.with_recorded_completion(&request, &mut authority, |entry| {
            entry.outcome().attempt.clone()
        })?;
        assert_eq!(used.qualification, Ok(()));
        assert_eq!(used.consumer, Some(original.attempt));
        let mut duplicate = f.learner()?;
        assert_eq!(
            cold.admit(&mut duplicate, &request, &mut authority)
                .map(|_| ()),
            Err(E::AttemptAlreadyAdmitted)
        );
        assert!(duplicate.attempt_receipt().is_none());
    }
    Ok(())
}

#[test]
fn dual_journal_acknowledged_rollback_and_old_domain_are_rejected() -> TestResult {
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
    let preview = journal.preview(&learner, &request)?;
    let mut authority = Authority::install(&temp, &preview)?;
    let permit = journal.admit(&mut learner, &request, &mut authority)?;
    let admitted = std::fs::read(temp.0.join("dual-training"))?;
    let out = permit.run_with(|_| ())?;
    assert_eq!(out.qualification, Ok(()));
    drop(journal);
    temp.write("dual-training", &admitted)?;
    assert_eq!(
        open(&temp, owners.clone())
            .err()
            .ok_or("rollback accepted")?
            .to_string(),
        E::AcknowledgedHistoryMissing.to_string()
    );
    let mut old = admitted;
    old[..8].copy_from_slice(b"HPTCSS01");
    temp.write("dual-training", &old)?;
    assert_eq!(
        open(&temp, owners)
            .err()
            .ok_or("old domain accepted")?
            .to_string(),
        E::ContextMismatch.to_string()
    );
    Ok(())
}

#[test]
fn dual_journal_failed_fitter_is_durable_cost_without_completed_qualification() -> TestResult {
    let temp = Temp::new()?;
    let mut f = numerical::fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        numerical::Prior::Zero,
    )?;
    f.plan.ridge.maximum_parameter_delta_q24 = 0;
    let owners = owners(&f)?;
    let mut journal = open(&temp, owners.clone())?;
    let mut learner = f.learner()?;
    let request = numerical::request(&learner)?;
    let preview = journal.preview(&learner, &request)?;
    let mut authority = Authority::install(&temp, &preview)?;
    let out = journal
        .admit(&mut learner, &request, &mut authority)?
        .run_with(|_| "no")?;
    assert_eq!(out.storage, Ok(()));
    assert_eq!(
        out.qualification,
        Err(E::Learner(CellExecutionError::InvalidInput))
    );
    let attempt = out
        .recorded_outcome
        .attempt
        .as_ref()
        .ok_or("missing failed attempt")?;
    assert!(
        attempt.fit_attempted
            && attempt.fitter_call_elapsed_nanos > 0
            && attempt.numerical.is_none()
    );
    assert!(out.recorded_outcome.artifact.is_none() && out.consumer.is_none());
    drop(journal);
    let mut cold = open(&temp, owners)?;
    let CellHeadDualTrainingStatusV1::OutcomeRecorded { outcome, .. } = cold.readback(&request)?
    else {
        return Err("missing failed outcome".into());
    };
    assert_eq!(*outcome, out.recorded_outcome);
    let used = cold.with_recorded_completion(&request, &mut authority, |_| "no")?;
    assert_eq!(
        used.qualification,
        Err(E::Learner(CellExecutionError::InvalidInput))
    );
    assert!(used.consumer.is_none());
    Ok(())
}
