//! Real canonical runner -> installed Reader/Cell/control owners. Source and
//! issuer admission are explicit fixtures; no calibrated score is synthesized
//! from the resulting checkpoint and behavior-level closure is not claimed.
use super::*;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tokio::sync::oneshot;

#[path = "intelligence_neural_worker_fixture.rs"]
mod support;
use support::TestResult;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_runner_consumes_actual_reader_commit_and_retry_keeps_both_wals() -> TestResult<()>
{
    let (mut fixture, trust) = signed::signed_fixture();
    // An exact retry retains the original signed evidence and activated trust.
    // A second signed_fixture would create a different time-bound trust digest.
    let original_evaluation = fixture.inputs.signed_evaluation.clone();
    let temp = tempfile::tempdir()?;
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let root = temp.path().join("worker");
    let support::WorkerInstallation {
        owner,
        input,
        listener,
        plan_digest,
    } = support::install(&root, &fixture)?;
    fixture.inputs.neural_tick.ndu_digest = digest("unused-legacy-neural-input");
    let requests = Arc::new(AtomicUsize::new(0));
    let counted = Arc::clone(&requests);
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await?;
        let request = support::issuer::read_request(&mut stream).await?;
        counted.fetch_add(1, Ordering::SeqCst);
        let digest = request.validate()?.digest();
        support::issuer::grant(&mut stream, &request).await?;
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(digest)
    });
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())?
        .with_evaluation_trust(trust)?
        .with_neural_owner(owner.clone())?;
    let result = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await?;
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = result else {
        return Err("expected actual canonical Reader continuation".into());
    };
    assert_eq!(server.await??, plan_digest);
    let observed = owner
        .observed
        .lock()
        .expect("observed")
        .clone()
        .expect("real commit");
    assert_eq!(
        (
            prepared.envelope.run_id,
            prepared.envelope.objective_digest,
            prepared.envelope.utility_receipt_digest,
            prepared.envelope.neural_receipt_digest,
        ),
        (
            input.scope.run_id.clone(),
            input.objective_digest,
            input.ndu_snapshot_digest,
            observed.receipt.checkpoint_after,
        )
    );
    assert_eq!(
        observed
            .partition_snapshot
            .checkpoint
            .as_ref()
            .expect("state")
            .digest(),
        observed.receipt.checkpoint_after
    );
    assert_eq!(
        observed.receipt.representation.drive_q24,
        vec![10_485_760, 0, 0, 0, 0]
    );
    let bytes = support::owner_bytes(&root)?;
    let (mut retry, _) = signed::signed_fixture();
    retry.inputs.signed_evaluation = original_evaluation;
    retry.inputs.neural_tick.ndu_digest = digest("unused-legacy-neural-input");
    let result = runner
        .prepare(&product_test_coordinator(), retry.request, retry.inputs)
        .await?;
    let AgentdIntelligenceProductOutcomeV1::Ready(replayed) = result else {
        return Err("expected exact Reader recovery".into());
    };
    assert_eq!(
        replayed.envelope.neural_receipt_digest,
        observed.receipt.checkpoint_after
    );
    assert_eq!(support::owner_bytes(&root)?, bytes);
    assert_eq!(requests.load(Ordering::SeqCst), 1);
    drop(runner);
    drop(owner);
    assert_eq!(
        support::completed_computations(&root, input.scope.digest())?,
        1
    );
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelled_canonical_reader_retry_reads_original_pending_without_new_issuer_or_compute()
-> TestResult<()> {
    let (fixture, trust) = signed::signed_fixture();
    let temp = tempfile::tempdir()?;
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let root = temp.path().join("worker");
    let support::WorkerInstallation {
        owner,
        input,
        listener,
        plan_digest,
    } = support::install(&root, &fixture)?;
    let before = support::owner_bytes(&root)?;
    let requests = Arc::new(AtomicUsize::new(0));
    let counted = Arc::clone(&requests);
    let (seen_tx, seen_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let (done_tx, done_rx) = oneshot::channel();
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await?;
        let request = support::issuer::read_request(&mut stream).await?;
        counted.fetch_add(1, Ordering::SeqCst);
        seen_tx
            .send(request.validate()?.digest())
            .map_err(|_| "issuer observer")?;
        release_rx.await?;
        drop(stream);
        tokio::select! {
            biased;
            accepted = listener.accept() => {
                accepted?;
                counted.fetch_add(1, Ordering::SeqCst);
                return Err("retry contacted issuer".into());
            }
            done = done_rx => { done?; }
        }
        if tokio::time::timeout(std::time::Duration::from_millis(20), listener.accept())
            .await
            .is_ok()
        {
            counted.fetch_add(1, Ordering::SeqCst);
            return Err("late retry contacted issuer".into());
        }
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(())
    });
    let runner = Arc::new(
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())?
            .with_evaluation_trust(trust)?
            .with_neural_owner(owner.clone())?,
    );
    let running_owner = Arc::clone(&runner);
    let running = tokio::spawn(async move {
        running_owner
            .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
            .await
    });
    let seen = tokio::time::timeout(std::time::Duration::from_secs(10), seen_rx).await??;
    assert_eq!(seen, plan_digest);
    running.abort();
    assert!(
        running
            .await
            .expect_err("cancelled real owner future")
            .is_cancelled()
    );
    release_tx.send(()).map_err(|_| "release issuer")?;
    let pending = support::owner_bytes(&root)?;
    assert_eq!((&pending[0], &pending[1]), (&before[0], &before[1]));
    assert!(pending[2].len() > before[2].len());
    assert_eq!(pending[4].len(), 40);

    let (retry, _) = signed::signed_fixture();
    let result = runner
        .prepare(&product_test_coordinator(), retry.request, retry.inputs)
        .await;
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::Neural(AgentdCanonicalNeuralErrorV1::Host(ref error)))
            if error.contains("UnmeasuredQueueCost")
    ));
    assert_eq!(support::owner_bytes(&root)?, pending);
    assert!(owner.observed.lock().expect("observed").is_none());
    done_tx.send(()).map_err(|_| "finish issuer observation")?;
    server.await??;
    assert_eq!(requests.load(Ordering::SeqCst), 1);
    drop(runner);
    drop(owner);
    assert_eq!(
        support::completed_computations(&root, input.scope.digest())?,
        0
    );
    Ok(())
}
