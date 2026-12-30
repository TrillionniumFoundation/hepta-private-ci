//! Typed checkpoints cross the actual worker bridge and both numerical WALs.
//! Admission, role selection and issuer keys remain explicit test fixtures.
use super::*;

#[path = "cell_sequence_bridge_process_tests.rs"]
mod process;
use codex_hepta_neuron::CellCheckpointV1;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellFamilyV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellMixedCheckpointV1;
use codex_hepta_neuron::CellMixedKernelV1;
use codex_hepta_neuron::CellRoleKernelV1;
use codex_hepta_neuron::TemporalTraceConfigV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleMetricProfileV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;

fn temporal_table(
    reader: &CellSequenceReaderV1<'_>,
) -> Vec<CellJournalPartitionV1<TemporalTraceConfigV2>> {
    table(reader)
        .into_iter()
        .map(|spec| {
            let base = spec.definition;
            let native = TemporalTraceConfigV2 {
                model_digest: base.native.model_digest,
                normalization_digest: base.native.normalization_digest,
                generation: base.native.generation,
                width: base.native.width,
                time_constant_micros: 86_400_000_000,
            };
            let mut runtime = base.runtime;
            runtime.native_config_digest = native.digest().expect("temporal config");
            CellJournalPartitionV1 {
                scope: spec.scope,
                definition: CellDefinitionV1 {
                    cell_id: base.cell_id,
                    bundle_digest: d("typed-sequence-bundle"),
                    state_schema_digest: d("trace-q61-schema"),
                    runtime,
                    native,
                    candidates: base.candidates,
                    max_input_bytes: base.max_input_bytes,
                    max_queue_age_micros: base.max_queue_age_micros,
                    max_resident_bytes: base.max_resident_bytes,
                },
                source_frontier: spec.source_frontier,
                writer_epoch: spec.writer_epoch,
            }
        })
        .collect()
}

fn mixed_role_table(
    reader: &CellSequenceReaderV1<'_>,
) -> issuer::Result<Vec<CellJournalPartitionV1<CellRoleKernelV1<CellMixedKernelV1>>>> {
    temporal_table(reader)
        .into_iter()
        .enumerate()
        .map(|(index, spec)| {
            let (base, family, role) = if index == 0 {
                (
                    spec.definition.into_mixed(),
                    CellFamilyV1::Prediction,
                    CellRoleV1::Predictor,
                )
            } else {
                (
                    table(reader).remove(index).definition.into_mixed(),
                    CellFamilyV1::Control,
                    CellRoleV1::Decision,
                )
            };
            let profile = CellRoleMetricProfileV1::standard_for_role(
                role,
                d("objective"),
                d("unchanged"),
                d("comparison"),
                d("window"),
            );
            let capability = CellCapabilityProfileV1 {
                role,
                observation_schema_digest: d("observations"),
                output_schema_digest: d("out"),
                state_schema_digest: base.state_schema_digest,
                input_port_digest: d("inputs"),
                output_port_digest: d("outputs"),
                termination_port_digest: d("terminal"),
                owner_module: id("proposal"),
                persistence_class: CellPersistenceClassV1::Checkpointed,
                update_mode: CellUpdateModeV1::InferenceOnly,
                fallback_role: None,
                objective_digest: profile.objective_digest,
                resource_budget_digest: d("budget"),
                evaluation_profile_digest: profile.content_digest()?,
                authority: AuthorityPosture::DENY_ALL,
            };
            let role = CellDefinitionV2 {
                cell_id: base.cell_id.clone(),
                generation: base.runtime.generation,
                scope_digest: spec.scope.digest(),
                lineage_digest: d("lineage"),
                role,
                owner_module: capability.owner_module.clone(),
                capability_profile: capability,
                parameter_bundle_digest: base.bundle_digest,
                state_schema_digest: base.state_schema_digest,
                port_abi_digest: d("abi"),
                objective_digest: profile.objective_digest,
                fallback_role: None,
                evidence_owner: id("independent-observer"),
                authority: AuthorityPosture::DENY_ALL,
            };
            Ok(CellJournalPartitionV1 {
                definition: base.bind_role(family, &spec.scope, role, profile)?,
                scope: spec.scope,
                source_frontier: spec.source_frontier,
                writer_epoch: spec.writer_epoch,
            })
        })
        .collect()
}

fn open_typed_run<K: CellKernelV1>(
    host: &Host,
    table: Vec<CellJournalPartitionV1<K>>,
) -> issuer::Result<CellPopulationRunV1<FileAnchorWitnessStore, K>> {
    let file = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(host.root.path().join(name))
    };
    let witness = FileAnchorWitnessStore::open(
        file("cell-witness")?,
        JournalScope {
            scope_digest: d("fixture complete population"),
            objective_digest: d("fixture population owner"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 128,
    )?;
    Ok(CellPopulationRunV1::open_with_kernel(
        file("cell-journal")?,
        witness,
        table,
        /*max_records*/ 128,
    )?)
}

async fn dispatch_typed<K: CellKernelV1>(
    host: &mut Host,
    run: &mut CellPopulationRunV1<FileAnchorWitnessStore, K>,
    reader: &CellSequenceReaderV1<'_>,
    input: CellStepInputV1,
    round: u8,
    final_clock: u64,
) -> issuer::Result<Result<CellDecisionReceiptV1, CellSequenceBridgeErrorV1>> {
    let CellDeferredPreparationV1::Ready(prepared) =
        run.prepare_deferred_step(reader, input, /*now_micros*/ 50)?
    else {
        return Err("expected fresh typed preparation".into());
    };
    host.context.request_id = prepared.feature_request().request_id;
    host.context.scope_digest = prepared.input().scope.digest();
    host.context.ndu_snapshot_digest = prepared.input().ndu_snapshot_digest;
    host.context.reservation_id = id(&format!("typed-reservation-{round}"));
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = open_host(authorizer, host)?;
    let mut control = host.control();
    host.assign(&mut control, &plan);
    let server = tokio::spawn(issuer::serve_once(listener, move |request| {
        let mut response = issuer::response(request)?;
        let NeuronFeatureGrantOutcomeV2::Granted { grant } = &mut response.result else {
            return Err("expected fixture grant".into());
        };
        grant.grant.grant_id = format!("test.typed-grant-{round}");
        grant.grant.nonce = [round + 1; 32];
        grant.signature = SigningKey::from_bytes(&[23; 32])
            .sign(&grant.grant.signing_bytes()?)
            .to_bytes()
            .to_vec();
        Ok(serde_json::to_value(response)?)
    }));
    let attempt = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(host.root.path().join(format!("typed-acquire-{round}")))?;
    attempt.sync_all()?;
    File::open(host.root.path())?.sync_all()?;
    let mut times = [100, 120, final_clock, final_clock, final_clock].into_iter();
    let outcome = caller
        .dispatch_prepared_cell_with_kernel(
            run,
            CellSequenceDispatchV1 {
                reader,
                context: &host.context,
                control: &mut control,
                attempt_file: attempt,
                resources: NeuronHostResourceSampleV1::default(),
                prepared: *prepared,
            },
            || times.next().expect("original clock samples"),
        )
        .await;
    let request = tokio::time::timeout(Duration::from_secs(5), server).await???;
    assert_eq!(request.validate()?.digest(), plan.digest());
    drop(caller);
    drop(control);
    fs::remove_file(host.root.path().join("feature.sock"))?;
    Ok(outcome)
}

async fn exercise_typed_recovery<K: CellKernelV1>(
    build: impl FnOnce(&CellSequenceReaderV1<'_>) -> issuer::Result<Vec<CellJournalPartitionV1<K>>>,
    trace: fn(&K::Checkpoint) -> &[i128],
) -> issuer::Result<K::Checkpoint> {
    let _profile = runtime_profile();
    let expiry = unix_ms()? + 60_000;
    let mut host = Host::new(expiry);
    let first = reader(expiry);
    let second = provider(
        sequence(
            identity(FeatureModalityV3::Text),
            vec![0, Q, Q, 0],
            vec![1, 1],
            vec![FeatureCoordinatesV3::default(); 2],
            expiry,
        ),
        /*cap*/ 3,
    );
    let readers = [&first, &second]
        .map(|base| {
            CellSequenceReaderV1::bind(
                base,
                CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
                d("source-frontier"),
            )
        })
        .into_iter()
        .collect::<Result<Vec<_>, _>>()?;
    let table = build(&readers[0])?;
    let make_input = |cell: usize, round: usize| CellStepInputV1 {
        operation_id: id(&format!("typed-operation-{cell}-{round}")),
        scope: table[cell].scope.clone(),
        source_frontier: table[cell].source_frontier,
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("ndu"),
        monotonic_micros: 10 + round as u64 * 10,
        deadline_micros: 1_000_000,
        observation: readers[round].observation_bytes(),
        candidates: table[cell]
            .definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let mut run = open_typed_run(&host, table.clone())?;
    let versions = run.version_vector().to_vec();
    let first_input = make_input(/*cell*/ 0, /*round*/ 0);
    let receipt = dispatch_typed(
        &mut host,
        &mut run,
        &readers[0],
        first_input.clone(),
        /*round*/ 0,
        /*final_clock*/ 140,
    )
    .await??;
    assert_eq!(
        receipt.representation.drive_q24,
        vec![10_485_760, 0, 0, 0, 0]
    );
    let first_snapshot = run.snapshot(&first_input.scope)?;
    let second_input = make_input(/*cell*/ 0, /*round*/ 1);
    assert_eq!(
        dispatch_typed(
            &mut host,
            &mut run,
            &readers[1],
            second_input.clone(),
            /*round*/ 1,
            /*final_clock*/ 0,
        )
        .await?,
        Err(CellSequenceBridgeErrorV1::Cell(
            CellExecutionError::DeadlineExceeded
        ))
    );
    assert_eq!(run.snapshot(&first_input.scope)?, first_snapshot);
    // Exercise the other partition as well: the mixed cohort must replay a
    // real Sparse checkpoint beside the pending Temporal V2 checkpoint.
    let mut sibling_host = Host::new(expiry);
    let sibling_input = make_input(/*cell*/ 1, /*round*/ 0);
    dispatch_typed(
        &mut sibling_host,
        &mut run,
        &readers[0],
        sibling_input.clone(),
        /*round*/ 2,
        /*final_clock*/ 140,
    )
    .await??;
    let sibling_snapshot = run.snapshot(&sibling_input.scope)?;
    let bytes = original_bytes(&host)?;
    let sibling_bytes = original_bytes(&sibling_host)?;
    assert_eq!(metrics(&host)?.completed_execution_count(), 2);
    assert_eq!(metrics(&sibling_host)?.completed_execution_count(), 1);
    drop(run);

    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let caller = open_host(authorizer, &host)?;
    let control = host.control();
    let mut reopened = open_typed_run(&host, table.clone())?;
    let receipt = caller.recover_cell_step_with_kernel(
        &mut reopened,
        &readers[1],
        &host.context,
        &control,
        second_input.clone(),
        || 200,
    )?;
    assert_eq!(
        receipt.representation.drive_q24,
        vec![5_592_405, 0, 0, 0, 0]
    );
    assert_eq!(receipt.cost.queue_age_micros, 20);
    let saved = reopened.snapshot(&second_input.scope)?;
    let checkpoint = saved.checkpoint.as_ref().expect("typed checkpoint");
    let fraction = 1_i128 << 37;
    let expected = (86_400_000_000_i128 * 10_485_760 * fraction + 10_i128 * 5_592_405 * fraction)
        / (86_400_000_000_i128 + 10);
    assert_ne!(expected % fraction, 0, "fixture must retain Q61 low bits");
    assert_eq!(trace(checkpoint), &[expected, 0, 0, 0, 0]);
    assert_eq!(checkpoint.sequence(), 2);
    assert_eq!(reopened.version_vector(), versions);
    assert_eq!(
        caller.recover_cell_step_with_kernel(
            &mut reopened,
            &readers[1],
            &host.context,
            &control,
            second_input.clone(),
            || panic!("completed retry must not sample the clock"),
        )?,
        receipt
    );
    assert!(
        tokio::time::timeout(Duration::from_millis(50), listener.accept())
            .await
            .is_err()
    );
    assert_eq!(original_bytes(&host)?, bytes);
    assert_eq!(original_bytes(&sibling_host)?, sibling_bytes);
    drop(reopened);
    let reopened = open_typed_run(&host, table)?;
    assert_eq!(reopened.snapshot(&second_input.scope)?, saved);
    assert_eq!(reopened.snapshot(&sibling_input.scope)?, sibling_snapshot);
    println!(
        "HEPTA_TYPED_CELL_RECOVERY numerical_executions=3 sequence=2 q61_low_bits_preserved=true new_issuer_contacts=0"
    );
    Ok(sibling_snapshot.checkpoint.expect("sibling checkpoint"))
}

#[tokio::test]
async fn temporal_v2_worker_recovery_preserves_exact_state() -> issuer::Result<()> {
    let sibling = exercise_typed_recovery(
        |reader| Ok(temporal_table(reader)),
        |checkpoint| checkpoint.trace_q61(),
    )
    .await?;
    assert_eq!(
        sibling.trace_q61(),
        &[10_485_760_i128 * (1_i128 << 37), 0, 0, 0, 0]
    );
    Ok(())
}

#[tokio::test]
async fn role_bound_mixed_worker_recovery_preserves_exact_state() -> issuer::Result<()> {
    let sibling = exercise_typed_recovery(mixed_role_table, |checkpoint| {
        let CellMixedCheckpointV1::TemporalV2(checkpoint) = checkpoint else {
            panic!("expected Temporal V2 variant");
        };
        checkpoint.trace_q61()
    })
    .await?;
    assert!(matches!(sibling, CellMixedCheckpointV1::Sparse(_)));
    Ok(())
}
