use super::*;

#[tokio::test]
async fn real_temporal_split_reader_preserves_q61_projection_and_cold_original_receipt()
    -> issuer::Result<()>
{
    let expiry = unix_ms()? + 600_000;
    let zero = admitted_provider(1, vec![0; 4], expiry);
    let drive = admitted_provider(1, vec![Q, 0, 0, Q], expiry);
    let initial = CellSequenceTypedReaderV1::global(&zero, 10, 0, d("source-frontier"))?;
    let parent_reader = CellSequenceTypedReaderV1::global(&drive, 10, 0, d("source-frontier"))?;
    assert_eq!(initial.profile().head_digest(), parent_reader.profile().head_digest());
    assert_eq!(initial.profile().runtime(), parent_reader.profile().runtime());
    let source_spec = trace_spec(initial.profile(), "parent", 1)?;
    let source_files = PopulationFiles::new()?;
    let mut source = source_files.open(vec![source_spec.clone()])?;
    let input = typed_input(&initial, &source_spec, "zero", 10);
    let (_zero_host, zero_receipt) = execute_global(&mut source, &initial, input, 1, expiry).await?;
    assert_eq!(zero_receipt.representation.drive_q24, vec![0; 10]);
    let last = typed_input(&parent_reader, &source_spec, "low-bits", 11);
    let (_parent_host, parent_receipt) =
        execute_global(&mut source, &parent_reader, last.clone(), 1, expiry).await?;
    assert_eq!(parent_receipt.representation.drive_q24[0], 10_485_760);
    let parent = source.snapshot(&source_spec.scope)?.checkpoint.expect("parent checkpoint");
    let factor = 1_i128 << 37;
    let expected_low = 10_485_760_i128 * factor / (i128::from(TAU) + 1);
    assert_eq!(parent.trace_q61()[0], expected_low);
    assert!(expected_low > 0 && expected_low < factor);
    assert_eq!(parent.trace_q24().collect::<Vec<_>>(), vec![0; 10]);
    let original_source = source_files.bytes()?;

    // Generation 2 is an actual admitted sequence identity, control assignment
    // and worker generation. It is not copied onto a generation-1 receipt.
    let child_provider = admitted_provider(2, vec![Q, 0, 0, Q], expiry);
    let indices_a = vec![2, 0, 4, 1, 3];
    let indices_b = vec![9, 8, 7, 6, 5];
    let profile_a = CellSequenceProjectedProfileV1::bind(
        &child_provider, 10, 0, indices_a.clone(), d("source-frontier"),
    )?;
    let profile_b = CellSequenceProjectedProfileV1::bind(
        &child_provider, 10, 0, indices_b.clone(), d("source-frontier"),
    )?;
    let a = trace_spec(&profile_a, "child-a", 2)?;
    let b = trace_spec(&profile_b, "child-b", 2)?;
    assert_eq!(a.definition.native.model_digest, source_spec.definition.native.model_digest);
    assert_eq!(b.definition.native.model_digest, source_spec.definition.native.model_digest);
    assert_ne!(profile_a.runtime(), profile_b.runtime());
    assert!(a.definition.native.width < source_spec.definition.native.width);
    assert!(b.definition.native.width < source_spec.definition.native.width);
    let targets = vec![a.clone(), b.clone()];
    let genesis = source.prepare_split_genesis(
        &source_spec.scope, &last.operation_id, parent_receipt.semantic_request_digest,
        id("typed-reader-split"),
        vec![
            CellTemporalSplitChildV1 { partition: a.clone(), indices: indices_a.clone() },
            CellTemporalSplitChildV1 { partition: b.clone(), indices: indices_b.clone() },
        ],
    )?;
    let identity = genesis.identity();
    let files = PopulationFiles::new()?;
    let mut children = TraceRun::open_with_split_genesis(
        files.file("journal")?, files.witness()?, genesis, 128,
    )?;
    let reader_a = profile_a.bind_split_owner(&children, &a)?;
    let reader_b = profile_b.bind_split_owner(&children, &b)?;
    let initial_a = children.snapshot(&a.scope)?.checkpoint.expect("child genesis");
    assert_eq!(initial_a.trace_q61(),
        indices_a.iter().map(|&i| parent.trace_q61()[i]).collect::<Vec<_>>());
    assert_eq!((initial_a.sequence(), initial_a.monotonic_micros()), (2, 11));
    let input_a = typed_input(&reader_a, &a, "child-a-step", 12);
    let (host_a, receipt_a) =
        execute_split(&mut children, &reader_a, input_a.clone(), expiry).await?;
    assert_eq!(receipt_a.representation.drive_q24, vec![0, 10_485_760, 0, 0, 0]);
    let checkpoint_a = children.snapshot(&a.scope)?.checkpoint.expect("child after dispatch");
    let expected_next = (i128::from(TAU) * expected_low + 10_485_760_i128 * factor)
        / (i128::from(TAU) + 1);
    assert_eq!(checkpoint_a.trace_q61(), &[0, expected_next, 0, 0, 0]);
    let input_b = typed_input(&reader_b, &b, "child-b-step", 12);
    let (_host_b, receipt_b) =
        execute_split(&mut children, &reader_b, input_b, expiry).await?;
    assert_eq!(receipt_b.representation.drive_q24, vec![0; 5]);
    assert_eq!(children.snapshot(&a.scope)?.checkpoint.as_ref(), Some(&checkpoint_a));
    assert_eq!(children.split_genesis_receipt()?.genesis_digest, identity);
    let retained = files.bytes()?;
    drop(children);
    drop(reader_a);
    drop(reader_b);

    // An ordinary CJ03 open or a changed cold target table must not reinterpret
    // this acknowledged genesis. Each failed open leaves both original files.
    assert!(TraceRun::open_with_kernel(
        files.file("journal")?, files.witness()?, targets.clone(), 128,
    ).is_err());
    let mut wrong = targets.clone();
    wrong[0].definition.runtime.runtime_digest = d("different projection runtime");
    assert!(TraceRun::reopen_with_split_genesis(
        files.file("journal")?, files.witness()?, source_spec.clone(),
        wrong, identity, 128,
    ).is_err());
    assert_eq!(files.bytes()?, retained);
    let mut children = TraceRun::reopen_with_split_genesis(
        files.file("journal")?, files.witness()?, source_spec,
        targets, identity, 128,
    )?;
    let cold_profile = CellSequenceProjectedProfileV1::bind(
        &child_provider, 10, 0, indices_a, d("source-frontier"),
    )?;
    let cold_reader = cold_profile.bind_split_owner(&children, &a)?;
    let control_before = original_bytes(&host_a)?;
    let attempt_before = fs::read(host_a.root.path().join("acquire"))?;
    fs::remove_file(host_a.root.path().join("feature.sock"))?;
    let (authorizer, listener) = issuer::endpoint(host_a.root.path()).await?;
    let caller = typed_host(authorizer, &host_a, 2)?;
    let control = host_a.control();
    assert_eq!(caller.recover_split_cell_step(
        &mut children, &cold_reader, &host_a.context, &control, input_a,
        || panic!("completed original Cell retry must not sample the clock"),
    )?, receipt_a);
    assert_eq!(children.snapshot(&a.scope)?.checkpoint, Some(checkpoint_a));
    assert!(tokio::time::timeout(Duration::from_millis(50), listener.accept()).await.is_err());
    assert_eq!(original_bytes(&host_a)?, control_before);
    assert_eq!(fs::read(host_a.root.path().join("acquire"))?, attempt_before);
    assert_eq!(files.bytes()?, retained);
    assert_eq!(source_files.bytes()?, original_source);
    Ok(())
}

#[tokio::test]
async fn cold_typed_pending_reads_original_projected_numerical_fact_and_late_abstains()
    -> issuer::Result<()>
{
    let expiry = unix_ms()? + 600_000;
    let base = admitted_provider(1, vec![Q, 0, 0, Q], expiry);
    let reader = CellSequenceTypedReaderV1::global(&base, 10, 0, d("source-frontier"))?;
    let parent = trace_spec(reader.profile(), "parent", 1)?;
    let source_files = PopulationFiles::new()?;
    let mut source = source_files.open(vec![parent.clone()])?;
    let last = typed_input(&reader, &parent, "parent", 10);
    let (_host, receipt) = execute_global(&mut source, &reader, last.clone(), 1, expiry).await?;
    let child_provider = admitted_provider(2, vec![Q, 0, 0, Q], expiry);
    let indices = [vec![2, 0, 4, 1, 3], vec![9, 8, 7, 6, 5]];
    let profiles = [
        CellSequenceProjectedProfileV1::bind(&child_provider, 10, 0, indices[0].clone(), d("source-frontier"))?,
        CellSequenceProjectedProfileV1::bind(&child_provider, 10, 0, indices[1].clone(), d("source-frontier"))?,
    ];
    let targets = vec![trace_spec(&profiles[0], "a", 2)?, trace_spec(&profiles[1], "b", 2)?];
    let genesis = source.prepare_split_genesis(
        &parent.scope, &last.operation_id, receipt.semantic_request_digest, id("pending-split"),
        targets.iter().cloned().zip(indices.iter().cloned())
            .map(|(partition, indices)| CellTemporalSplitChildV1 { partition, indices }).collect(),
    )?;
    let identity = genesis.identity();
    let files = PopulationFiles::new()?;
    let mut run = TraceRun::open_with_split_genesis(files.file("journal")?, files.witness()?, genesis, 128)?;
    let [first, _second] = profiles;
    let reader = first.bind_split_owner(&run, &targets[0])?;
    let input = typed_input(&reader, &targets[0], "pending-child", 11);
    let mut host = Host::new(expiry);
    let prepared = typed_ready(&run, &reader, input.clone())?;
    typed_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = typed_host(authorizer, &host, 2)?;
    let mut control = host.control();
    typed_assign(&host, &mut control, &plan, 2)?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut times = [100, 120, 0].into_iter();
    assert_eq!(caller.dispatch_prepared_split_cell(
        &mut run,
        CellSequenceTypedDispatchV1 {
            reader: &reader, context: &host.context, control: &mut control,
            attempt_file: attempt_file(&host)?, resources: NeuronHostResourceSampleV1::default(),
            prepared,
        },
        || times.next().expect("original samples"),
    ).await, Err(CellSequenceBridgeErrorV1::Cell(CellExecutionError::DeadlineExceeded)));
    server.await??;
    let original = control.neuron_feature_record(plan.request())?
        .expect("original control record").receipt.clone().expect("original numerical result");
    assert_eq!(original.drive_q24, vec![0, 10_485_760, 0, 0, 0]);
    assert_eq!(run.snapshot(&input.scope)?.revision, 1); // Only the existing genesis.
    let numerical_bytes = original_bytes(&host)?;
    drop(run);
    drop(reader);
    drop(caller);
    drop(control);
    fs::remove_file(host.root.path().join("feature.sock"))?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let caller = typed_host(authorizer, &host, 2)?;
    let control = host.control();
    let mut run = TraceRun::reopen_with_split_genesis(
        files.file("journal")?, files.witness()?, parent, targets.clone(), identity, 128,
    )?;
    let reader = CellSequenceProjectedProfileV1::bind(
        &child_provider, 10, 0, indices[0].clone(), d("source-frontier"),
    )?.bind_split_owner(&run, &targets[0])?;
    let receipt = caller.recover_split_cell_step(
        &mut run, &reader, &host.context, &control, input.clone(), || 2_000_000,
    )?;
    assert_eq!(receipt.representation.drive_q24, original.drive_q24);
    assert_eq!(receipt.cost.model_latency_micros, original.latency_micros);
    assert_eq!(receipt.cost.queue_age_micros, 20);
    assert!(receipt.deadline_exceeded);
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert_eq!(run.snapshot(&input.scope)?.revision, 2);
    assert!(tokio::time::timeout(Duration::from_millis(50), listener.accept()).await.is_err());
    assert_eq!(original_bytes(&host)?, numerical_bytes);
    let committed = files.bytes()?;
    assert_eq!(caller.recover_split_cell_step(
        &mut run, &reader, &host.context, &control, input,
        || panic!("late exact retry must use the original completed receipt"),
    )?, receipt);
    assert_eq!(files.bytes()?, committed);
    Ok(())
}
