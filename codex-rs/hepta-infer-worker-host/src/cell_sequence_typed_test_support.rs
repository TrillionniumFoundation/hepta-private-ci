//! Linux-only fixtures inherit the real executable/artifact/Unix issuer path.
//! Source admission and the issuer key are explicit fixtures, not deployment.
use super::*;
use crate::CellSequenceProjectedProfileV1;
use crate::CellSequenceTypedDispatchV1;
use crate::CellSequenceTypedReaderV1;
use codex_hepta_neuron::CellCheckpointV1;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellTemporalSplitChildV1;
use codex_hepta_neuron::TemporalTraceConfigV2;

#[path = "cell_sequence_typed_genesis_tests.rs"]
mod genesis_tests;
#[path = "cell_sequence_typed_binding_tests.rs"]
mod binding_tests;
#[path = "cell_sequence_typed_role_tests.rs"]
mod role_tests;
#[path = "cell_sequence_typed_cancel_tests.rs"]
mod cancel_tests;

type TraceSpec = CellJournalPartitionV1<TemporalTraceConfigV2>;
type TraceRun = CellPopulationRunV1<FileAnchorWitnessStore, TemporalTraceConfigV2>;
const TAU: u64 = 86_400_000_000;

struct PopulationFiles(tempfile::TempDir);
impl PopulationFiles {
    fn new() -> issuer::Result<Self> {
        Ok(Self(tempfile::tempdir()?))
    }
    fn file(&self, name: &str) -> issuer::Result<File> {
        Ok(OpenOptions::new().read(true).write(true).create(true)
            .truncate(false).mode(0o600).open(self.0.path().join(name))?)
    }
    fn witness(&self) -> issuer::Result<FileAnchorWitnessStore> {
        Ok(FileAnchorWitnessStore::open(
            self.file("witness")?,
            JournalScope {
                scope_digest: d("typed population file owner"),
                objective_digest: d("typed population witness"),
            },
            Generation::new(1)?,
            128,
        )?)
    }
    fn bytes(&self) -> issuer::Result<(Vec<u8>, Vec<u8>)> {
        Ok((fs::read(self.0.path().join("journal"))?, fs::read(self.0.path().join("witness"))?))
    }
    fn open<K: CellKernelV1>(&self, table: Vec<CellJournalPartitionV1<K>>)
        -> issuer::Result<CellPopulationRunV1<FileAnchorWitnessStore, K>>
    {
        Ok(CellPopulationRunV1::open_with_kernel(self.file("journal")?, self.witness()?, table, 128)?)
    }
}

fn admitted_provider(generation: u64, values: Vec<i64>, expiry: u64) -> SequenceReaderProviderV1 {
    let mut original = identity(FeatureModalityV3::Text);
    original.base.generation = Generation::new(generation).expect("fixture generation");
    provider(sequence(original, values, vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2], expiry), 3)
}

fn profile_runtime(
    profile: &CellSequenceProjectedProfileV1<'_>,
    generation: u64,
    native_config_digest: Digest32,
) -> NeuronRuntimeConfigV1 {
    let selected = profile.runtime();
    let generation = Generation::new(generation).expect("fixture generation");
    NeuronRuntimeConfigV1 {
        config_id: id("typed-cell-config"),
        generation,
        model_id: selected.model_id.clone(),
        model_manifest_digest: selected.model_manifest_digest,
        encoder_digest: d("encoder"),
        head_digest: profile.head_digest(),
        weights_digest: selected.weights_digest,
        tokenizer_digest: selected.tokenizer_digest,
        preprocessor_digest: selected.preprocessor_digest,
        quantization_digest: selected.quantization_digest,
        runtime_digest: selected.runtime_digest,
        device_digest: selected.device_digest,
        normalization_digest: d("normalizer"),
        native_config_digest,
        input_feature_dimension: 4,
        state_width: profile.output_width(),
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("fixture calibration"),
            ood_artifact_digest: d("fixture ood"),
            generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 500_000,
            p99_latency_micros: 1_000_000,
            transient_allocation_bytes: 1_000_000,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    }
}

fn typed_scope(cell: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("agent"),
        cell_id: id(cell),
        run_id: id("run"),
        principal_digest: d("fixture admitted subject"),
    }
}

fn candidates() -> Vec<CellCandidateV1> {
    [
        ("action", 0, CellCandidateKindV1::Action),
        ("slow", 1, CellCandidateKindV1::SlowPath),
        ("abstain", 4, CellCandidateKindV1::Abstain),
    ].into_iter().map(|(name, activation_index, kind)| CellCandidateV1 {
        candidate_id: id(name), activation_index, kind,
    }).collect()
}

fn trace_spec(
    profile: &CellSequenceProjectedProfileV1<'_>,
    cell: &str,
    generation: u64,
) -> issuer::Result<TraceSpec> {
    let native = TemporalTraceConfigV2 {
        model_digest: profile.head_digest(),
        normalization_digest: d("normalizer"),
        generation: Generation::new(generation)?,
        width: profile.output_width(),
        time_constant_micros: TAU,
    };
    Ok(CellJournalPartitionV1 {
        scope: typed_scope(cell),
        definition: CellDefinitionV1 {
            cell_id: id(cell),
            bundle_digest: d(cell),
            state_schema_digest: d("typed temporal state"),
            runtime: profile_runtime(profile, generation, native.digest()?),
            native,
            candidates: candidates(),
            max_input_bytes: 8192,
            max_queue_age_micros: 100_000,
            max_resident_bytes: 16 * 1024 * 1024 * 1024,
        },
        source_frontier: d("source-frontier"),
        writer_epoch: 1,
    })
}

fn typed_input<K: CellKernelV1>(
    reader: &CellSequenceTypedReaderV1<'_>,
    spec: &CellJournalPartitionV1<K>,
    operation: &str,
    time: u64,
) -> CellStepInputV1 {
    CellStepInputV1 {
        operation_id: id(operation),
        scope: spec.scope.clone(),
        source_frontier: spec.source_frontier,
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("ndu"),
        monotonic_micros: time,
        deadline_micros: 1_000_000,
        observation: reader.profile().observation_bytes(),
        candidates: spec.definition.candidates.iter().map(|c| CellCandidateMaskV1 {
            candidate_id: c.candidate_id.clone(), allowed: true,
        }).collect(),
    }
}

fn typed_ready<K: CellKernelV1>(
    run: &CellPopulationRunV1<FileAnchorWitnessStore, K>,
    reader: &CellSequenceTypedReaderV1<'_>,
    input: CellStepInputV1,
) -> issuer::Result<CellPreparedDispatchV1<K>> {
    let encoder = reader.typed_encoder::<K>();
    let CellDeferredPreparationV1::Ready(prepared) =
        run.prepare_deferred_step(&encoder, input, 50)?
    else { return Err("fresh typed preparation expected".into()); };
    Ok(*prepared)
}

fn typed_context<K: CellKernelV1>(host: &mut Host, prepared: &CellPreparedDispatchV1<K>) {
    host.context.request_id = prepared.feature_request().request_id;
    host.context.scope_digest = prepared.input().scope.digest();
    host.context.ndu_snapshot_digest = prepared.input().ndu_snapshot_digest;
}

fn typed_metrics(host: &Host, generation: u64) -> issuer::Result<NeuronMetricsGroupCommitWriterV1> {
    let file = OpenOptions::new().read(true).write(true).create(true).truncate(false)
        .mode(0o600).open(host.root.path().join("metrics"))?;
    Ok(NeuronMetricsGroupCommitWriterV1::open(file, host.context.scope_digest, Generation::new(generation)?)?)
}

fn typed_host(authorizer: UnixFinalUseAuthorizer, host: &Host, generation: u64)
    -> issuer::Result<SequenceReaderHostV2>
{
    Ok(authorizer.into_sequence_reader_host(
        host.context.worker_id.clone(), Generation::new(generation)?,
        host.context.scope_digest, typed_metrics(host, generation)?,
    )?)
}

fn typed_assign(
    host: &Host,
    control: &mut DurableInferenceControl,
    plan: &NeuronFeaturePlanV2,
    generation: u64,
) -> issuer::Result<()> {
    let submitted = control.submit(host.now, InferenceRequest {
        request_id: host.context.request_id.to_string(),
        principal_id: "subject".into(),
        model_digest: plan.runtime().model_manifest_digest.to_string(),
        payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
        maximum_tokens: 1,
        deadline_ms: host.context.deadline_unix_ms,
        semantic_digest: plan.digest().to_string(),
    })?;
    let reserved = control.reserve(host.now, host.context.request_id.as_str(), submitted.revision,
        Reservation {
            reservation_id: host.context.reservation_id.to_string(),
            quota_units: 1, maximum_tokens: 1, authority_epoch: 1,
            valid_until_ms: host.context.deadline_unix_ms,
        })?;
    control.assign(host.context.request_id.as_str(), reserved.revision, Assignment {
        worker_id: host.context.worker_id.to_string(),
        worker_generation: generation,
        assignment_digest: d("fixture assignment").to_string(),
    })?;
    Ok(())
}

async fn execute_global<K: CellKernelV1>(
    run: &mut CellPopulationRunV1<FileAnchorWitnessStore, K>,
    reader: &CellSequenceTypedReaderV1<'_>,
    input: CellStepInputV1,
    generation: u64,
    expiry: u64,
) -> issuer::Result<(Host, CellDecisionReceiptV1)> {
    let mut host = Host::new(expiry);
    let prepared = typed_ready(run, reader, input)?;
    typed_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = typed_host(authorizer, &host, generation)?;
    let mut control = host.control();
    typed_assign(&host, &mut control, &plan, generation)?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut time = 100;
    let receipt = caller.dispatch_prepared_typed_cell(run, CellSequenceTypedDispatchV1 {
        reader, context: &host.context, control: &mut control,
        attempt_file: attempt_file(&host)?, resources: NeuronHostResourceSampleV1::default(),
        prepared,
    }, || { let old = time; time += 7; old }).await?;
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    assert_eq!(receipt.cost.queue_age_micros, 7);
    assert!(!receipt.authority.grants_any());
    drop(caller);
    drop(control);
    assert_eq!(typed_metrics(&host, generation)?.completed_execution_count(), 1);
    Ok((host, receipt))
}

async fn execute_split(
    run: &mut TraceRun,
    reader: &CellSequenceTypedReaderV1<'_>,
    input: CellStepInputV1,
    expiry: u64,
) -> issuer::Result<(Host, CellDecisionReceiptV1)> {
    let mut host = Host::new(expiry);
    let prepared = typed_ready(run, reader, input)?;
    typed_context(&mut host, &prepared);
    let plan = reader.freeze_cell_plan(&prepared.feature_request(), &host.context)?;
    let (authorizer, listener) = issuer::endpoint(host.root.path()).await?;
    let mut caller = typed_host(authorizer, &host, 2)?;
    let mut control = host.control();
    typed_assign(&host, &mut control, &plan, 2)?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        Ok(serde_json::to_value(issuer::response(request)?)?)
    }));
    let mut time = 200;
    let receipt = caller.dispatch_prepared_split_cell(run, CellSequenceTypedDispatchV1 {
        reader, context: &host.context, control: &mut control,
        attempt_file: attempt_file(&host)?, resources: NeuronHostResourceSampleV1::default(),
        prepared,
    }, || { let old = time; time += 7; old }).await?;
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    assert_eq!(receipt.cost.queue_age_micros, 7);
    assert!(!receipt.authority.grants_any());
    drop(caller);
    drop(control);
    assert_eq!(typed_metrics(&host, 2)?.completed_execution_count(), 1);
    Ok((host, receipt))
}
