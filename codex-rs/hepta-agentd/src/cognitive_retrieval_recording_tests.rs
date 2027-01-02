use super::*;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerRecovery;
use std::assert_eq;

fn query(operation: u64) -> RetrievalCommitQueryV2 {
    RetrievalCommitQueryV2::for_request(
        owner(),
        1,
        StableId::new(format!("retrieval-test:{operation}")).expect("stable operation"),
        digest("agentd-retrieval-learning"),
        "original bounded query",
        4,
    )
    .expect("original key")
}

async fn record(
    sink: &Arc<CognitiveRetrievalLearningSink>,
    progress: &mut RetrievalCommitProgressV2,
    value: &RetrievalAssignmentObservationV1,
) -> Result<(), RetrievalRecordingErrorV2> {
    sink.record_retrieval_once(progress, value, &[], false, None, None, ProbabilityQ32::ONE)
        .await
}

fn bytes(root: &std::path::Path) -> [Vec<u8>; 2] {
    ["learning.ledger", "learning.witness"]
        .map(|name| std::fs::read(root.join(name)).expect("original owner bytes"))
}

fn reopen(
    root: &std::path::Path,
    writable_witness: bool,
    recovery: LedgerRecovery,
) -> Arc<CognitiveRetrievalLearningSink> {
    let binding = digest("agentd-retrieval-learning");
    let ledger = DurableLedger::recover(
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join("learning.ledger"))
            .expect("original ledger"),
        binding,
        128,
        recovery,
    )
    .expect("recover exact ledger");
    let witness = LedgerWitnessStore::recover(
        OpenOptions::new()
            .read(true)
            .write(writable_witness)
            .open(root.join("learning.witness"))
            .expect("original witness"),
        binding,
    )
    .expect("recover independent witness");
    let directory = open_directory_for_sync(root).expect("original directory");
    Arc::new(CognitiveRetrievalLearningSink::new(
        LedgerWriter::from_durable(ledger, witness, activated_trust(), &directory, &directory)
            .expect("original lifecycle reopen"),
    ))
}

#[tokio::test]
async fn typed_exact_history_after_b_and_reopen_never_appends_or_advances_witness() {
    let (root, original) = sink();
    let sink = Arc::new(original);
    let mut first = RetrievalCommitProgressV2::new(query(1), 1);
    record(&sink, &mut first, &observation("a"))
        .await
        .expect("A");
    let original_intent = first.intent().expect("pre-dispatch intent").clone();
    assert!(first.acknowledged());
    assert_eq!(original_intent.original_rpc_request_id(), 1);
    let first_history = sink
        .recover_exact_retrieval_commit(&original_intent)
        .expect("original owner")
        .expect("A");
    let mut later = RetrievalCommitProgressV2::new(query(2), 2);
    record(&sink, &mut later, &observation("b"))
        .await
        .expect("B");
    let before = bytes(root.path());
    let after_b = sink
        .recover_exact_retrieval_commit(&original_intent)
        .expect("read A after B")
        .expect("A");
    assert_eq!(after_b.assignment, first_history.assignment);
    assert_eq!(after_b.predecessor, first_history.predecessor);
    assert_eq!(after_b.receipt.append, first_history.receipt.append);
    assert_eq!(after_b.receipt.witness.anchor.sequence, 2);
    assert_ne!(
        after_b.receipt.append.chain_digest,
        after_b.receipt.witness.anchor.chain_digest
    );

    let mut duplicate = RetrievalCommitProgressV2::new(query(1), 99);
    record(&sink, &mut duplicate, &observation("a"))
        .await
        .expect("read existing A");
    assert!(matches!(
        duplicate.state(),
        RetrievalCommitStateV2::Historical {
            prepared_assignment_matched: true,
            ..
        }
    ));
    let mut changed = RetrievalCommitProgressV2::new(query(1), 1);
    assert!(matches!(
        record(&sink, &mut changed, &observation("changed")).await,
        Err(RetrievalRecordingErrorV2::IdentityConflict)
    ));
    assert!(matches!(
        sink.recover_exact_retrieval_commit(changed.intent().expect("intent")),
        Err(RetrievalRecordingErrorV2::IdentityConflict)
    ));
    let RetrievalCommitStateV2::Historical {
        original,
        prepared_assignment_matched: false,
    } = changed.state()
    else {
        panic!("conflict retains original ACK without false fact match");
    };
    assert_eq!(original, &after_b);
    assert!(
        changed.acknowledged(),
        "known A acknowledgement survives rejected new fact"
    );
    assert_ne!(
        &original.assignment,
        changed.intent().expect("new prepared intent").assignment()
    );
    let wrong_pin = RetrievalCommitQueryV2::for_request(
        owner(),
        1,
        StableId::new("retrieval-test:1").expect("operation"),
        digest("wrong-ledger"),
        "original bounded query",
        4,
    )
    .expect("pin");
    assert!(sink.recover_retrieval_commit(&wrong_pin).is_err());
    assert!(
        sink.recover_retrieval_commit(&query(99))
            .expect("not observed")
            .is_none()
    );
    assert_eq!(bytes(root.path()), before);

    let anchor = after_b.receipt.witness.anchor;
    let weak = Arc::downgrade(&sink);
    drop(sink);
    assert!(weak.upgrade().is_none());
    let reopened = reopen(root.path(), true, LedgerRecovery::Acknowledged(anchor));
    assert_eq!(
        reopened
            .recover_exact_retrieval_commit(&original_intent)
            .expect("cold query"),
        Some(after_b)
    );
    assert_eq!(bytes(root.path()), before);
}

#[tokio::test]
async fn actual_witness_failure_retains_known_commit_and_recovery_does_not_repair_ack() {
    let (root, original) = sink();
    drop(original);
    let sink = reopen(root.path(), false, LedgerRecovery::Unacknowledged);
    let before = bytes(root.path());
    let mut progress = RetrievalCommitProgressV2::new(query(4), 4);
    assert!(matches!(
        record(&sink, &mut progress, &observation("readonly-witness")).await,
        Err(RetrievalRecordingErrorV2::Owner(
            codex_hepta_learning_ledger::ProductionLedgerError::IndeterminateAfterLedgerCommit { .. }
        ))
    ));
    let RetrievalCommitStateV2::LedgerCommitted {
        append,
        witness_acknowledged,
    } = progress.state()
    else {
        panic!("known durable receipt is retained");
    };
    assert!(!witness_acknowledged);
    let receipt = append.clone();
    assert_eq!(receipt.sequence.get(), 1);
    let intent = progress.intent().expect("complete original intent").clone();
    assert!(
        sink.recover_exact_retrieval_commit(&intent).is_err(),
        "live witness is poisoned"
    );
    let committed = bytes(root.path());
    assert_ne!(committed[0], before[0]);
    assert_eq!(committed[1], before[1]);
    drop(sink);

    // Explicit fixture lifecycle close/reopen, never performed by the recovery API.
    let reopened = reopen(root.path(), true, LedgerRecovery::Unacknowledged);
    let history = reopened
        .recover_exact_retrieval_commit(&intent)
        .expect("valid one-record lag")
        .expect("original row");
    assert_eq!(
        history.receipt.state,
        HistoricalAppendStateV1::LedgerCommittedUnacknowledged
    );
    assert_eq!(history.receipt.append.sequence, receipt.sequence);
    assert_eq!(history.receipt.append.event_digest, receipt.event_digest);
    assert_eq!(history.receipt.append.chain_digest, receipt.chain_digest);
    let mut duplicate = RetrievalCommitProgressV2::new(query(4), 4);
    assert!(matches!(
        record(&reopened, &mut duplicate, &observation("readonly-witness")).await,
        Err(RetrievalRecordingErrorV2::WitnessUnacknowledged)
    ));
    assert!(matches!(
        duplicate.state(),
        RetrievalCommitStateV2::Historical {
            prepared_assignment_matched: true,
            ..
        }
    ));
    assert_eq!(bytes(root.path()), committed);
}

#[tokio::test]
async fn dropped_receiver_and_earlier_not_observed_do_not_redispatch_original_worker() {
    use std::future::Future;
    use std::task::Poll;
    let (root, original) = sink();
    let sink = Arc::new(original);
    let key = query(7);
    assert!(
        sink.recover_retrieval_commit(&key)
            .expect("read only")
            .is_none()
    );
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let learning = Arc::clone(&sink.learning);
    let holder = tokio::task::spawn_blocking(move || {
        learning.with_writer(|_| {
            entered_tx.send(()).expect("entered original guard");
            release_rx.recv().expect("release original guard");
        })
    });
    entered_rx.await.expect("original guard held");
    let mut progress = RetrievalCommitProgressV2::new(key.clone(), 7);
    let value = observation("original-worker");
    let mut future = Box::pin(record(&sink, &mut progress, &value));
    std::future::poll_fn(|cx| {
        assert!(
            future.as_mut().poll(cx).is_pending(),
            "original writer guard blocks commit"
        );
        Poll::Ready(())
    })
    .await;
    drop(future);
    assert!(matches!(
        progress.state(),
        RetrievalCommitStateV2::Unresolved
    ));
    let intent = progress
        .intent()
        .expect("intent survived receiver drop")
        .clone();
    assert!(matches!(
        record(&sink, &mut progress, &value).await,
        Err(RetrievalRecordingErrorV2::IdentityConflict)
    ));
    release_tx.send(()).expect("let the original worker finish");
    holder.await.expect("guard task").expect("guard");
    let observed = tokio::time::timeout(std::time::Duration::from_secs(2), async {
        loop {
            if let Some(row) = sink
                .recover_exact_retrieval_commit(&intent)
                .expect("read original")
            {
                break row;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("original worker terminal");
    assert_eq!(observed.receipt.append.sequence.get(), 1);
    let before = bytes(root.path());
    assert_eq!(
        sink.recover_retrieval_commit(&key).expect("second read"),
        Some(observed)
    );
    assert_eq!(
        sink.learning
            .with_writer(|writer| writer.snapshot())
            .expect("writer")
            .expect("snapshot")
            .records()
            .len(),
        1
    );
    assert_eq!(bytes(root.path()), before);
}

#[tokio::test]
async fn cancelled_and_expired_typed_work_never_reads_or_appends_through_the_owner() {
    use crate::cognitive_context::ContextPlanningHostV1;
    use std::time::Duration;
    use std::time::Instant;

    let (root, original) = sink();
    let sink = Arc::new(original);
    let before = bytes(root.path());
    let plans = ContextPlanningHostV1::default();
    for cancelled in [true, false] {
        let cancellation = tokio_util::sync::CancellationToken::new();
        let now = Instant::now();
        let deadline = if cancelled {
            cancellation.cancel();
            now + Duration::from_secs(2)
        } else {
            now - Duration::from_millis(1)
        };
        let execution = crate::NeuralCognitiveExecutionV1::with_deadline(deadline, cancellation);
        let work = plans.begin_execution(&execution);
        assert!(work.deadline() <= execution.deadline());
        let key = query(if cancelled { 101 } else { 102 });
        let mut progress = RetrievalCommitProgressV2::new(key.clone(), 101);
        assert!(matches!(
            sink.observe_existing_commit(&plans, &work, &execution, &mut progress)
                .await,
            Err(RetrievalRecordingErrorV2::WorkerUnresolved)
        ));
        assert!(matches!(
            progress.state(),
            RetrievalCommitStateV2::NotSubmitted
        ));
        assert!(matches!(
            sink.recover_retrieval_commit_with_work(&plans, &work, &execution, &key)
                .await,
            Err(RetrievalRecordingErrorV2::WorkerUnresolved)
        ));
        assert!(matches!(
            sink.record_retrieval_once_with_work(
                &plans,
                &work,
                &execution,
                &mut progress,
                &observation("cancelled-before-submit"),
                &[],
                false,
                None,
                None,
                ProbabilityQ32::ONE,
            )
            .await,
            Err(RetrievalRecordingErrorV2::WorkerUnresolved)
        ));
        assert!(matches!(
            progress.state(),
            RetrievalCommitStateV2::NotSubmitted
        ));
        assert!(progress.intent().is_none());
        assert_eq!(bytes(root.path()), before);
        assert!(
            sink.recover_retrieval_commit(&key)
                .expect("original readback")
                .is_none()
        );
    }
}

async fn hold_original_learning_owner(
    plans: Arc<crate::cognitive_context::ContextPlanningHostV1>,
) -> (
    tokio::task::JoinHandle<Result<(), String>>,
    std::sync::mpsc::Sender<()>,
) {
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let worker = tokio::spawn(async move {
        let execution = crate::NeuralCognitiveExecutionV1::bounded_read();
        let work = plans.begin_execution(&execution);
        plans
            .run_learning(&work, &execution, move || {
                entered_tx
                    .send(())
                    .map_err(|_| "learning test observer disappeared".to_string())?;
                release_rx
                    .recv_timeout(std::time::Duration::from_secs(5))
                    .map_err(|error| error.to_string())?;
                Ok(())
            })
            .await
    });
    tokio::time::timeout(std::time::Duration::from_secs(5), entered_rx)
        .await
        .expect("original learning worker started")
        .expect("original owner entered");
    (worker, release_tx)
}

#[tokio::test]
async fn typed_history_and_append_share_the_original_two_learning_admissions() {
    use std::future::Future;
    use std::task::Poll;
    let (root, original) = sink();
    let sink = Arc::new(original);
    let before = bytes(root.path());
    let plans = Arc::new(crate::cognitive_context::ContextPlanningHostV1::default());
    let (worker, release) = hold_original_learning_owner(Arc::clone(&plans)).await;
    let execution = crate::NeuralCognitiveExecutionV1::bounded_read();
    let queued_work = plans.begin_execution(&execution);
    let mut queued = Box::pin(plans.run_learning(&queued_work, &execution, || Ok(())));
    std::future::poll_fn(|cx| {
        assert!(
            queued.as_mut().poll(cx).is_pending(),
            "second admission waits on original owner"
        );
        Poll::Ready(())
    })
    .await;

    let work = plans.begin_execution(&execution);
    let key = query(103);
    let mut progress = RetrievalCommitProgressV2::new(key.clone(), 103);
    assert!(matches!(
        sink.observe_existing_commit(&plans, &work, &execution, &mut progress)
            .await,
        Err(RetrievalRecordingErrorV2::WorkerUnresolved)
    ));
    assert!(matches!(
        sink.recover_retrieval_commit_with_work(&plans, &work, &execution, &key)
            .await,
        Err(RetrievalRecordingErrorV2::WorkerUnresolved)
    ));
    assert!(matches!(
        sink.record_retrieval_once_with_work(
            &plans,
            &work,
            &execution,
            &mut progress,
            &observation("capacity-refusal"),
            &[],
            false,
            None,
            None,
            ProbabilityQ32::ONE,
        )
        .await,
        Err(RetrievalRecordingErrorV2::WorkerUnresolved)
    ));
    assert!(
        progress.intent().is_some(),
        "original intent survives a refused or uncertain handoff"
    );
    assert!(matches!(
        progress.state(),
        RetrievalCommitStateV2::Unresolved
    ));
    assert_eq!(bytes(root.path()), before);
    drop(queued);
    release.send(()).expect("release original owner");
    worker
        .await
        .expect("owner waiter")
        .expect("original owner completes");
    let fresh_execution = crate::NeuralCognitiveExecutionV1::bounded_read();
    let fresh_work = plans.begin_execution(&fresh_execution);
    assert!(
        sink.recover_retrieval_commit_with_work(&plans, &fresh_work, &fresh_execution, &key)
            .await
            .expect("read existing owner after release")
            .is_none()
    );
    assert_eq!(bytes(root.path()), before);
}

#[tokio::test]
async fn queued_typed_history_observes_original_cancellation_without_renewing_work() {
    use std::future::Future;
    use std::task::Poll;
    let (root, original) = sink();
    let sink = Arc::new(original);
    let before = bytes(root.path());
    let plans = Arc::new(crate::cognitive_context::ContextPlanningHostV1::default());
    let (worker, release) = hold_original_learning_owner(Arc::clone(&plans)).await;
    let cancellation = tokio_util::sync::CancellationToken::new();
    let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
        std::time::Instant::now() + std::time::Duration::from_secs(2),
        cancellation.clone(),
    );
    let work = plans.begin_execution(&execution);
    let original_deadline = work.deadline();
    let mut progress = RetrievalCommitProgressV2::new(query(104), 104);
    let mut waiting =
        Box::pin(sink.observe_existing_commit(&plans, &work, &execution, &mut progress));
    std::future::poll_fn(|cx| {
        assert!(
            waiting.as_mut().poll(cx).is_pending(),
            "typed history waits for original owner"
        );
        Poll::Ready(())
    })
    .await;
    cancellation.cancel();
    assert!(matches!(
        waiting.await,
        Err(RetrievalRecordingErrorV2::WorkerUnresolved)
    ));
    assert_eq!(work.deadline(), original_deadline);
    assert!(work.checkpoint().is_err());
    assert!(matches!(
        progress.state(),
        RetrievalCommitStateV2::NotSubmitted
    ));
    assert!(progress.intent().is_none());
    let replacement_execution = crate::NeuralCognitiveExecutionV1::bounded_read();
    assert!(
        sink.recover_retrieval_commit_with_work(
            &plans, &work, &replacement_execution, &query(104),
        ).await.is_err(),
        "a new execution value cannot renew the retained cancelled request"
    );
    assert_eq!(bytes(root.path()), before);
    release.send(()).expect("release original owner");
    worker
        .await
        .expect("owner waiter")
        .expect("original owner completes");
    assert!(
        sink.recover_retrieval_commit(&query(104))
            .expect("original readback")
            .is_none()
    );
    assert_eq!(bytes(root.path()), before);
}
