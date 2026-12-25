//! Test-only source/model/reservation/issuer/scorer selections. The numerical
//! Reader, ordinary control, Cell files and consumer are real; no deployment
//! or learned scorer qualification is asserted by these fixtures.
use super::*;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::neuron_microbatch::NeuronHostResourceSampleV1;
use codex_hepta_infer_worker_host::*;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::sync::OnceLock;

pub(super) type Owners = AgentdSequenceCellOwnersV1<
    FileAnchorWitnessStore,
    Box<dyn FnMut() -> u64 + Send>,
    support::Scorer,
>;

pub(super) fn runtime() -> SequenceReaderRuntimeV1 {
    static PROFILE: OnceLock<SequenceReaderRuntimeV1> = OnceLock::new();
    PROFILE
        .get_or_init(|| {
            let output = std::process::Command::new("sha256sum")
                .arg(format!("/proc/{}/exe", std::process::id()))
                .output()
                .expect("actual executable");
            assert!(output.status.success());
            let selected = String::from_utf8(output.stdout)
                .expect("digest")
                .split_whitespace()
                .next()
                .expect("hash")
                .parse::<Digest32>()
                .expect("selected hash");
            SequenceReaderRuntimeV1::bootstrap(selected).expect("independent executable selection")
        })
        .clone()
}

pub(super) struct ParameterMaterial {
    pub(super) head_bytes: Vec<u8>,
    pub(super) sequence: Arc<ImmutableFeatureSequenceV3>,
    pub(super) runtime: SequenceReaderRuntimeV1,
    pub(super) config: SequenceReaderHostConfigV1,
}

pub(super) fn parameter_material(
    expiry: u64,
    generation: Generation,
    cell_id: &StableId,
) -> ParameterMaterial {
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: id("subject"),
            purpose_id: id("reader"),
            scope_id: id("scope"),
            generation,
            authority_epoch: 1,
            encoder_digest: digest("encoder"),
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            normalizer_digest: digest("normalization"),
            quantization_digest: digest("q24"),
            source_frontier_digest: digest("source"),
            input_digest: digest("complete admitted source"),
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: digest("sequence-preprocess"),
        adapter_digest: digest("sequence-adapter"),
    };
    let bytes = serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.sequence-reader.head.v1", "cell_id":cell_id.as_str(),
        "encoder_digest":identity.base.encoder_digest.to_string(),
        "tokenizer_digest":identity.base.tokenizer_digest.to_string(),
        "normalizer_digest":identity.base.normalizer_digest.to_string(),
        "quantization_digest":identity.base.quantization_digest.to_string(),
        "preprocessing_digest":identity.preprocessing_digest.to_string(),
        "adapter_digest":identity.adapter_digest.to_string(), "modality":"text", "attention":"causal",
        "query_q24":[Q24,0], "key_q24":[0,Q24], "value_q24":[Q24,0], "local_q24":[0,Q24], "bias_q24":0
    })).expect("declared parameter fixture");
    let sequence = Arc::new(
        ImmutableFeatureSequenceV3::build(
            identity,
            expiry,
            2,
            2,
            Arc::from(vec![Q24, 0, 0, Q24]),
            Arc::from(vec![1, 1]),
            Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
        )
        .expect("immutable admitted-source fixture"),
    );
    ParameterMaterial {
        head_bytes: bytes,
        sequence,
        runtime: runtime(),
        config: SequenceReaderHostConfigV1 {
            model_id: id("reader-model"),
            maximum_attention_pairs: 3,
        },
    }
}

fn provider(expiry: u64) -> SequenceReaderProviderV1 {
    let material = parameter_material(expiry, generation(/*value*/ 7), &id("reader"));
    let mut file = tempfile::tempfile().expect("head");
    file.write_all(&material.head_bytes).expect("head bytes");
    let artifact = LoadedSequenceHeadV1::load(file, Digest32::of_bytes(&material.head_bytes))
        .expect("loaded head");
    SequenceReaderProviderV1::bind(
        artifact,
        material.sequence,
        material.runtime,
        material.config,
    )
    .expect("provider")
}

pub(super) fn open(path: &Path, name: &str) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .open(path.join(name))
        .expect("original independent open")
}

pub(super) fn metrics(
    path: &Path,
    context: &SequenceReaderPlanContextV1,
) -> NeuronMetricsGroupCommitWriterV1 {
    metrics_for_generation(path, context, generation(/*value*/ 7))
}

pub(super) fn metrics_for_generation(
    path: &Path,
    context: &SequenceReaderPlanContextV1,
    generation: Generation,
) -> NeuronMetricsGroupCommitWriterV1 {
    NeuronMetricsGroupCommitWriterV1::open(
        open(path, "metrics"),
        context.scope_digest,
        generation,
    )
    .expect("original metrics")
}

pub(super) fn owners(
    path: &Path,
    value: &Fixture,
    expiry: u64,
    previous: Option<&SequenceReaderPlanContextV1>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
) -> (Owners, SequenceReaderPlanContextV1) {
    let provider = provider(expiry);
    let definition = definition(value, &provider);
    owners_with_provider(path, value, expiry, previous, capture, provider, definition)
}

pub(super) fn definition(value: &Fixture, provider: &SequenceReaderProviderV1) -> CellDefinitionV1 {
    let readout = CellSequenceReadoutV1::new(5, 0).expect("scalar-axis profile");
    let reader = CellSequenceReaderV1::bind(provider, readout, digest("source")).expect("reader");
    let mut definition = support::definition(value);
    let runtime = reader.runtime();
    definition.native.model_digest = reader.head_digest();
    definition.runtime.model_id = runtime.model_id.clone();
    definition.runtime.model_manifest_digest = runtime.model_manifest_digest;
    definition.runtime.head_digest = reader.head_digest();
    definition.runtime.weights_digest = runtime.weights_digest;
    definition.runtime.tokenizer_digest = runtime.tokenizer_digest;
    definition.runtime.preprocessor_digest = runtime.preprocessor_digest;
    definition.runtime.quantization_digest = runtime.quantization_digest;
    definition.runtime.runtime_digest = runtime.runtime_digest;
    definition.runtime.device_digest = runtime.device_digest;
    definition.runtime.native_config_digest = definition.native.digest().expect("native identity");
    definition.runtime.input_feature_dimension = 4;
    definition.runtime.resource_envelope.p95_latency_micros = 1_000_000;
    definition.runtime.resource_envelope.p99_latency_micros = 2_000_000;
    definition.max_input_bytes = 8192;
    definition.max_queue_age_micros = 1_000_000;
    definition.max_resident_bytes = 16 * 1024 * 1024 * 1024;
    definition
}

pub(super) fn owners_with_provider(
    path: &Path,
    value: &Fixture,
    expiry: u64,
    previous: Option<&SequenceReaderPlanContextV1>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    provider: SequenceReaderProviderV1,
    definition: CellDefinitionV1,
) -> (Owners, SequenceReaderPlanContextV1) {
    let selected_generation = definition.runtime.generation;
    let readout = CellSequenceReadoutV1::new(5, 0).expect("scalar-axis profile");
    let reader =
        CellSequenceReaderV1::bind(&provider, readout.clone(), digest("source")).expect("reader");
    let scope = CellScopeV1 {
        agent_id: id("agent.product"),
        cell_id: definition.cell_id.clone(),
        run_id: value.request.run_id.clone(),
        principal_digest: value.inputs.objective_profile.principal_scope_digest,
    };
    let step = CellStepInputV1 {
        operation_id: canonical_agentd_cell_operation_id_v1(
            &neural_input(value),
            &scope,
            digest("source"),
        )
        .expect("operation"),
        scope: scope.clone(),
        source_frontier: digest("source"),
        objective_digest: value.request.snapshot.objective_digest(),
        ndu_snapshot_digest: value.inputs.neural_tick.ndu_digest,
        monotonic_micros: 10,
        deadline_micros: 1_000_000,
        observation: reader.observation_bytes(),
        candidates: definition
            .candidates
            .iter()
            .map(|row| CellCandidateMaskV1 {
                candidate_id: row.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let witness = FileAnchorWitnessStore::open(
        open(path, "witness"),
        JournalScope {
            scope_digest: scope.digest(),
            objective_digest: step.objective_digest,
        },
        selected_generation,
        64,
    )
    .expect("original witness");
    let run = CellPopulationRunV1::open(
        open(path, "journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope.clone(),
            definition: definition.clone(),
            source_frontier: step.source_frontier,
            writer_epoch: 1,
        }],
        64,
    )
    .expect("original population");
    let mut control =
        DurableInferenceControl::open(path.join("control"), 8).expect("original control");
    let context = if let Some(previous) = previous {
        previous.clone()
    } else {
        let CellDeferredPreparationV1::Ready(prepared) = run
            .prepare_deferred_step(&reader, step.clone(), 11)
            .expect("proposal only")
        else {
            panic!("fresh")
        };
        let request = prepared.feature_request();
        let context = SequenceReaderPlanContextV1 {
            request_id: request.request_id.clone(),
            worker_id: id("worker"),
            reservation_id: id("reservation"),
            deadline_unix_ms: expiry,
            scope_digest: scope.digest(),
            ndu_snapshot_digest: step.ndu_snapshot_digest,
        };
        let plan = reader.freeze_cell_plan(&request, &context).expect("plan");
        let now = wall_clock_ms().expect("wall clock");
        let submitted = control
            .submit(
                now,
                InferenceRequest {
                    request_id: context.request_id.to_string(),
                    principal_id: "subject".into(),
                    model_digest: plan.runtime().model_manifest_digest.to_string(),
                    payload_digest: neuron_feature_request_digest_v1(plan.request())
                        .expect("request")
                        .to_string(),
                    maximum_tokens: 1,
                    deadline_ms: expiry,
                    semantic_digest: plan.digest().to_string(),
                },
            )
            .expect("fixture ordinary admission");
        let reserved = control
            .reserve(
                now,
                context.request_id.as_str(),
                submitted.revision,
                Reservation {
                    reservation_id: context.reservation_id.to_string(),
                    quota_units: 1,
                    maximum_tokens: 1,
                    authority_epoch: 1,
                    valid_until_ms: expiry,
                },
            )
            .expect("fixture reservation");
        control
            .assign(
                context.request_id.as_str(),
                reserved.revision,
                Assignment {
                    worker_id: context.worker_id.to_string(),
                    worker_generation: selected_generation.get(),
                    assignment_digest: digest("fixture assignment").to_string(),
                },
            )
            .expect("fixture assignment");
        context
    };
    let authorizer =
        UnixFinalUseAuthorizer::from_config(issuer::config(path, path.join("feature.sock")))
            .expect("issuer verifier");
    let host = authorizer
        .into_sequence_reader_host(
            context.worker_id.clone(),
            selected_generation,
            scope.digest(),
            metrics_for_generation(path, &context, selected_generation),
        )
        .expect("original host");
    let attempt_file = open(path, "attempt");
    attempt_file.sync_all().expect("attempt sync");
    File::open(path)
        .expect("directory")
        .sync_all()
        .expect("directory sync");
    let owners = AgentdSequenceCellOwnersV1 {
        run,
        definition,
        provider,
        readout,
        host,
        control,
        context: context.clone(),
        attempt_file,
        resources: NeuronHostResourceSampleV1::default(),
        step,
        // Same explicit test epoch on every open; the adapter cannot reset it.
        clock_micros: Box::new(|| 11_u64) as Box<dyn FnMut() -> u64 + Send>,
        scorer: support::Scorer(capture, CanonicalRiskRuleV1::HighOnlySlowPath),
    };
    (owners, context)
}
