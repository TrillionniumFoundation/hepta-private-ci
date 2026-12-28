use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn dual_native_revocation_at_real_durable_outcome_ack_preserves_fit_without_completion_entry()
-> TestResult {
    for hook in [
        Hook::RevokeModelAfterOutcomeAck,
        Hook::RevokeCurrentAfterOutcomeAck,
    ] {
        let n = Numerical::new(/*width*/ 1024)?;
        let native = Native::new(
            &format!("ack-revoke-{hook:?}"),
            &n,
            Documents::Actual,
            Window::Stable,
        )
        .await?;
        let mut learner = n.learner()?;
        let request = n.request(&learner)?;
        let (mut journal, preview) = native.preview(&learner, &request, hook).await?;
        let model = native.context.issue_model(
            cell_head_dual_model_update_binding_v1(&preview)?,
            Duration::from_secs(60),
        )?;
        let started = Instant::now();
        let output = native
            .owner
            .with_dual_replay(native.replay_request(), |entry| {
                journal
                    .admit(&mut learner, &request, &mut entry.authorization(&model))?
                    .run_with(|_| "must not enter")
            })
            .await?;
        let wall = started.elapsed();
        let current_ok = output.current_postcheck.as_ref().is_some_and(Result::is_ok);
        assert_eq!(current_ok, matches!(hook, Hook::RevokeModelAfterOutcomeAck));
        output.memory_postcheck?;
        let result = output.outcome?;
        assert_eq!(result.storage, Ok(()));
        assert!(result.qualification.is_err());
        assert!(result.consumer.is_none());
        let attempt = result
            .recorded_outcome
            .attempt
            .as_ref()
            .ok_or("lost actual fit after revocation")?;
        assert!(
            attempt.fit_attempted
                && attempt.numerical.is_some()
                && attempt.fitter_call_elapsed_nanos > 0
        );
        assert_eq!(native.checks.load(Ordering::SeqCst), 2);
        report(
            &native,
            "DURABLE_ACK_REVOCATION.json",
            &result,
            wall,
            Duration::ZERO,
        )?;
        let CellHeadDualTrainingStatusV1::OutcomeRecorded { outcome, .. } =
            journal.readback(&request)?
        else {
            return Err("lost durable facts".into());
        };
        assert_eq!(*outcome, result.recorded_outcome);
        drop(journal);
        let mut cold = native.journal(preview.owners().clone(), Hook::ObserveOnly)?;
        let CellHeadDualTrainingStatusV1::OutcomeRecorded { outcome, .. } =
            cold.readback(&request)?
        else {
            return Err("cold lost actual fit".into());
        };
        assert_eq!(*outcome, result.recorded_outcome);
        drop(cold);
        native.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn dual_native_original_model_revocation_after_consumer_keeps_entered_value() -> TestResult {
    let n = Numerical::new(/*width*/ 1024)?;
    let native = Native::new(
        "consumer-model-revoke",
        &n,
        Documents::Actual,
        Window::Stable,
    )
    .await?;
    let mut learner = n.learner()?;
    let request = n.request(&learner)?;
    let (mut journal, preview) = native
        .preview(&learner, &request, Hook::ObserveOnly)
        .await?;
    let model = native.context.issue_model(
        cell_head_dual_model_update_binding_v1(&preview)?,
        Duration::from_secs(60),
    )?;
    let started = Instant::now();
    let output = native
        .owner
        .with_dual_replay(native.replay_request(), |entry| {
            journal
                .admit(&mut learner, &request, &mut entry.authorization(&model))?
                .run_with(|completed| {
                    native
                        .context
                        .admin
                        .revoke(MODEL_LEASE, /*expected_revision*/ 1, [63; 32])
                        .map(|_| completed.usage().digest())
                        .map_err(|e| e.to_string())
                })
        })
        .await?;
    let wall = started.elapsed();
    output.memory_postcheck?;
    output
        .current_postcheck
        .ok_or("missing Current postcheck")??;
    let result = output.outcome?;
    assert_eq!(result.storage, Ok(()));
    assert_eq!(
        result.qualification,
        Err(CellHeadTrainingErrorV1::ModelUpdateDenied)
    );
    assert_eq!(result.consumer, Some(Ok(preview.digest())));
    assert!(
        result
            .recorded_outcome
            .attempt
            .as_ref()
            .is_some_and(|a| a.fit_attempted)
    );
    report(
        &native,
        "AFTER_CONSUMER_MODEL_REVOCATION.json",
        &result,
        wall,
        Duration::ZERO,
    )?;
    drop(journal);
    native.close().await?;
    Ok(())
}

#[tokio::test]
async fn dual_native_one_original_policy_expires_while_other_is_independently_current() -> TestResult
{
    let n = Numerical::new(/*width*/ 1024)?;
    let native = Native::new(
        "independent-policy-expiry",
        &n,
        Documents::Actual,
        Window::FirstExpiresSoon,
    )
    .await?;
    let mut learner = n.learner()?;
    let request = n.request(&learner)?;
    let (mut journal, preview) = native
        .preview(&learner, &request, Hook::ObserveOnly)
        .await?;
    let first = preview
        .owners()
        .sources
        .iter()
        .position(|g| g.authorization_id.as_str() == native.expected[0].policy_id().as_str())
        .ok_or("missing first policy")?;
    let second = preview
        .owners()
        .sources
        .iter()
        .position(|g| g.authorization_id.as_str() == native.expected[1].policy_id().as_str())
        .ok_or("missing second policy")?;
    let model = native.context.issue_model(
        cell_head_dual_model_update_binding_v1(&preview)?,
        Duration::from_secs(60),
    )?;
    let mut intentional = Duration::ZERO;
    let started = Instant::now();
    let output = native
        .owner
        .with_dual_replay(native.replay_request(), |entry| {
            journal
                .admit(&mut learner, &request, &mut entry.authorization(&model))?
                .run_with(|completed| {
                    let start = Instant::now();
                    let deadline = std::time::UNIX_EPOCH
                        + Duration::from_secs(
                            (native.expected[0].expires_at_unix_seconds() + 1) as u64,
                        );
                    if let Ok(wait) = deadline.duration_since(std::time::SystemTime::now()) {
                        std::thread::sleep(wait);
                    }
                    intentional = start.elapsed();
                    completed.usage().digest()
                })
        })
        .await?;
    let wall = started.elapsed();
    assert!(output.memory_postcheck.is_err());
    assert!(output.current_postcheck.is_some_and(|r| r.is_err()));
    let result = output.outcome?;
    assert_eq!(result.storage, Ok(()));
    assert!(result.qualification.is_err());
    assert_eq!(result.consumer, Some(preview.digest()));
    let current = result
        .after_consumer
        .as_ref()
        .ok_or("missing actual independent postchecks")?;
    assert_eq!(
        current.sources[first],
        Err(CellHeadTrainingErrorV1::SourceUseDenied)
    );
    assert!(current.sources[second].is_ok());
    assert!(intentional > Duration::ZERO);
    report(
        &native,
        "INDEPENDENT_POLICY_EXPIRY.json",
        &result,
        wall,
        intentional,
    )?;
    drop(journal);
    native.close().await?;
    Ok(())
}
