#![cfg(unix)]
//! The real public daemon and driver with a local independent Observer fixture.
//! This target owns its own process-wide Codex home.
//! Fresh process reads caller and owner files after Agentd exits. No new live daemon
//! or a claim about live users, independent usefulness, or tool trajectory capture.

use codex_hepta_agentd::AgentdIntuitionPolicyError as PolicyError;
use codex_hepta_agentd::OrdinaryDecisionFileV1;
use codex_hepta_agentd::OrdinaryDecisionJournalV1;
use codex_hepta_agentd::SharedTerminalRuntimeErrorV1 as RuntimeError;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_memory::workspace_binding_digest;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::task::Poll;
use std::time::Duration;

use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerEvent;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_observer_endpoint.rs"]
mod endpoint;
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[path = "support/native_capture_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;

#[path = "support/native_capture_durable_response.rs"]
mod response;

#[path = "support/native_capture_cold_process.rs"]
mod cold;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

fn submit(host: &host::DriverHost, predecessor: Digest32) -> Request {
    Request::Decision {
        predecessor,
        decision: Box::new(host.original.decision.clone()),
        evidence: Box::new(host.original.evidence.clone()),
    }
}

async fn reserve_then_commit(
    host: &host::DriverHost,
    learning: &OrdinaryLearningHostV1<'_>,
    book: &OrdinaryDecisionJournalV1,
    path: &Path,
) -> TestResult<Digest32> {
    let initial = host.records().await?;
    let head = host.original.predecessor;
    assert!(matches!(
        host.handle.call(submit(host, head)).await,
        Err(RuntimeError::LearningOwner(PolicyError::DecisionJournal))
    ));
    assert_eq!(host.records().await?, initial);
    let reserve = |file: &Path| -> TestResult<_> {
        let slot = OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(file)?;
        learning.reserve_once(
            &host.request(),
            book,
            slot,
            &owners::open_directory(host.root.path())?,
            &host.original,
        )
    };
    let cancelled = CancellationToken::new();
    cancelled.cancel();
    let ticket = reserve(&path.with_extension("cancel"))?;
    assert!(matches!(
        learning
            .submit_once(&host.request(), ticket, &cancelled)
            .await,
        OrdinaryDecisionSubmissionV1::CancelledBeforeQueue
    ));
    let mut wrong_request = host.request();
    wrong_request.prompt.push('!');
    let ticket = reserve(&path.with_extension("prompt"))?;
    assert!(matches!(
        learning
            .submit_once(&wrong_request, ticket, &CancellationToken::new())
            .await,
        OrdinaryDecisionSubmissionV1::RequestMismatch
    ));
    assert_eq!(host.records().await?, initial);
    let create = |target: &Path| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(target)
    };
    let ticket = learning.reserve_indexed_once(
        &host.request(),
        book,
        create(path)?,
        create(&path.with_extension("index"))?,
        &owners::open_directory(host.root.path())?,
        &host.original,
    )?;
    let pin = ticket.intent_digest();
    assert_eq!(
        ticket.operation_digest(),
        learning.operation(&host.request())?
    );
    let reserved = std::fs::metadata(path)?.len();
    assert!(reserved > 0);
    let wrong = owners::digest("unrelated-predecessor");
    assert_ne!(wrong, head);
    assert!(matches!(
        host.handle.call(submit(host, wrong)).await,
        Err(RuntimeError::LearningOwner(PolicyError::DecisionJournal))
    ));
    assert_eq!(host.records().await?, initial);
    assert_eq!(std::fs::metadata(path)?.len(), reserved);
    // A byte-identical legacy request cannot consume a one-use ticket.
    assert!(matches!(
        host.handle.call(submit(host, head)).await,
        Err(RuntimeError::LearningOwner(PolicyError::DecisionJournal))
    ));
    assert_eq!(host.records().await?, initial);
    let result = learning
        .submit_once(&host.request(), ticket, &CancellationToken::new())
        .await;
    let OrdinaryDecisionSubmissionV1::Acknowledged(receipt) = result else {
        return Err(format!("unexpected Decision submission {result:?}").into());
    };
    let SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(ack) = *receipt else {
        return Err("expected a Decision append".into());
    };
    assert_eq!(std::fs::metadata(path)?.len(), reserved + 105);
    assert!(matches!(
        host.handle.call(submit(host, head)).await,
        Err(RuntimeError::LearningOwner(PolicyError::DecisionJournal))
    ));
    let records = host.records().await?;
    assert_eq!(records.len(), initial.len() + 1);
    assert_eq!(records[initial.len()].event_digest, ack.event_digest);
    Ok(pin)
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let first = response::mount_response(&server, "durable-first").await;
    let ledger = owners::digest("native-ledger-binding");
    let book = Arc::new(OrdinaryDecisionJournalV1::new(ledger, 1)?);
    let (mut host, identity, registry) =
        host::DriverHost::start_configured(&server.uri(), Some(Arc::clone(&book))).await?;
    let journal = host.root.path().join("durable-native.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let observer = observer::Observer::new(Arc::clone(&host.signing), Poll::Ready(()));
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer"),
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;

    // The runtime has not appended the signed intent yet. Bind it before
    // admitting the first Decision and opening the native driver.
    let workspace: Digest32 = workspace_binding_digest(&identity.workspace)
        .as_str()
        .parse()?;
    let learning = OrdinaryLearningHostV1::new(
        &host.driver,
        workspace,
        host.handle.clone(),
        host.policy.clone(),
        client.clone(),
        Duration::from_secs(5),
    )?;
    let first_id = host.request().admission.request_id;
    let operation = learning.operation(&host.request())?;
    let decision_file = host.root.path().join("ordinary-decision");
    let pin = reserve_then_commit(&host, &learning, &book, &decision_file).await?;
    assert!(first.requests().is_empty());
    let original =
        OrdinaryDecisionFileV1::reopen(File::open(&decision_file)?, ledger, operation, pin)?;
    assert!(original.has_local_acknowledgement());
    // The cancelled and superseded records contain the identical operation,
    // signed Decision and pin. The ledger now knows that Decision. Neither
    // abandoned file got a reply, so it must not enable a physical request.
    for reason in ["cancel", "prompt"] {
        let abandoned = OrdinaryDecisionFileV1::reopen(
            File::open(decision_file.with_extension(reason))?,
            ledger,
            operation,
            pin,
        )?;
        assert!(!abandoned.storage_uncertain());
        assert!(!abandoned.has_local_acknowledgement());
        let history = abandoned
            .inspect(&host.handle)
            .await?
            .ok_or("known Decision")?;
        assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert!(
            learning
                .run(
                    &mut control,
                    host.request(),
                    &abandoned,
                    &CancellationToken::new()
                )
                .await
                .is_err()
        );
        assert!(control.native_record(&first_id).is_none());
        assert!(first.requests().is_empty());
    }
    let mut wrong = host.request();
    wrong.prompt.push('!');
    assert!(
        learning
            .run(&mut control, wrong, &original, &CancellationToken::new())
            .await
            .is_err()
    );
    let mut changed = host.request();
    changed.intelligence.expected_revision += 1;
    assert!(
        learning
            .run(&mut control, changed, &original, &CancellationToken::new())
            .await
            .is_err()
    );
    let cancelled = CancellationToken::new();
    cancelled.cancel();
    assert!(
        learning
            .run(&mut control, host.request(), &original, &cancelled)
            .await
            .is_err()
    );
    assert!(control.native_record(&first_id).is_none());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    let result = learning
        .run(
            &mut control,
            host.request(),
            &original,
            &CancellationToken::new(),
        )
        .await?;
    assert!(
        learning
            .run(
                &mut control,
                host.request(),
                &original,
                &CancellationToken::new()
            )
            .await
            .is_err()
    );
    drop(original);
    assert!(result.output.succeeded());
    let NativeDurableCaptureV1::KnownCommit {
        attempt_id,
        recovery,
    } = result.capture
    else {
        return Err(format!(
            "first durable capture did not commit: {}",
            response::capture_reason(&result.capture)
        )
        .into());
    };
    let SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append) = *recovery else {
        return Err("first durable capture did not receive witness ACK".into());
    };
    let saved = control
        .native_capture_record(&first_id)?
        .ok_or("durable attempt")?
        .clone();
    assert_eq!(saved.request.attempt_id, attempt_id);
    assert!(saved.response.is_some());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    let before = host.records().await?;
    assert_eq!(before.len(), 2);
    assert_eq!(append.event_digest, before[1].event_digest);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &before[1].event else {
        return Err("expected censored Outcome".into());
    };
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);

    // Destroy caller objects and close the actual file owner. The independent
    // endpoint can be absent: a complete saved intent needs only exact history.
    drop(learning);
    drop(control);
    endpoint.stop().await?;
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    assert_eq!(control.native_capture_record(&first_id)?, Some(&saved));

    let recovered = OrdinaryLearningHostV1::new(
        &host.driver,
        workspace,
        host.handle.clone(),
        host.policy.clone(),
        client,
        Duration::from_secs(5),
    )?;
    let reopen = |id: &str| -> TestResult<_> {
        recovered.reopen_decision(
            id,
            ledger,
            File::open(&decision_file)?,
            File::open(decision_file.with_extension("index"))?,
        )
    };
    assert!(reopen("other-request").is_err());
    let restored_file = reopen(&first_id)?;
    assert_eq!(restored_file.operation_digest(), operation);
    assert!(
        recovered
            .reconcile(
                &mut control,
                &first_id,
                Digest32::ZERO,
                &restored_file,
                &CancellationToken::new()
            )
            .await
            .is_err()
    );
    let status = recovered
        .reconcile(
            &mut control,
            &first_id,
            restored_file.operation_digest(),
            &restored_file,
            &CancellationToken::new(),
        )
        .await?;
    let NativeDurableCaptureV1::HistoricalOutcomeReceipt {
        attempt_id: restored,
        recovery,
    } = status
    else {
        return Err(
            "reopened caller did not recover exact history without an Observer connection".into(),
        );
    };
    assert_eq!(restored, attempt_id);
    let SharedTerminalRuntimeRecoveryV1::HistoricalAppend(receipt) = *recovery else {
        return Err("wrong historical recovery kind".into());
    };
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(receipt.append.event_digest, append.event_digest);
    assert_eq!(
        receipt.ledger_binding_digest.to_string(),
        saved.request.ledger_binding_digest
    );
    assert_eq!(host.records().await?, before);
    assert_eq!(first.requests().len(), 1);
    drop(recovered);

    // A second real physical task obtains a signed Observer response which is
    // persisted independently, but its reply is deliberately held past deadline.
    let (original, intelligence) = host::admit_reserved(
        &host.handle,
        &host.signing,
        &identity,
        &registry,
        "capture-recovery",
    )
    .await?;
    host.original = original;
    host.intelligence = intelligence;
    let second = response::mount_response(&server, "durable-timeout").await;
    let endpoint_dir = host.root.path().join("observer-timeout");
    let endpoint = endpoint::Endpoint::start(
        &endpoint_dir,
        Arc::clone(&observer),
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let owner = OrdinaryLearningHostV1::new(
        &host.driver,
        workspace,
        host.handle.clone(),
        host.policy.clone(),
        client.clone(),
        Duration::from_millis(500),
    )?;
    let path = host.root.path().join("second-decision");
    let next = reserve_then_commit(&host, &owner, &book, &path).await?;
    let second_id = host.request().admission.request_id;
    let second_operation = owner.operation(&host.request())?;
    let prepared =
        OrdinaryDecisionFileV1::reopen(File::open(&path)?, ledger, second_operation, next)?;
    let acknowledged = prepared.for_capture(&host.handle).await?;
    assert_eq!(acknowledged, host.original);
    let cancellation = CancellationToken::new();
    let call = owner.run(&mut control, host.request(), &prepared, &cancellation);
    let persisted = tokio::time::timeout(Duration::from_secs(10), endpoint.saved.notified());
    let (result, persisted) = tokio::join!(call, persisted);
    persisted?;
    let result = result?;
    assert!(result.output.succeeded());
    assert!(matches!(
        result.capture,
        NativeDurableCaptureV1::Pending { .. }
    ));
    let pending = control
        .native_capture_record(&second_id)?
        .ok_or("pending persisted")?
        .clone();
    assert!(pending.response.is_none());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
    let before = host.records().await?;
    assert_eq!(before.len(), 3, "timeout must not create an Outcome");
    let physical = control
        .native_record(&second_id)
        .cloned()
        .ok_or("physical terminal")?;
    drop(prepared);
    drop(owner);
    drop(control);
    endpoint.release.notify_one();
    endpoint.stop().await?;

    // Both the caller file owner and the Observer endpoint are reopened. The
    // only remote action is Query of the original attempt; no Submit is sent.
    let endpoint = endpoint::Endpoint::start(
        &endpoint_dir,
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let owner = OrdinaryLearningHostV1::new(
        &host.driver,
        workspace,
        host.handle.clone(),
        host.policy.clone(),
        client.clone(),
        Duration::from_secs(5),
    )?;
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let reopen_second = |index: &Path| -> TestResult<_> {
        owner.reopen_decision(&second_id, ledger, File::open(&path)?, File::open(index)?)
    };
    assert!(reopen_second(&decision_file.with_extension("index")).is_err());
    let second_file = reopen_second(&path.with_extension("index"))?;
    assert_eq!(second_file.operation_digest(), second_operation);
    // Reject a different signed Decision from the same ledger and host, as
    // well as cancellation. No query or fresh dispatch is needed for either.
    let cancel = CancellationToken::new();
    cancel.cancel();
    assert!(
        owner
            .reconcile(
                &mut control,
                &second_id,
                operation,
                &restored_file,
                &CancellationToken::new()
            )
            .await
            .is_err()
    );
    assert!(
        owner
            .reconcile(
                &mut control,
                &second_id,
                second_operation,
                &second_file,
                &cancel
            )
            .await
            .is_err()
    );
    assert!(
        owner
            .run(
                &mut control,
                host.request(),
                &second_file,
                &CancellationToken::new()
            )
            .await
            .is_err()
    );
    assert_eq!(control.native_capture_record(&second_id)?, Some(&pending));
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    let status = owner
        .reconcile(
            &mut control,
            &second_id,
            second_file.operation_digest(),
            &second_file,
            &CancellationToken::new(),
        )
        .await?;
    let NativeDurableCaptureV1::NoReceiptObserved {
        attempt_id: observed,
    } = status
    else {
        return Err("cold caller must not convert a signature into a receipt".into());
    };
    assert_eq!(observed, pending.request.attempt_id);
    let after = control
        .native_capture_record(&second_id)?
        .ok_or("signed intent saved")?
        .clone();
    assert_eq!(after.request, pending.request);
    assert!(after.response.is_some());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
    assert_eq!(host.records().await?, before);
    assert_eq!(control.native_record(&second_id), Some(&physical));

    // The signed response now survives a second restart. Its endpoint
    // remains available, but no additional network call should occur.
    drop(control);
    drop(second_file);
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let second_file = reopen_second(&path.with_extension("index"))?;
    let again = owner
        .reconcile(
            &mut control,
            &second_id,
            second_file.operation_digest(),
            &second_file,
            &CancellationToken::new(),
        )
        .await?;
    assert!(
        matches!(again,NativeDurableCaptureV1::NoReceiptObserved{attempt_id}
        if attempt_id==observed)
    );
    assert_eq!(control.native_capture_record(&second_id)?, Some(&after));
    assert_eq!(control.native_record(&second_id), Some(&physical));
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);

    // Keep the separate lower-level replay and mismatched client checks.
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(5),
    )?;
    let repeated = host
        .driver
        .run_intelligence_with_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(repeated.output, result.output);
    assert!(matches!(
        repeated.capture,
        NativeDurableCaptureV1::NoReceiptObserved { .. }
    ));
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(second.requests().len(), 1);
    assert_eq!(host.records().await?, before);

    let wrong_client = endpoint.client(owners::id("another-observer")?)?;
    let wrong = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        wrong_client,
        Duration::from_secs(5),
    )?;
    let rejected = wrong
        .reconcile_capture(&mut control, &second_id, &CancellationToken::new())
        .await;
    assert!(matches!(
        rejected,
        NativeDurableCaptureV1::SignedIntentStored { .. }
    ));
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(host.records().await?, before);
    assert_eq!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        2
    );
    endpoint.stop().await?;
    let issued = host.signing.now;
    drop(control);
    drop(learning);
    drop(wrong);
    drop(owner);
    let root = host.stop_preserving_root().await;
    cold::check(root.path(), issued)?;
    Ok(())
}
