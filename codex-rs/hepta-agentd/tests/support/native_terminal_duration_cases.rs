//! Shared cases; each public integration binary starts exactly one DriverHost.
use super::*;

pub(super) async fn live_capture(mode: observer::ObserverMode, has_label: bool) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let physical = response::mount_response(&server, "timed-capture").await;
    let host = host::DriverHost::start(&server.uri()).await?;
    let journal = host.root.path().join("timed.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let observer = observer::Observer::new(Arc::clone(&host.signing), mode);
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer"),
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        endpoint.client(host.signing.principals[1].principal_id.clone())?,
        Duration::from_secs(/*secs*/ 5),
    )?;
    let request_id = host.request().admission.request_id;
    let result = host
        .driver
        .run_intelligence_with_duration_and_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert!(result.output.succeeded());
    let NativeDurationObservationV1::Observed(measured) = &result.duration else {
        return Err("first live run lacked prospective timing".into());
    };
    let NativeDurableCaptureV1::KnownCommit { recovery, .. } = &result.capture else {
        return Err(format!(
            "original ACK lost: {}",
            response::capture_reason(&result.capture)
        )
        .into());
    };
    let SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append) = recovery.as_ref() else {
        return Err("expected original witness ACK".into());
    };
    let before = host.records().await?;
    assert_eq!(before.len(), 2);
    assert_eq!(append.event_digest, before[1].event_digest);
    if has_label {
        let NativeTimedTerminalReadV1::Observed(joined) = &result.terminal else {
            return Err("actual current reader did not join the signed fixture label".into());
        };
        assert_eq!(joined.duration(), measured);
        assert_eq!(
            joined.terminal().outcome_event_digest(),
            append.event_digest
        );
        assert_eq!(joined.duration().request_id(), request_id);
        assert_eq!(
            joined.duration().request_digest(),
            joined.terminal().binding().observation.codex_request_digest
        );
        assert_eq!(
            joined.duration().correlation_digest(),
            joined.terminal().binding().observation.correlation_digest
        );
        assert_eq!(joined.authority(), AuthorityPosture::DENY_ALL);
    } else {
        assert!(matches!(
            result.terminal,
            NativeTimedTerminalReadV1::Unavailable { .. }
        ));
        assert!(matches!(
            result.capture,
            NativeDurableCaptureV1::KnownCommit { .. }
        ));
    }
    assert_eq!(physical.requests().len(), 1);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    let saved = control
        .native_capture_record(&request_id)?
        .ok_or("saved capture")?
        .clone();
    drop(control);
    // Stored signatures need no Observer connection for the existing history route.
    endpoint.stop().await?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let resumed = host
        .driver
        .run_intelligence_with_duration_and_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(resumed.output, result.output);
    assert!(matches!(
        resumed.duration,
        NativeDurationObservationV1::Unknown(_)
    ));
    assert!(matches!(
        resumed.capture,
        NativeDurableCaptureV1::HistoricalOutcomeReceipt { .. }
    ));
    assert!(matches!(
        resumed.terminal,
        NativeTimedTerminalReadV1::Unavailable { .. }
    ));
    assert_eq!(control.native_capture_record(&request_id)?, Some(&saved));
    assert_eq!(host.records().await?, before);
    assert_eq!(physical.requests().len(), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    host.shutdown().await;
    Ok(())
}

pub(super) async fn cold_without_capture_does_not_start_teacher_but_the_legacy_api_is_unchanged()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let physical = response::mount_response(&server, "cold-no-capture").await;
    let host = host::DriverHost::start(&server.uri()).await?;
    let journal = host.root.path().join("cold.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let first = host
        .driver
        .run_intelligence_with_duration_and_durable_learning(
            &mut control,
            host.request(),
            /*learning*/ None,
            &CancellationToken::new(),
        )
        .await?;
    assert!(first.output.succeeded());
    assert!(matches!(
        first.duration,
        NativeDurationObservationV1::Observed(_)
    ));
    assert!(matches!(
        first.capture,
        NativeDurableCaptureV1::ConfigurationMissing
    ));
    let request_id = host.request().admission.request_id;
    assert!(control.native_capture_record(&request_id)?.is_none());
    drop(control);
    let observer = observer::Observer::new(
        Arc::clone(&host.signing),
        observer::ObserverMode::SyntheticTerminal,
    );
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer"),
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        endpoint.client(host.signing.principals[1].principal_id.clone())?,
        Duration::from_secs(/*secs*/ 5),
    )?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let before = host.records().await?;
    let resumed = host
        .driver
        .run_intelligence_with_duration_and_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(resumed.output, first.output);
    assert!(matches!(
        resumed.duration,
        NativeDurationObservationV1::Unknown(_)
    ));
    assert!(matches!(
        resumed.capture,
        NativeDurableCaptureV1::NoAttempt { .. }
    ));
    assert!(matches!(
        resumed.terminal,
        NativeTimedTerminalReadV1::Unavailable { .. }
    ));
    assert!(control.native_capture_record(&request_id)?.is_none());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 0);
    assert_eq!(host.records().await?, before);
    assert_eq!(physical.requests().len(), 1);
    // This pre-existing API still permits its old capture-only behavior on a
    // resumed physical output. The new timing gate does not silently alter it.
    let legacy = host
        .driver
        .run_intelligence_with_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(legacy.output, first.output);
    assert!(matches!(
        legacy.capture,
        NativeDurableCaptureV1::KnownCommit { .. }
    ));
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(host.records().await?.len(), before.len() + 1);
    assert_eq!(physical.requests().len(), 1);
    endpoint.stop().await?;
    host.shutdown().await;
    Ok(())
}

pub(super) async fn unknown_with_existing_pending_capture_queries_original_response_without_commit()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let physical = response::mount_response(&server, "timed-pending").await;
    let host = host::DriverHost::start(&server.uri()).await?;
    let journal = host.root.path().join("pending.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let observer = observer::Observer::new(
        Arc::clone(&host.signing),
        observer::ObserverMode::SyntheticTerminal,
    );
    let directory = host.root.path().join("observer");
    let endpoint = endpoint::Endpoint::start(
        &directory,
        Arc::clone(&observer),
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client.clone(),
        Duration::from_millis(/*millis*/ 500),
    )?;
    let cancellation = CancellationToken::new();
    let (result, persisted) = tokio::join!(
        host.driver
            .run_intelligence_with_duration_and_durable_learning(
                &mut control,
                host.request(),
                Some(&learning),
                &cancellation
            ),
        tokio::time::timeout(Duration::from_secs(/*secs*/ 10), endpoint.saved.notified()),
    );
    persisted?;
    let result = result?;
    assert!(result.output.succeeded());
    assert!(matches!(
        result.duration,
        NativeDurationObservationV1::Observed(_)
    ));
    assert!(matches!(
        result.capture,
        NativeDurableCaptureV1::Pending { .. }
    ));
    assert!(matches!(
        result.terminal,
        NativeTimedTerminalReadV1::Unavailable { .. }
    ));
    let request_id = host.request().admission.request_id;
    let saved = control
        .native_capture_record(&request_id)?
        .ok_or("durable pending")?
        .clone();
    assert!(saved.response.is_none());
    let before = host.records().await?;
    assert_eq!(before.len(), 1);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    drop(learning);
    drop(control);
    endpoint.release.notify_one();
    endpoint.stop().await?;
    let endpoint = endpoint::Endpoint::start(
        &directory,
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(/*secs*/ 5),
    )?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let resumed = host
        .driver
        .run_intelligence_with_duration_and_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(resumed.output, result.output);
    assert!(matches!(
        resumed.duration,
        NativeDurationObservationV1::Unknown(_)
    ));
    assert!(matches!(
        resumed.capture,
        NativeDurableCaptureV1::NoReceiptObserved { .. }
    ));
    assert!(matches!(
        resumed.terminal,
        NativeTimedTerminalReadV1::Unavailable { .. }
    ));
    let recovered = control
        .native_capture_record(&request_id)?
        .ok_or("retained attempt")?;
    assert_eq!(recovered.request, saved.request);
    assert!(
        recovered.response.is_some(),
        "original query response is durably retained"
    );
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(host.records().await?, before);
    assert_eq!(physical.requests().len(), 1);
    endpoint.stop().await?;
    host.shutdown().await;
    Ok(())
}
