use super::*;
use std::time::Duration;
use std::time::Instant;

#[tokio::test]
async fn installed_cutoff_is_rechecked_after_issuer_before_native_compute() -> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let source = reader(host.context.deadline_unix_ms);
    let model = CellSequenceReaderV1::bind(
        &source,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&model);
    host.context.scope_digest = table[0].scope.digest();
    let input = input(&model, &table);
    let samples = Arc::new(Mutex::new(VecDeque::from([11, 20])));
    let mut caller = installed(&host, table, source, &samples)?;
    let prepared = prepare(&mut caller, input.clone(), host.context.deadline_unix_ms)?;
    let context = prepared.context().clone();
    let plan_digest = prepared.plan().digest();
    assign(&host, &mut caller, &prepared)?;
    let listener = issuer_listener(&host)?;
    let cutoff = Instant::now() + Duration::from_millis(500);
    let server = tokio::spawn(issuer::serve_once(listener, move |request| {
        // Only the fixture issuer waits. Its real reply is valid for the
        // original feature lease but arrives beyond the caller's earlier cap.
        std::thread::sleep(
            cutoff.saturating_duration_since(Instant::now()) + Duration::from_millis(1),
        );
        unique_fixture_grant(request)
    }));
    assert_eq!(
        caller
            .execute_before(
                prepared,
                operation_attempt(&host, &input.operation_id)?,
                NeuronHostResourceSampleV1::default(),
                cutoff,
            )
            .await,
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::DeadlineExceeded
        )),
    );
    assert_eq!(server.await??.validate()?.digest(), plan_digest);
    assert!(samples.lock().expect("clock queue").is_empty());
    assert_eq!(caller.snapshot()?.revision, 0);
    let pending = owner_bytes(&host)?;
    samples.lock().expect("clock queue").push_back(60);
    assert_eq!(
        caller.recover_existing(input, &context),
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::UnmeasuredQueueCost
        )),
    );
    assert_eq!(owner_bytes(&host)?, pending);
    assert!(samples.lock().expect("clock queue").is_empty());
    drop(caller);
    assert_eq!(metrics(&host)?.completed_execution_count(), 0);
    Ok(())
}
