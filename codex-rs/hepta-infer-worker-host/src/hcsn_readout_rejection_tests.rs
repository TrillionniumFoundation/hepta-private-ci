use super::*;

fn different_core(width: usize) -> issuer::Result<HcsnLeasedModelV1> {
    let projection = HcsnLeasedDenseV1::new(width, vec![0.0; width * width], vec![0.0; width])?;
    let mut readout = vec![0.0; 28 * (width + 7)];
    readout[width + 6] = 1.0;
    Ok(HcsnLeasedModelV1::new(HcsnLeasedDenseV1::new(/*columns*/ 32, vec![0.0; 32 * width], vec![0.0; width])?,
        vec![HcsnLeasedBlockV1 { drive: projection.clone(), time: projection.clone(), gate: projection.clone(), out: projection }],
        HcsnLeasedDynamicsV1 { dt_min: 0.02, dt_max: 1.0, rms_epsilon: 1e-8, initial_boundary: 0.5, initial_ready: 0.5, residual_scale: 1.0 },
        readout, std::array::from_fn(|index| (index + 1) as f64), [1.0 / 15.0; 15], HcsnLeasedReceiptModeV1::Disabled)?)
}

#[tokio::test]
async fn readout_transfer_rejects_changed_core_schema_transport_budget_and_stale_parent() -> issuer::Result<()> {
    let fixture = Fixture::new([Q / 2; 32])?;
    let spec = source_spec(&fixture);
    let mut parent = fixture.run()?;
    let mut control = fixture.control()?;
    let first = operation(&fixture, &fixture.provider, &spec, "initial", /*monotonic*/ 10, [Q / 2; 32])?;
    let (receipt, _) = execute(&fixture, "parent", &fixture.provider, &spec, &mut parent, &mut control, &first).await?;
    let (target, _) = selected_target(&fixture, changed_readout(&fixture)?, fixture.provider.projection().clone())?;
    let plan = parent.prepare_readout_genesis(&spec.scope, &receipt.operation_id, receipt.semantic_request_digest, id("migration"), target.clone())?;
    let before = (parent.snapshot(&spec.scope)?, fixture.files()?);
    let mut cases = Vec::new();
    let mut wrong = target.clone(); wrong.definition.state_schema_digest = d("changed state schema"); cases.push(wrong);
    let mut wrong = target.clone(); wrong.definition.runtime.generation = Generation::new(/*value*/ 1)?; cases.push(wrong);
    let mut wrong = target.clone(); wrong.definition.max_resident_bytes += 1; cases.push(wrong);
    let mut wrong = target.clone(); wrong.writer_epoch = 1; cases.push(wrong);
    let mut wrong = target.clone(); wrong.scope.run_id = spec.scope.run_id.clone(); cases.push(wrong);
    let mut wrong = target.clone(); wrong.source_frontier = d("changed source frontier"); cases.push(wrong);
    let mut wrong = target.clone(); wrong.definition.runtime.calibration.valid_from_sequence = 10; cases.push(wrong);
    for width in [4, 8] {
        cases.push(selected_target(&fixture, different_core(width)?, fixture.provider.projection().clone())?.0);
    }
    cases.push(selected_target(&fixture, spec.definition.native.recurrent_kernel().model().clone(), fixture.provider.projection().clone())?.0);
    let changed_projection = HcsnQ24Affine32V1::new(fixture.provider.projection().input_profile().clone(),
        fixture.provider.projection().output_profile().clone(), vec![0; 1024], vec![0; 32])?;
    cases.push(selected_target(&fixture, changed_readout(&fixture)?, changed_projection)?.0);
    for invalid in cases {
        assert!(parent.prepare_readout_genesis(&spec.scope, &receipt.operation_id, receipt.semantic_request_digest,
            id("migration"), invalid).is_err());
        assert_eq!((parent.snapshot(&spec.scope)?, fixture.files()?), before);
    }
    let encoded = before.0.checkpoint.as_ref().ok_or("original source")?.encode();
    assert!(HcsnLeasedCheckpointV1::decode(&encoded, target.definition.native.recurrent_kernel()).is_err());
    let second = operation(&fixture, &fixture.provider, &spec, "advanced", /*monotonic*/ 20, [-Q / 2; 32])?;
    let (advanced, _) = execute(&fixture, "parent", &fixture.provider, &spec, &mut parent, &mut control, &second).await?;
    let before_stale = (parent.snapshot(&spec.scope)?, fixture.files()?);
    assert!(parent.prepare_readout_genesis(&spec.scope, &receipt.operation_id, receipt.semantic_request_digest,
        id("migration"), target.clone()).is_err());
    assert!(matches!(parent.fence_readout_genesis(CellHcsnReadoutFenceRequestV1 { scope: spec.scope.clone(),
        source_operation_id: advanced.operation_id.clone(), source_request_digest: advanced.semantic_request_digest,
        migration_operation_id: id("migration"), target: target.clone(), expected_genesis_digest: plan.identity() }),
        Err(CellExecutionError::CommitConflict)));
    assert_eq!(parent.readout_parent_fence_receipt(&spec.scope)?, None);
    assert_eq!((parent.snapshot(&spec.scope)?, fixture.files()?), before_stale);
    let pending_source = operation(&fixture, &fixture.provider, &spec, "pending", /*monotonic*/ 30, [Q / 4; 32])?;
    let CellDeferredPreparationV1::Ready(prepared) = parent.prepare_deferred_step(fixture.provider.projection().input_profile(),
        pending_source.event().input().clone(), /*now_micros*/ 40)? else { return Err("fresh pending event".into()); };
    parent.admit_deferred_step(*prepared, /*now_micros*/ 50)?;
    let pending_bytes = fixture.files()?;
    assert!(matches!(parent.prepare_readout_genesis(&spec.scope, &advanced.operation_id, advanced.semantic_request_digest,
        id("migration"), target), Err(CellExecutionError::InferencePending)));
    assert_eq!(fixture.files()?, pending_bytes);
    println!("HEPTA_READOUT_REJECT target_cases=11 old_bytes_incompatible=1 stale_parent=1 pending_parent=1 real_parent_affine=2");
    Ok(())
}

#[tokio::test]
async fn readout_genesis_preserves_first_sequence_and_refuses_acknowledged_missing_state() -> issuer::Result<()> {
    let fixture = Fixture::new([Q / 2; 32])?;
    let spec = source_spec(&fixture);
    let mut parent = fixture.run()?;
    let mut control = fixture.control()?;
    let initial = operation(&fixture, &fixture.provider, &spec, "only-parent-event", /*monotonic*/ 10, [Q / 2; 32])?;
    let (receipt, _) = execute(&fixture, "parent", &fixture.provider, &spec, &mut parent, &mut control, &initial).await?;
    let source = parent.snapshot(&spec.scope)?.checkpoint.ok_or("source")?;
    let (target, provider) = selected_target(&fixture, changed_readout(&fixture)?, fixture.provider.projection().clone())?;
    let plan = parent.prepare_readout_genesis(&spec.scope, &receipt.operation_id, receipt.semantic_request_digest,
        id("first-sequence-migration"), target.clone())?;
    let mut request = CellHcsnReadoutFenceRequestV1 { scope: spec.scope.clone(), source_operation_id: receipt.operation_id,
        source_request_digest: receipt.semantic_request_digest, migration_operation_id: id("first-sequence-migration"),
        target: target.clone(), expected_genesis_digest: d("incorrect expected genesis") };
    let before = fixture.files()?;
    assert!(matches!(parent.fence_readout_genesis(request.clone()), Err(CellExecutionError::CommitConflict)));
    assert_eq!(fixture.files()?, before);
    request.expected_genesis_digest = plan.identity();
    let genesis = parent.fence_readout_genesis(request)?;
    match target_run(&fixture, genesis.clone(), /*maximum*/ 3) {
        Ok(_) => return Err("undersized journal accepted".into()),
        Err(error) => assert_eq!(error.downcast_ref::<CellExecutionError>(), Some(&CellExecutionError::CapacityExceeded)),
    }
    assert_eq!(fs::metadata(fixture.root.path().join("successor-journal"))?.len(), 0);
    let successor = target_run(&fixture, genesis.clone(), /*maximum*/ 128)?;
    let snapshot = successor.snapshot(&target.scope)?;
    let carried = snapshot.checkpoint.as_ref().ok_or("first-sequence carry")?;
    assert_eq!(carried.state(), source.state());
    assert_eq!((carried.sequence(), carried.state().cursor(), carried.monotonic_micros(), carried.origin_micros()), (1, 1, 10, 10));
    assert_eq!(HcsnLeasedCheckpointV1::decode(&carried.encode(), target.definition.native.recurrent_kernel())?, *carried);
    let migration = successor.readout_genesis_receipt()?;
    drop(successor);
    let path = fixture.root.path().join("successor-journal");
    let complete = fs::read(&path)?;
    let damaged = fixture.file("successor-journal")?;
    damaged.set_len((complete.len() - 1) as u64)?;
    damaged.sync_all()?;
    drop(damaged);
    let damaged_bytes = fixture.files()?;
    match target_run(&fixture, genesis.clone(), /*maximum*/ 128) {
        Ok(_) => return Err("acknowledged missing frame accepted".into()),
        Err(error) => assert_eq!(error.downcast_ref::<CellExecutionError>(), Some(&CellExecutionError::AcknowledgedHistoryMissing)),
    }
    assert_eq!(fixture.files()?, damaged_bytes);
    // Restore the exact retained bytes in this fault fixture; no recovery API
    // fabricates the missing acknowledged source or target history.
    fs::write(&path, &complete)?;
    fixture.file("successor-journal")?.sync_all()?;
    let mut successor = target_run(&fixture, genesis, /*maximum*/ 128)?;
    assert_eq!(successor.snapshot(&target.scope)?, snapshot);
    assert_eq!(successor.readout_genesis_receipt()?, migration);
    let rollback = operation(&fixture, &provider, &target, "clock-rollback", /*monotonic*/ 9, [Q / 2; 32])?;
    let before_clock = fixture.files()?;
    assert!(matches!(successor.prepare_deferred_step(provider.projection().input_profile(), rollback.event().input().clone(),
        /*now_micros*/ 20), Err(CellExecutionError::StateTransitionRejected)));
    assert_eq!(fixture.files()?, before_clock);
    let next = operation(&fixture, &provider, &target, "valid-equal-clock", /*monotonic*/ 10, [-Q / 2; 32])?;
    execute(&fixture, "successor", &provider, &target, &mut successor, &mut control, &next).await?;
    let latest = successor.snapshot(&target.scope)?.checkpoint.ok_or("renewed state")?;
    assert_eq!((latest.sequence(), latest.state().cursor(), latest.origin_micros()), (2, 2, 10));
    assert_eq!(latest.state().memory_bits(), source.state().memory_bits());
    assert_eq!(latest.state().physical_time(), 0.0);
    assert_ne!(latest.state().boundary_bits(), source.state().boundary_bits());
    println!("HEPTA_READOUT_FIRST_SEQUENCE sequence_one_carry=1 acknowledged_loss_rejected_without_repair=1 clock_rollback_rejected=1 real_successor_affine=1");
    Ok(())
}
