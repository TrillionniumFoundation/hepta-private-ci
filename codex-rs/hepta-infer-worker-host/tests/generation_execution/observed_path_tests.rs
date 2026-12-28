use super::*;
use codex_hepta_ndu::GenerationOwnerEventKindV1 as Event;
use codex_hepta_ndu::GenerationOwnerTraceGapV1 as Gap;
use pretty_assertions::assert_eq;

fn assert_view(session: &GenerationWorkerSessionV1, count: usize, spent: u32) {
    let view = session.observed_path();
    let second = session.observed_path();
    assert!(std::ptr::eq(view.events(), second.events()));
    assert_eq!(view.config(), second.config());
    assert_eq!(
        view.finite_model_projection_digest(),
        second.finite_model_projection_digest()
    );
    assert_eq!(view.utility(), second.utility());
    assert_eq!(view.initial(), second.initial());
    assert_eq!(view.events().len(), count);
    assert_eq!(view.tail(), session.snapshot());
    assert_eq!(view.phase(), session.phase());
    assert_eq!(view.caller_completion(), session.completion());
    assert_eq!(view.spent_modeled_units(), spent);
    if let Some(first) = view.events().first() {
        assert_eq!(first.before(), view.initial());
    }
    for adjacent in view.events().windows(2) {
        assert_eq!(adjacent[0].after(), adjacent[1].before());
    }
    if let Some(last) = view.events().last() {
        assert_eq!(last.after(), view.tail());
        assert_eq!(last.phase_after(), view.phase());
    }
    assert_eq!(
        view.missing_complete_policy_evidence(),
        &[
            Gap::FrozenPolicyInputAndTargetArtifact,
            Gap::DispatcherActionCatalog,
            Gap::AuthenticatedPublicObservationProjection,
            Gap::CompleteCounterfactualJointCountLaw,
            Gap::ActualPhysicalMacAndPathBudget,
            Gap::ValidatedDecoderBundle,
            Gap::BoundRootMomentAndNumericalEvidence,
            Gap::DurableExecutorReceipt,
        ]
    );
}

#[test]
fn observed_path_borrows_successful_events_and_keeps_all_gaps()
-> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    assert_view(&f.session, /*count*/ 0, /*spent*/ 0);
    let first = f.session.plan()?;
    assert_eq!(f.session.plan()?, first);
    assert_view(&f.session, /*count*/ 0, /*spent*/ 0);
    let refined = f.session.execute(
        &mut f.worker,
        /*now_ms*/ 2,
        first,
        request(&f.manifest, "observed-first", b"input-one"),
        &mut f.validator,
    )?;
    assert_view(&f.session, /*count*/ 2, /*spent*/ 2);
    {
        let view = f.session.observed_path();
        assert_eq!(view.events()[0].kind(), Event::Begun(first));
        assert_eq!(
            view.events()[1].kind(),
            Event::RefinementObserved {
                next_state: refined.after.state,
                observation_digest: refined.after.observation_digest,
            }
        );
        assert_eq!(view.tail(), refined.after);
        assert_eq!(view.phase(), refined.phase);
    }
    let last = f.session.plan()?;
    let emitted = f.session.execute(
        &mut f.worker,
        /*now_ms*/ 3,
        last,
        request(&f.manifest, "observed-last", b"input-two"),
        &mut f.validator,
    )?;
    assert_view(&f.session, /*count*/ 4, /*spent*/ 3);
    let view = f.session.observed_path();
    let completion = f.session.completion().ok_or("missing completion")?;
    assert_eq!(view.events()[2].kind(), Event::Begun(last));
    assert_eq!(view.events()[3].kind(), Event::EmissionObserved(completion));
    assert_eq!(view.tail(), emitted.after);
    assert_eq!(view.phase(), GenerationExecutionPhaseV1::Sealed);
    assert_eq!(
        completion.output_digest.to_string(),
        emitted.execution.output_digest.ok_or("missing output")?
    );
    assert_eq!((f.store.borrow().calls, f.validator.calls), (2, 2));
    assert!(f.session.plan().is_err());
    assert_view(&f.session, /*count*/ 4, /*spent*/ 3);
    Ok(())
}

#[test]
fn observed_path_does_not_log_pre_begin_rejections() -> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    let initial = f.session.snapshot();
    let decision = f.session.plan()?;
    let mut wrong_decision = decision;
    wrong_decision.cost_units += 1;
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            wrong_decision,
            request(&f.manifest, "bad-decision", b"input-one"),
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::DecisionMismatch)
    ));
    let mut wrong_request = request(&f.manifest, "bad-lease", b"input-one");
    wrong_request.lease_payload_digest = Digest32::of_bytes(b"wrong lease").to_string();
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            wrong_request,
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::Worker(Error::PayloadMismatch))
    ));
    assert_view(&f.session, /*count*/ 0, /*spent*/ 0);
    assert_eq!(f.session.snapshot(), initial);
    assert_eq!((f.store.borrow().calls, f.validator.calls), (0, 0));
    Ok(())
}

#[test]
fn observed_path_retains_validator_failure_and_modeled_charge()
-> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    f.validator.reject = true;
    let decision = f.session.plan()?;
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request(&f.manifest, "validator-fails", b"input-one"),
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::Validation { .. })
    ));
    assert_view(&f.session, /*count*/ 2, /*spent*/ 2);
    assert_eq!(
        f.session.observed_path().events()[0].kind(),
        Event::Begun(decision)
    );
    assert_eq!(
        f.session.observed_path().events()[1].kind(),
        Event::Stopped(GenerationExecutionStopV1::Failed)
    );
    assert_eq!(f.session.completion(), None);
    assert_eq!((f.store.borrow().calls, f.validator.calls), (1, 1));
    assert!(f.session.plan().is_err());
    assert_view(&f.session, /*count*/ 2, /*spent*/ 2);
    Ok(())
}

#[test]
fn observed_path_keeps_unknown_terminal_and_does_not_retry()
-> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Indeterminate)?;
    let decision = f.session.plan()?;
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request(&f.manifest, "unknown", b"input-one"),
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::Terminal(_))
    ));
    assert_view(&f.session, /*count*/ 2, /*spent*/ 2);
    assert_eq!(
        f.session.observed_path().events()[0].kind(),
        Event::Begun(decision)
    );
    assert_eq!(
        f.session.observed_path().events()[1].kind(),
        Event::Stopped(GenerationExecutionStopV1::Indeterminate)
    );
    assert!(f.session.plan().is_err());
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 3,
            decision,
            request(&f.manifest, "no-retry", b"input-one"),
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::Control(_))
    ));
    assert_view(&f.session, /*count*/ 2, /*spent*/ 2);
    assert_eq!(f.session.completion(), None);
    assert_eq!((f.store.borrow().calls, f.validator.calls), (1, 0));
    Ok(())
}
