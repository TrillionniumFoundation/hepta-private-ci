use super::*;

#[tokio::test]
async fn cancelled_typed_issuer_wait_keeps_original_unmeasured_pending_after_cold_open()
    -> issuer::Result<()>
{
    let expiry = unix_ms()? + 600_000;
    let base = admitted_provider(1, vec![Q, 0, 0, Q], expiry);
    let reader = CellSequenceTypedReaderV1::global(&base, 10, 0, d("source-frontier"))?;
    let spec = trace_spec(reader.profile(), "temporal", 1)?;
    let files = PopulationFiles::new()?;
    let mut run = files.open(vec![spec.clone()])?;
    let input = typed_input(&reader, &spec, "cancelled", 10);
    let prepared = typed_ready(&run, &reader, input.clone())?;
    let mut host = Host::new(expiry);
    typed_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let listener = Arc::new(listener);
    let accepting = Arc::clone(&listener);
    let (observed_tx, observed_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let server = tokio::spawn(async move {
        let (mut stream, _) = accepting.accept().await?;
        let size = stream.read_u32().await? as usize;
        if size == 0 || size > 16 * 1024 { return Err("request frame bound".into()); }
        let mut bytes = vec![0; size];
        stream.read_exact(&mut bytes).await?;
        let request: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes)?;
        observed_tx.send(request.validate()?.digest()).map_err(|_| "observer")?;
        release_rx.await?;
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    });
    let mut caller = typed_host(authorizer, &host, 1)?;
    let mut control = host.control();
    typed_assign(&host, &mut control, &plan, 1)?;
    let numerical = original_bytes(&host)?;
    let mut operation = Box::pin(caller.dispatch_prepared_typed_cell(
        &mut run,
        CellSequenceTypedDispatchV1 {
            reader: &reader, context: &host.context, control: &mut control,
            attempt_file: attempt_file(&host)?, resources: NeuronHostResourceSampleV1::default(),
            prepared,
        },
        || 100,
    ));
    let observed = tokio::select! {
        request = observed_rx => request?,
        outcome = &mut operation => panic!("finished before cancellation: {outcome:?}"),
    };
    assert_eq!(observed, plan.digest());
    assert_eq!(fs::metadata(host.root.path().join("acquire"))?.len(), 40);
    drop(operation);
    release_tx.send(()).map_err(|_| "release")?;
    server.await??;
    assert_eq!(original_bytes(&host)?, numerical);
    assert_eq!(run.snapshot(&input.scope)?.revision, 0);
    assert_eq!(run.reset_at_frontier(&input.scope, d("replacement"), 2),
        Err(CellExecutionError::InferencePending));
    drop(run);
    drop(caller);
    drop(control);
    let mut run = files.open(vec![spec])?;
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        host.root.path(), host.root.path().join("feature.sock"),
    ))?;
    let caller = typed_host(authorizer, &host, 1)?;
    let control = host.control();
    let before = files.bytes()?;
    assert_eq!(caller.recover_typed_cell_step(
        &mut run, &reader, &host.context, &control, input.clone(), || 200,
    ), Err(CellSequenceBridgeErrorV1::Cell(CellExecutionError::UnmeasuredQueueCost)));
    let encoder = reader.typed_encoder::<TemporalTraceConfigV2>();
    assert!(matches!(run.prepare_deferred_step(&encoder, input, 200),
        Err(CellExecutionError::InferencePending)));
    assert_eq!(files.bytes()?, before);
    assert_eq!(original_bytes(&host)?, numerical);
    assert!(tokio::time::timeout(Duration::from_millis(50), listener.accept()).await.is_err());
    Ok(())
}
