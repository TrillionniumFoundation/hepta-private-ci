use super::*;

#[cfg(target_os = "linux")]
#[path = "cell_sequence_bridge_readback_tests.rs"]
mod child_readback;

#[tokio::test]
async fn nonassigned_ordinary_owner_is_rejected_before_cell_pending_or_issuer_contact()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    let input = input(&reader, &table);
    let mut run = open_run(&host, table)?;
    let prepared = ready(&run, &reader, input.clone())?;
    bind_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let revision = control
        .get(host.context.request_id.as_str())
        .fixture_value("owner")
        .revision;
    control.cancel(host.context.request_id.as_str(), revision)?;
    let before = fs::read(host.root.path().join("cell-journal"))?;
    assert_eq!(
        caller
            .dispatch_prepared_cell(
                &mut run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &host.context,
                    control: &mut control,
                    attempt_file: attempt_file(&host)?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || panic!("nonassigned owner cannot admit Cell pending")
            )
            .await,
        Err(CellSequenceBridgeErrorV1::ReconcileOnly)
    );
    assert_eq!(fs::read(host.root.path().join("cell-journal"))?, before);
    assert!(matches!(
        run.prepare_deferred_step(&reader, input, /*now_micros*/ 200)?,
        CellDeferredPreparationV1::Ready(_)
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn existing_request_intent_rejects_fresh_cell_pending_without_issuer_contact()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    let input = input(&reader, &table);
    let mut run = open_run(&host, table)?;
    let prepared = ready(&run, &reader, input.clone())?;
    bind_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    control.begin_neuron_feature_request(
        unix_ms()?,
        plan.request().clone(),
        plan.runtime().clone(),
    )?;
    let original = control
        .neuron_feature_request_record(plan.request())?
        .cloned()
        .expect("persisted original request intent");
    let before = original_bytes(&host)?;
    let cell_before = fs::read(host.root.path().join("cell-journal"))?;
    let attempt = attempt_file(&host)?;
    assert_eq!(
        caller
            .dispatch_prepared_cell(
                &mut run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &host.context,
                    control: &mut control,
                    attempt_file: attempt,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || panic!("existing intent cannot admit fresh Cell pending")
            )
            .await,
        Err(CellSequenceBridgeErrorV1::ReconcileOnly)
    );
    assert_eq!(
        control.neuron_feature_request_record(plan.request())?,
        Some(&original)
    );
    assert_eq!(original_bytes(&host)?, before);
    assert_eq!(
        fs::read(host.root.path().join("cell-journal"))?,
        cell_before
    );
    assert!(fs::read(host.root.path().join("acquire"))?.is_empty());
    assert!(matches!(
        run.prepare_deferred_step(&reader, input, /*now_micros*/ 200)?,
        CellDeferredPreparationV1::Ready(_)
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    Ok(())
}

#[tokio::test]
async fn cell_deadline_and_queue_are_checked_after_durable_intents_before_arithmetic()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    for queue_only in [false, true] {
        let mut host = Host::new(unix_ms()? + 60_000);
        let base = reader(host.context.deadline_unix_ms);
        let reader = CellSequenceReaderV1::bind(
            &base,
            CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
            d("source-frontier"),
        )?;
        let mut table = table(&reader);
        if !queue_only {
            table[0].definition.max_queue_age_micros = 2_000_000;
        }
        let input = input(&reader, &table);
        let mut run = open_run(&host, table)?;
        let prepared = ready(&run, &reader, input.clone())?;
        bind_context(&mut host, &prepared);
        let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
        let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
        let mut caller = open_host(authorizer, &host)?;
        let mut control = host.control();
        host.assign(&mut control, &plan);
        let before = original_bytes(&host)?;
        let server = tokio::spawn(issuer::serve_once(listener, |request| {
            Ok(serde_json::to_value(issuer::response(request)?)?)
        }));
        let mut first = true;
        assert_eq!(
            caller
                .dispatch_prepared_cell(
                    &mut run,
                    CellSequenceDispatchV1 {
                        reader: &reader,
                        context: &host.context,
                        control: &mut control,
                        attempt_file: attempt_file(&host)?,
                        resources: NeuronHostResourceSampleV1::default(),
                        prepared,
                    },
                    || {
                        if first {
                            first = false;
                            return 100;
                        }
                        assert!(
                            fs::metadata(host.root.path().join("control"))
                                .fixture_value("control")
                                .len()
                                > before.0.len() as u64
                        );
                        assert!(
                            fs::metadata(host.root.path().join("metrics"))
                                .fixture_value("metrics")
                                .len()
                                > before.1.len() as u64
                        );
                        if queue_only {
                            100_101
                        } else {
                            input.deadline_micros
                        }
                    }
                )
                .await,
            Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::DeadlineExceeded
            ))
        );
        server.await??;
        assert!(
            control
                .neuron_feature_request_record(plan.request())?
                .fixture_value("original intent")
                .receipt
                .is_none()
        );
        assert_eq!(run.snapshot(&input.scope)?.revision, 0);
        assert_eq!(
            caller.recover_cell_step(&mut run, &reader, &host.context, &control, input, || {
                2_000_000
            }),
            Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::UnmeasuredQueueCost
            ))
        );
    }
    Ok(())
}

#[tokio::test]
async fn cancelled_issuer_wait_preserves_unmeasured_pending_and_recovery_has_no_socket()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    let input = input(&reader, &table);
    let mut run = open_run(&host, table.clone())?;
    let prepared = ready(&run, &reader, input.clone())?;
    bind_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let listener = Arc::new(listener);
    let accepting = Arc::clone(&listener);
    let (observed_tx, observed_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let server = tokio::spawn(async move {
        let (mut stream, _) = accepting.accept().await?;
        let size = stream.read_u32().await? as usize;
        if size == 0 || size > 16 * 1024 {
            return Err("request frame bound".into());
        }
        let mut bytes = vec![0; size];
        stream.read_exact(&mut bytes).await?;
        let request: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes)?;
        observed_tx
            .send(request.validate()?.digest())
            .map_err(|_| "observer")?;
        release_rx.await?;
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    });
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let bytes = original_bytes(&host)?;
    let mut operation = Box::pin(caller.dispatch_prepared_cell(
        &mut run,
        CellSequenceDispatchV1 {
            reader: &reader,
            context: &host.context,
            control: &mut control,
            attempt_file: attempt_file(&host)?,
            resources: NeuronHostResourceSampleV1::default(),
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
    assert_eq!(original_bytes(&host)?, bytes);
    assert_eq!(run.snapshot(&input.scope)?.revision, 0);
    assert_eq!(
        run.reset_at_frontier(&input.scope, d("changed-frontier"), /*writer_epoch*/ 2),
        Err(CellExecutionError::InferencePending)
    );
    drop(run);
    drop(caller);
    drop(control);
    let mut reopened = open_run(&host, table)?;
    let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
        host.root.path(),
        host.root.path().join("feature.sock"),
    ))?;
    let caller = open_host(authorizer, &host)?;
    let control = host.control();
    assert_eq!(
        caller.recover_cell_step(
            &mut reopened,
            &reader,
            &host.context,
            &control,
            input.clone(),
            || 200
        ),
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::UnmeasuredQueueCost
        ))
    );
    assert!(matches!(
        reopened.prepare_deferred_step(&reader, input, /*now_micros*/ 200),
        Err(CellExecutionError::InferencePending)
    ));
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, bytes);
    println!(
        "HEPTA_CELL_ASYNC_CANCEL observed_issuer_request=1 numerical_facts=0 queue=None status=UnmeasuredQueueCost"
    );
    Ok(())
}

#[tokio::test]
async fn cold_pending_recovers_original_two_wal_result_without_reexecution() -> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut host = Host::new(unix_ms()? + 60_000);
    let base = reader(host.context.deadline_unix_ms);
    let reader = CellSequenceReaderV1::bind(
        &base,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        d("source-frontier"),
    )?;
    let table = table(&reader);
    let input = input(&reader, &table);
    let mut run = open_run(&host, table.clone())?;
    let prepared = ready(&run, &reader, input.clone())?;
    bind_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, &host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut times = [100, 120, 0].into_iter();
    // A rejected post-dispatch host clock prevents Cell finalization; it does
    // not erase the genuine 20-us sample or either original numerical fact.
    assert_eq!(
        caller
            .dispatch_prepared_cell(
                &mut run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &host.context,
                    control: &mut control,
                    attempt_file: attempt_file(&host)?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || times.next().fixture_value("three original samples")
            )
            .await,
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::DeadlineExceeded
        ))
    );
    server.await??;
    let original = control
        .neuron_feature_request_record(plan.request())?
        .fixture_value("full record")
        .receipt
        .clone()
        .fixture_value("result");
    assert_eq!(run.snapshot(&input.scope)?.revision, 0);
    let bytes = original_bytes(&host)?;
    drop(run);
    drop(caller);
    drop(control);
    assert_eq!(metrics(&host)?.completed_execution_count(), 1);
    fs::remove_file(host.root.path().join("feature.sock"))?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let caller = open_host(authorizer, &host)?;
    let control = host.control();
    let mut reopened = open_run(&host, table)?;
    let receipt = caller.recover_cell_step(
        &mut reopened,
        &reader,
        &host.context,
        &control,
        input.clone(),
        || 200,
    )?;
    assert_eq!(receipt.representation.drive_q24, original.drive_q24);
    assert_eq!(receipt.cost.model_latency_micros, original.latency_micros);
    assert_eq!(receipt.cost.queue_age_micros, 20);
    assert_eq!(reopened.snapshot(&input.scope)?.revision, 1);
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, bytes);
    #[cfg(target_os = "linux")]
    {
        let snapshot = reopened.snapshot(&input.scope)?;
        let checkpoint = snapshot.checkpoint.ok_or("missing recovered checkpoint")?;
        assert_eq!(receipt.checkpoint_after, checkpoint.digest());
        drop(reopened);
        child_readback::compare_fresh_process(&host, &receipt, &checkpoint)?;
        assert_eq!(original_bytes(&host)?, bytes);
        assert!(
            tokio::time::timeout(Duration::from_millis(50), listener.accept())
                .await
                .is_err()
        );
        println!(
            "HEPTA_CELL_COLD_READER current=true receipt_debug_digest_equal=true checkpoint_digest_equal=true revision=1 journal_unchanged=true witness_unchanged=true control_unchanged=true metrics_unchanged=true acquire_unchanged=true contacts=0"
        );
    }
    println!(
        "HEPTA_CELL_ASYNC_RECOVER original_queue_us=20 numerical_executions=1 committed_ticks=1 new_socket_contacts=0"
    );
    Ok(())
}

#[tokio::test]
async fn real_cell_inputs_change_numeric_output_and_commit_original_bound_receipts()
-> issuer::Result<()> {
    let _profile = runtime_profile();
    let mut observed = Vec::new();
    for values in [vec![Q, 0, 0, Q], vec![0, Q, Q, 0]] {
        let mut host = Host::new(unix_ms()? + 60_000);
        let base = provider(
            sequence(
                identity(FeatureModalityV3::Text),
                values,
                vec![1, 1],
                vec![FeatureCoordinatesV3::default(); 2],
                host.context.deadline_unix_ms,
            ),
            /*cap*/ 3,
        );
        let reader = CellSequenceReaderV1::bind(
            &base,
            CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
            d("source-frontier"),
        )?;
        let table = table(&reader);
        let input = input(&reader, &table);
        let mut run = open_run(&host, table.clone())?;
        let versions = run.version_vector().to_vec();
        let prepared = ready(&run, &reader, input.clone())?;
        bind_context(&mut host, &prepared);
        let request = prepared.feature_request();
        let plan = reader.freeze_cell_plan(&request, &host.context)?;
        assert_ne!(request.input_digest, base.source_binding());
        let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
        let mut caller = open_host(authorizer, &host)?;
        let mut control = host.control();
        host.assign(&mut control, &plan);
        let original_owner = control.get(host.context.request_id.as_str()).cloned();
        let before = original_bytes(&host)?;
        let server = tokio::spawn(issuer::serve_once(listener, |request| {
            Ok(serde_json::to_value(issuer::response(request)?)?)
        }));
        let mut samples = 0;
        let receipt = caller
            .dispatch_prepared_cell(
                &mut run,
                CellSequenceDispatchV1 {
                    reader: &reader,
                    context: &host.context,
                    control: &mut control,
                    attempt_file: attempt_file(&host)?,
                    resources: NeuronHostResourceSampleV1::default(),
                    prepared,
                },
                || {
                    if samples == 1 {
                        // Both durable intent records have been written before the
                        // original Cell clock is sampled at the actual backend boundary.
                        assert!(
                            fs::metadata(host.root.path().join("control"))
                                .fixture_value("control")
                                .len()
                                > before.0.len() as u64
                        );
                        assert!(
                            fs::metadata(host.root.path().join("metrics"))
                                .fixture_value("metrics")
                                .len()
                                > before.1.len() as u64
                        );
                    }
                    let now = 100 + samples * 10;
                    samples += 1;
                    now
                },
            )
            .await?;
        assert_eq!(server.await??.validate()?.digest(), plan.digest());
        assert_eq!(receipt.operation_digest, request.input_digest);
        assert_eq!(receipt.representation.prediction_q24, vec![0; 5]);
        assert_eq!(receipt.representation.drive_q24[1..], [0; 4]);
        assert_eq!(receipt.cost.queue_age_micros, 10);
        assert_eq!(receipt.cost.transient_allocation_bytes, 224); // (4*2 + 2*5 + 2 + 2*4)*8
        assert_eq!(receipt.cost.consumed_input_bytes, input.observation.len());
        assert_eq!(run.version_vector(), versions);
        assert_eq!(
            run.snapshot(&input.scope)?
                .checkpoint
                .fixture_value("committed state")
                .sequence(),
            1
        );
        assert_eq!(
            control.get(host.context.request_id.as_str()).cloned(),
            original_owner
        );
        assert!(!receipt.authority.grants_any());
        observed.push(receipt.representation.drive_q24[0]);
        let bytes = original_bytes(&host)?;
        let journal = fs::read(host.root.path().join("cell-journal"))?;
        drop(run);
        drop(caller);
        drop(control);
        let mut reopened = open_run(&host, table)?;
        let authorizer = UnixFinalUseAuthorizer::from_config(issuer::config(
            host.root.path(),
            host.root.path().join("feature.sock"),
        ))?;
        let caller = open_host(authorizer, &host)?;
        let control = host.control();
        assert_eq!(
            caller.recover_cell_step(
                &mut reopened,
                &reader,
                &host.context,
                &control,
                input,
                || panic!("completed retry must not sample clock")
            )?,
            receipt
        );
        assert_eq!(original_bytes(&host)?, bytes);
        assert_eq!(fs::read(host.root.path().join("cell-journal"))?, journal);
    }
    assert_eq!(observed, [10_485_760, 5_592_405]);
    println!("HEPTA_CELL_ASYNC_INPUT outputs_q24={observed:?} completed_replay_no_dispatch=true");
    Ok(())
}
