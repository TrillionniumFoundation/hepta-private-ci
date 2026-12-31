use super::*;

#[test]
fn projection_bounds_preserve_the_global_head_and_bind_order_to_the_actual_profile()
    -> issuer::Result<()>
{
    let base = admitted_provider(2, vec![Q, 0, 0, Q], unix_ms()? + 60_000);
    for indices in [vec![], vec![0, 0], vec![10], (0..11).collect()] {
        assert!(CellSequenceProjectedProfileV1::bind(
            &base, 10, 0, indices, d("source-frontier"),
        ).is_err());
    }
    let a = CellSequenceProjectedProfileV1::bind(
        &base, 10, 0, vec![2, 0, 4, 1, 3], d("source-frontier"),
    )?;
    let reordered = CellSequenceProjectedProfileV1::bind(
        &base, 10, 0, vec![0, 2, 4, 1, 3], d("source-frontier"),
    )?;
    let legacy_global = CellSequenceReaderV1::bind(
        &base, CellSequenceReadoutV1::new(10, 0)?, d("source-frontier"),
    )?;
    assert_eq!(a.head_digest(), legacy_global.head_digest());
    assert_eq!(a.head_digest(), reordered.head_digest());
    assert_ne!(a.projection_digest(), reordered.projection_digest());
    assert_ne!(a.runtime(), reordered.runtime());
    assert_eq!(a.output_width(), a.ordered_indices().len());
    assert_eq!(a.observation_bytes(), legacy_global.observation_bytes());
    let global = CellSequenceTypedReaderV1::global(&base, 10, 0, d("source-frontier"))?;
    let encoder = global.typed_encoder::<TemporalTraceConfigV2>();
    let scope = typed_scope("encoding");
    let original = global.profile().observation_bytes();
    let encode = |observation: &[u8], frontier: Digest32, encoder_digest: Digest32| {
        encoder.encode(&CellEncodingRequestV1 {
            scope: &scope, source_frontier: frontier, encoder_digest,
            observation, checkpoint: None,
        })
    };
    assert_eq!(encode(&original, d("source-frontier"), d("encoder"))?.feature_vector_q24,
        vec![Q, 0, 0, Q]);
    for offset in [0, 8, 40, 48, 50, 52, 59, 84, 86, 88, 90, 98, 100, 102] {
        let mut changed = original.clone();
        changed[offset] ^= 1;
        assert!(encode(&changed, d("source-frontier"), d("encoder")).is_err());
    }
    assert!(encode(&original, d("other frontier"), d("encoder")).is_err());
    assert!(encode(&original, d("source-frontier"), d("other encoder")).is_err());
    let oversized = vec![0; 8 + 32 + 8 + 4 + 512 * 8 + 256 * 13 + 1];
    assert!(encode(&oversized, d("source-frontier"), d("encoder")).is_err());
    Ok(())
}

#[tokio::test]
async fn changed_projection_child_generation_and_original_genesis_are_rejected_before_writes()
    -> issuer::Result<()>
{
    let expiry = unix_ms()? + 600_000;
    let parent_provider = admitted_provider(1, vec![Q, 0, 0, Q], expiry);
    let parent_reader =
        CellSequenceTypedReaderV1::global(&parent_provider, 10, 0, d("source-frontier"))?;
    let parent = trace_spec(parent_reader.profile(), "parent", 1)?;
    let source_files = PopulationFiles::new()?;
    let mut source = source_files.open(vec![parent.clone()])?;
    let last = typed_input(&parent_reader, &parent, "parent", 10);
    let (_source_host, receipt) =
        execute_global(&mut source, &parent_reader, last.clone(), 1, expiry).await?;
    let child_provider = admitted_provider(2, vec![Q, 0, 0, Q], expiry);
    let indices_a = vec![2, 0, 4, 1, 3];
    let indices_b = vec![9, 8, 7, 6, 5];
    let profile = |indices: Vec<usize>| CellSequenceProjectedProfileV1::bind(
        &child_provider, 10, 0, indices, d("source-frontier"),
    );
    let a = trace_spec(&profile(indices_a.clone())?, "a", 2)?;
    let b = trace_spec(&profile(indices_b.clone())?, "b", 2)?;
    let targets = vec![a.clone(), b.clone()];
    let split = |operation: &str, targets: &[TraceSpec]| source.prepare_split_genesis(
        &parent.scope, &last.operation_id, receipt.semantic_request_digest, id(operation),
        targets.iter().cloned().zip([indices_a.clone(), indices_b.clone()])
            .map(|(partition, indices)| CellTemporalSplitChildV1 { partition, indices }).collect(),
    );
    let genesis = split("original", &targets)?;
    let files = PopulationFiles::new()?;
    let mut run = TraceRun::open_with_split_genesis(
        files.file("journal")?, files.witness()?, genesis, 128,
    )?;
    let reader_a = profile(indices_a.clone())?.bind_split_owner(&run, &a)?;
    let reader_b = profile(indices_b.clone())?.bind_split_owner(&run, &b)?;
    let before = files.bytes()?;
    assert!(profile(vec![0, 2, 4, 1, 3])?.bind_split_owner(&run, &a).is_err());
    assert!(profile(indices_b.clone())?.bind_split_owner(&run, &a).is_err());
    let wrong_generation = CellSequenceProjectedProfileV1::bind(
        &parent_provider, 10, 0, indices_a.clone(), d("source-frontier"),
    )?;
    assert_eq!(wrong_generation.head_digest(), a.definition.native.model_digest);
    assert!(matches!(wrong_generation.bind_split_owner(&run, &a),
        Err(CellExecutionError::ModelBindingMismatch)));
    assert_eq!(files.bytes()?, before);

    // A syntactically valid genesis can contain a target definition whose
    // declared Reader projection disagrees with its migration coordinates.
    // The new owner comparison must reject even when the runtime tuple matches.
    let mismatched_profile = profile(vec![0, 2, 4, 1, 3])?;
    let mismatched_a = trace_spec(&mismatched_profile, "a", 2)?;
    let mismatch_files = PopulationFiles::new()?;
    let mismatch_run = TraceRun::open_with_split_genesis(
        mismatch_files.file("journal")?, mismatch_files.witness()?,
        split("mismatched-order", &[mismatched_a.clone(), b.clone()])?, 128,
    )?;
    let mismatch_bytes = mismatch_files.bytes()?;
    assert!(matches!(
        mismatched_profile.bind_split_owner(&mismatch_run, &mismatched_a),
        Err(CellExecutionError::IncompatibleBundle),
    ));
    assert_eq!(mismatch_files.bytes()?, mismatch_bytes);

    let input = typed_input(&reader_a, &a, "first-child", 11);
    let prepared = typed_ready(&run, &reader_a, input.clone())?;
    let mut host = Host::new(expiry);
    typed_context(&mut host, &prepared);
    let plan = reader_a.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = typed_host(authorizer, &host, 2)?;
    let mut control = host.control();
    typed_assign(&host, &mut control, &plan, 2)?;
    let _attempt = attempt_file(&host)?;
    let numerical = original_bytes(&host)?;
    let attempt = fs::read(host.root.path().join("acquire"))?;
    assert_eq!(caller.dispatch_prepared_split_cell(
        &mut run,
        CellSequenceTypedDispatchV1 {
            reader: &reader_b, context: &host.context, control: &mut control,
            attempt_file: attempt_file(&host)?, resources: NeuronHostResourceSampleV1::default(),
            prepared,
        },
        || panic!("another child must reject before Cell pending"),
    ).await, Err(CellSequenceBridgeErrorV1::Cell(CellExecutionError::IncompatibleBundle)));

    // Full-coordinate Global cannot stand in for a split child: exact split
    // coverage has >=2 nonempty children, so every child is strictly narrower.
    let global = CellSequenceTypedReaderV1::global(&child_provider, 10, 0, d("source-frontier"))?;
    assert_eq!(global.profile().head_digest(), a.definition.native.model_digest);
    assert!(a.definition.native.width < global.profile().output_width());
    let prepared = typed_ready(&run, &reader_a, input.clone())?;
    assert_eq!(caller.dispatch_prepared_typed_cell(
        &mut run,
        CellSequenceTypedDispatchV1 {
            reader: &global, context: &host.context, control: &mut control,
            attempt_file: attempt_file(&host)?, resources: NeuronHostResourceSampleV1::default(),
            prepared,
        },
        || panic!("global profile must reject before Cell pending"),
    ).await, Err(CellSequenceBridgeErrorV1::Cell(CellExecutionError::ModelBindingMismatch)));

    // A different retained genesis at the same scope is not the original
    // reader's lineage, even though the complete target definitions are equal.
    let other_files = PopulationFiles::new()?;
    let mut other = TraceRun::open_with_split_genesis(
        other_files.file("journal")?, other_files.witness()?, split("other-genesis", &targets)?, 128,
    )?;
    assert_ne!(run.split_genesis_receipt()?.genesis_digest, other.split_genesis_receipt()?.genesis_digest);
    let other_bytes = other_files.bytes()?;
    let prepared = typed_ready(&other, &reader_a, input)?;
    assert_eq!(caller.dispatch_prepared_split_cell(
        &mut other,
        CellSequenceTypedDispatchV1 {
            reader: &reader_a, context: &host.context, control: &mut control,
            attempt_file: attempt_file(&host)?, resources: NeuronHostResourceSampleV1::default(),
            prepared,
        },
        || panic!("another genesis must reject before Cell pending"),
    ).await, Err(CellSequenceBridgeErrorV1::Cell(CellExecutionError::IncompatibleBundle)));
    assert_eq!(files.bytes()?, before);
    assert_eq!(other_files.bytes()?, other_bytes);
    assert_eq!(original_bytes(&host)?, numerical);
    assert_eq!(fs::read(host.root.path().join("acquire"))?, attempt);
    assert!(tokio::time::timeout(Duration::from_millis(50), listener.accept()).await.is_err());
    assert!(control.neuron_feature_record(plan.request())?.is_none());
    Ok(())
}
