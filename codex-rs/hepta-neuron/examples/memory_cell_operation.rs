//! Real memory computation with atomic Cell state/representation receipts.
//! Qualification only. Raw diagnostic logits are outside this output contract.

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;
use std::error::Error;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::path::Path;
use std::time::Instant;

const Q24: i64 = 1 << 24;
const MAX_RECORDS: usize = 1_024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct OperationRequest {
    operation_id: String,
    request_id: String,
    partition_digest: String,
    features_q12: Vec<i16>,
    monotonic_micros: u64,
    deadline_micros: u64,
}

struct NumericEncoder;

struct QualificationWitness {
    store: FileAnchorWitnessStore,
    stop_before_sequence: Option<u64>,
}

impl AnchorWitnessStore for QualificationWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.store.current()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if self.stop_before_sequence == Some(next.sequence) {
            // The complete journal frame was synced before this callback.
            // Simulate process death before its independent witness ACK.
            std::process::exit(75);
        }
        self.store.compare_and_swap(expected, next)
    }
}

impl CellInputEncoderV1 for NumericEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let input: OperationRequest = serde_json::from_slice(request.observation)
            .map_err(|_| CellExecutionError::EncodingMismatch)?;
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: input
                .features_q12
                .iter()
                .map(|v| i64::from(*v) * 4_096)
                .collect(),
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    schema: String,
    model_id: String,
    generation: u64,
    weights_sha256: String,
    encoder_sha256: String,
    preprocessor_sha256: String,
    source_set_sha256: String,
    input_dimension: usize,
    hidden_width: usize,
    output_bits: usize,
}

fn read_bounded(path: &Path, limit: usize) -> Result<Vec<u8>, Box<dyn Error>> {
    let file = File::open(path)?;
    if !file.metadata()?.is_file() || file.metadata()?.len() > limit as u64 {
        return Err("input file exceeds qualification bounds".into());
    }
    let mut bytes = Vec::new();
    file.take((limit + 1) as u64).read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err("input file grew beyond qualification bounds".into());
    }
    Ok(bytes)
}

fn state_file(path: &Path, bootstrap: bool) -> Result<File, Box<dyn Error>> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(bootstrap)
        .open(path)?)
}

fn run() -> Result<(), Box<dyn Error>> {
    let args = std::env::args_os().collect::<Vec<_>>();
    if !(6..=7).contains(&args.len()) {
        return Err("usage: memory_cell_operation ARTIFACT MANIFEST REQUEST STATE bootstrap|execute|readback [none|after-infer|after-commit|before-witness]".into());
    }
    let mode = args[5].to_str().ok_or("mode is not UTF-8")?;
    if !["bootstrap", "execute", "readback"].contains(&mode) {
        return Err("invalid mode".into());
    }
    let fault = args.get(6).and_then(|v| v.to_str()).unwrap_or("none");
    if !["none", "after-infer", "after-commit", "before-witness"].contains(&fault)
        || (mode == "readback" && fault != "none")
    {
        return Err("invalid qualification fault".into());
    }
    let bootstrap = mode == "bootstrap";
    let bytes = read_bounded(Path::new(&args[1]), MAX_MEMORY_CELL_ARTIFACT_BYTES)?;
    let manifest_bytes = read_bounded(Path::new(&args[2]), /*limit*/ 32_768)?;
    let query_bytes = read_bounded(Path::new(&args[3]), /*limit*/ 32_768)?;
    let manifest: Manifest = serde_json::from_slice(&manifest_bytes)?;
    let request: OperationRequest = serde_json::from_slice(&query_bytes)?;
    let artifact = MemoryCellArtifactV1::from_bytes(&bytes)?;
    if manifest.schema != "hepta.memory.native-model.v1"
        || manifest.input_dimension != artifact.input_dimension()
        || manifest.hidden_width != artifact.hidden_width()
        || manifest.output_bits != artifact.output_bits()
        || manifest.weights_sha256.parse::<Digest32>()? != artifact.digest()
        || request.features_q12.len() != artifact.input_dimension()
        || request
            .features_q12
            .iter()
            .any(|v| !(-4096..=4096).contains(v))
    {
        return Err("artifact, manifest, or request differs from the numeric contract".into());
    }
    let _request_id = StableId::new(request.request_id.clone())?;

    let generation = Generation::new(manifest.generation)?;
    let encoder = manifest.encoder_sha256.parse::<Digest32>()?;
    let preprocessing = manifest.preprocessor_sha256.parse::<Digest32>()?;
    let source_set = manifest.source_set_sha256.parse::<Digest32>()?;
    let executable = read_bounded(&std::env::current_exe()?, /*limit*/ 256 << 20)?;
    let runtime_digest = Digest32::of_bytes(&executable);
    let device_profile = format!(
        "arch={};os={};parallelism={}",
        std::env::consts::ARCH,
        std::env::consts::OS,
        std::thread::available_parallelism()?.get()
    );
    let device_digest = Digest32::of_bytes(device_profile.as_bytes());
    let native = SparseConfig {
        model_digest: artifact.head_digest(),
        normalization_digest: preprocessing,
        generation,
        width: artifact.output_width(),
        top_k: 1,
        temporal_decay_q24: Q24 / 2,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q24,
        eligibility_decay_q24: Q24 / 2,
    };
    let inactive_calibration =
        Digest32::of_bytes(b"qualification.inactive-calibration.no-serving-admission");
    let config = NeuronRuntimeConfigV1 {
        config_id: StableId::new("memory.qualification.config")?,
        generation,
        model_id: StableId::new(manifest.model_id)?,
        model_manifest_digest: Digest32::of_bytes(&manifest_bytes),
        encoder_digest: encoder,
        head_digest: artifact.head_digest(),
        weights_digest: artifact.digest(),
        tokenizer_digest: Digest32::of_bytes(b"memory.numeric.no-tokenizer.v1"),
        preprocessor_digest: preprocessing,
        quantization_digest: Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
        runtime_digest,
        device_digest,
        normalization_digest: preprocessing,
        native_config_digest: native.digest()?,
        input_feature_dimension: artifact.input_dimension(),
        state_width: native.width,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: inactive_calibration,
            ood_artifact_digest: inactive_calibration,
            generation,
            valid_from_sequence: 1_025,
            expires_after_sequence: 1_026,
            zero_confidence_error_q24: 16 * Q24,
            maximum_in_domain_error_q24: 16 * Q24,
            minimum_confidence_ppm: 1_000_000,
            maximum_ood_ppm: 0,
            minimum_active_ppm: 0,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: 256,
            measured_ece_ppm: 0,
            maximum_ece_ppm: 0,
            measured_false_acceptance_ppm: 0,
            maximum_false_acceptance_ppm: 0,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 10_000_000,
            p99_latency_micros: 60_000_000,
            transient_allocation_bytes: 16 << 20,
            checkpoint_bytes: 16 << 20,
            write_amplification_ppm: 4_000_000,
        },
    };
    let definition = CellDefinitionV1 {
        cell_id: StableId::new("memory.qualification.cell")?,
        bundle_digest: Digest32::of_bytes(&manifest_bytes),
        state_schema_digest: Digest32::of_bytes(b"memory.qualification.cell-state.q24.v1"),
        runtime: config,
        native,
        candidates: vec![CellCandidateV1 {
            candidate_id: StableId::new("memory.qualification.abstain")?,
            activation_index: 0,
            kind: CellCandidateKindV1::Abstain,
        }],
        max_input_bytes: 32_768,
        max_queue_age_micros: 60_000_000,
        max_resident_bytes: 16 << 20,
    };
    let scope = CellScopeV1 {
        agent_id: StableId::new("memory.qualification.agent")?,
        cell_id: definition.cell_id.clone(),
        run_id: StableId::new("memory.qualification.run")?,
        principal_digest: request.partition_digest.parse()?,
    };
    let objective = Digest32::of_bytes(b"memory.qualification.cell-operation.v1");
    let directory = Path::new(&args[4]);
    if bootstrap {
        fs::create_dir(directory)?;
    }
    let witness_store = FileAnchorWitnessStore::open(
        state_file(&directory.join("witness.bin"), bootstrap)?,
        JournalScope {
            scope_digest: scope.digest(),
            objective_digest: objective,
        },
        generation,
        MAX_RECORDS,
    )?;
    let before = witness_store.current()?;
    let witness = QualificationWitness {
        store: witness_store,
        stop_before_sequence: (fault == "before-witness")
            .then_some(before.map_or(0, |a| a.sequence) + 3),
    };
    let mut owner = CellOwnerJournalV1::open(
        state_file(&directory.join("journal.bin"), bootstrap)?,
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope.clone(),
            definition: definition.clone(),
            source_frontier: source_set,
            writer_epoch: 1,
        }],
        MAX_RECORDS,
    )?;
    let input = CellStepInputV1 {
        operation_id: StableId::new(request.operation_id.clone())?,
        scope: scope.clone(),
        source_frontier: source_set,
        objective_digest: objective,
        ndu_snapshot_digest: source_set,
        monotonic_micros: request.monotonic_micros,
        deadline_micros: request.deadline_micros,
        observation: query_bytes.clone(),
        candidates: vec![CellCandidateMaskV1 {
            candidate_id: definition.candidates[0].candidate_id.clone(),
            allowed: true,
        }],
    };
    #[cfg(unix)]
    File::open(directory)?.sync_all()?;
    let semantic_request = canonical_cell_step_request_digest_v1(&definition, &input)?;
    let previous = match owner.lookup(&scope, &input.operation_id, semantic_request) {
        Ok(receipt) => receipt,
        Err(CellExecutionError::InferencePending) if mode == "readback" => None,
        Err(error) => return Err(error.into()),
    };
    if mode == "readback" && previous.is_none() {
        println!(
            "{}",
            json!({
                "schema":"hepta.memory.cell-operation.v1", "state":"UNKNOWN",
                "pending":owner.pending_inference(&scope)?.is_some(),
                "inference_executions_in_process":0, "original_model_cost":null,
                "serving_admission":false,
            })
        );
        return Ok(());
    }
    let started = Instant::now();
    let clock = || {
        request
            .monotonic_micros
            .saturating_add(u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX))
    };
    let (receipt, inference_executions) = if let Some(receipt) = previous {
        (receipt, 0)
    } else {
        let prepared = match enter_cell_step(&definition, &owner, &NumericEncoder, input, clock())?
        {
            CellStepEntryV1::Ready(prepared) => *prepared,
            CellStepEntryV1::Replayed(_) => {
                return Err("owner changed despite exclusive ownership".into());
            }
        };
        let mut model =
            MemoryCellModelPortV1::from_bytes(&bytes, &manifest_bytes, &definition.runtime)?;
        let inferred =
            qualify_cell_builtin_memory_with_clock(prepared, &mut owner, &mut model, clock)?;
        if fault == "after-infer" {
            std::process::exit(73);
        }
        let proposal = decide_cell(inferred, clock())?;
        let receipt = commit_cell_step(&mut owner, proposal, clock())?;
        if fault == "after-commit" {
            std::process::exit(74);
        }
        (receipt, 1)
    };
    if receipt.authority.grants_any() {
        return Err("qualification receipt granted authority".into());
    }
    let policy = receipt
        .policy
        .iter()
        .map(|entry| {
            json!({
                "candidate_id":entry.candidate_id.as_str(), "allowed":entry.allowed,
                "probability_ppm":entry.probability_ppm,
            })
        })
        .collect::<Vec<_>>();
    let cost = &receipt.cost;
    let snapshot = owner.snapshot(&scope)?;
    println!(
        "{}",
        json!({
            "schema":"hepta.memory.cell-operation.v1", "state":"completed",
            "process_id":std::process::id(),
            "driver_profile":if cfg!(feature="hia-native") {"hia-native"} else {"rust-reference"},
            "runtime_sha256":runtime_digest.to_string(),
            "numeric_profile_sha256":Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1).to_string(),
            "inference_executions_in_process":inference_executions,
            "current_sequence":snapshot.checkpoint.as_ref().map_or(0, |v| v.sequence()),
            "current_checkpoint":snapshot.checkpoint.as_ref().map_or(Digest32::ZERO, |v| v.digest()).to_string(),
            "serving_admission":false, "raw_diagnostic_logits_retained":false,
            "child_wall_elapsed_ns":null,
            "receipt":{
                "operation_id":receipt.operation_id.as_str(), "request_id":request.request_id,
                "operation_digest":receipt.operation_digest.to_string(),
                "semantic_request_digest":receipt.semantic_request_digest.to_string(),
                "partition_digest":request.partition_digest, "scope_digest":receipt.scope.digest().to_string(),
                "bundle_digest":receipt.bundle_digest.to_string(), "source_frontier":receipt.source_frontier.to_string(),
                "checkpoint_before":receipt.checkpoint_before.to_string(), "checkpoint_after":receipt.checkpoint_after.to_string(),
                "model_output_digest":receipt.model_output_digest.to_string(),
                "representation":{"drive_q24":receipt.representation.drive_q24,
                                  "prediction_q24":receipt.representation.prediction_q24},
                "policy":policy, "selected_candidate":receipt.selected_candidate.as_str(),
                "confidence_ppm":receipt.confidence_ppm, "ood_ppm":receipt.ood_ppm,
                "deadline_exceeded":receipt.deadline_exceeded, "authority_granted":false,
                "cost":{
                    "model_latency_micros":cost.model_latency_micros, "queue_age_micros":cost.queue_age_micros,
                    "resident_bytes":cost.resident_bytes, "transient_allocation_bytes":cost.transient_allocation_bytes,
                    "checkpoint_bytes":cost.checkpoint_bytes, "consumed_input_bytes":cost.consumed_input_bytes,
                    "truncated_input_bytes":cost.truncated_input_bytes,
                    "scope":"original model invocation and host admission wait; excludes journal commit, process startup and readback",
                },
            },
        })
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("memory_cell_operation rejected: {error}");
        std::process::exit(1);
    }
}
