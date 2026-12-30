//! Actual feature owner execution with a frozen, failed calibration profile.
//! This test must observe native rejection. It never replaces measured values
//! by fixture constants to obtain an admitted neuron or activate the daemon.

use anyhow::Context;
use anyhow::Result;

use std::collections::BTreeSet;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;

use codex_hepta_infer_core::GenerationModelPinsV1;
use codex_hepta_infer_core::GenerationRequestV1;
use codex_hepta_infer_core::GenerationStateV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::durable_control::TerminalObservation;
use codex_hepta_infer_core::generation_json_digest;
use codex_hepta_infer_core::microbatch::MicrobatchKeyV1;
use codex_hepta_infer_core::microbatch::MicrobatchLimitsV1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_infer_worker_host::batched_neuron::AuthenticatedNeuronMicrobatchWorkerV1;
use codex_hepta_infer_worker_host::batched_neuron::neuron_batch_final_use_binding_v1;
use codex_hepta_infer_worker_host::generation_driver::GenerationDriver;
use codex_hepta_infer_worker_host::generation_driver::GenerationRegistrationV1;
use codex_hepta_infer_worker_host::generation_driver::neuron::GenerationNeuronBindingV1;
use codex_hepta_infer_worker_host::generation_driver::neuron::generation_neuron_head_digest;
use codex_hepta_infer_worker_host::generation_driver::neuron::generation_projection_digest;
use codex_hepta_infer_worker_host::generation_driver::neuron::project_generation_state;
use codex_hepta_infer_worker_host::model_worker::InferenceWorker;
use codex_hepta_infer_worker_host::model_worker::ModelManifest;
use codex_hepta_infer_worker_host::model_worker::NeuronFeatureRequest;
use codex_hepta_infer_worker_host::model_worker::ResourceGrant;
use codex_hepta_infer_worker_host::model_worker::WorkerRequest;
use codex_hepta_infer_worker_host::model_worker::canonical_neuron_feature_payload_digest;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde_json::Value;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Fixture {
    repository: PathBuf,
    python: PathBuf,
    artifact_root: PathBuf,
    checkpoint_name: String,
    model_id: String,
    pins: GenerationModelPinsV1,
    request: GenerationRequestV1,
    previous_state: GenerationStateV1,
    expected_drive_q24: Vec<i64>,
    expected_prediction_q24: Vec<i64>,
    expected_png_sha256: String,
    expected_text_sha256: String,
    calibration_directory: PathBuf,
    specification_sha256: String,
    calibration_summary_sha256: String,
    calibration_rows_sha256: String,
}

fn digest(value: &str) -> Result<Digest32> {
    Digest32::from_str(value).context("digest")
}
fn id(value: &str) -> Result<StableId> {
    StableId::new(value).context("identity")
}
fn u32_field(value: &Value, key: &str) -> Result<u32> {
    u32::try_from(value[key].as_u64().context("measured unsigned integer")?).context("u32")
}

struct OwnerPort {
    control: DurableInferenceControl,
    worker: AuthenticatedNeuronMicrobatchWorkerV1<GenerationDriver>,
    worker_id: String,
    key: MicrobatchKeyV1,
    signed: SignedFinalUseGrant,
    expected: NeuronFeatureRequestV1,
    prepared: NeuronFeatureRequest,
    manifest: ModelManifest,
    cached: Option<NeuronFeatureReceiptV1>,
}

impl NeuronInferenceControlPort for OwnerPort {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if request != &self.expected {
            return Err(NeuronModelError::Rejected);
        }
        if let Some(receipt) = &self.cached {
            return Ok(receipt.clone());
        }
        let auth = &self.prepared.authorization;
        let submitted = self
            .control
            .submit(
                /*now_ms*/ 100,
                InferenceRequest {
                    request_id: auth.request_id.clone(),
                    principal_id: "qualification.host".into(),
                    model_digest: auth.model_digest.clone(),
                    payload_digest: auth.payload_digest.clone(),
                    maximum_tokens: 8,
                    deadline_ms: auth.deadline_ms,
                    semantic_digest: request.input_digest.to_string(),
                },
            )
            .map_err(|_| NeuronModelError::Rejected)?;
        let reservation = Reservation {
            reservation_id: auth.reservation_id.clone(),
            quota_units: 65_000_000_000,
            maximum_tokens: 8,
            authority_epoch: 1,
            valid_until_ms: 90_000,
        };
        assert!(
            self.control
                .reserve(
                    /*now_ms*/ 100,
                    &auth.request_id,
                    submitted.revision + 1,
                    reservation.clone()
                )
                .is_err()
        );
        let reserved = self
            .control
            .reserve(
                /*now_ms*/ 100,
                &auth.request_id,
                submitted.revision,
                reservation,
            )
            .map_err(|_| NeuronModelError::Rejected)?;
        let assigned = self
            .control
            .assign(
                &auth.request_id,
                reserved.revision,
                Assignment {
                    worker_id: self.worker_id.clone(),
                    worker_generation: 1,
                    assignment_digest: Digest32::of_bytes(b"explicit-test-feature-assignment")
                        .to_string(),
                },
            )
            .map_err(|_| NeuronModelError::Rejected)?;
        let record = self
            .control
            .get(&auth.request_id)
            .ok_or(NeuronModelError::Rejected)?;
        assert_eq!(record.request.payload_digest, auth.payload_digest);
        assert_eq!(
            record
                .reservation
                .as_ref()
                .ok_or(NeuronModelError::Rejected)?
                .reservation_id,
            auth.reservation_id
        );
        self.worker
            .enqueue(
                /*now_ms*/ 100,
                self.manifest.model_id.clone(),
                self.prepared.clone(),
                self.key.clone(),
                self.signed.clone(),
            )
            .map_err(|_| NeuronModelError::Rejected)?;
        let polled = self
            .worker
            .poll_and_execute(/*now_ms*/ 100)
            .map_err(|_| NeuronModelError::Rejected)?;
        assert!(polled.expired.is_empty());
        assert_eq!(polled.pending, 0);
        assert_eq!(polled.outcomes.len(), 1);
        let outcome = polled
            .outcomes
            .into_iter()
            .next()
            .ok_or(NeuronModelError::Rejected)?;
        assert_eq!(outcome.request_id, request.request_id);
        let receipt = outcome.result.map_err(|_| NeuronModelError::Rejected)?;
        verify_neuron_feature_receipt_v1(request, &receipt)
            .map_err(|_| NeuronModelError::Rejected)?;
        let status = match receipt.status {
            NeuronFeatureTerminalStatusV1::Succeeded => RequestState::Completed,
            NeuronFeatureTerminalStatusV1::Failed => RequestState::Failed,
            NeuronFeatureTerminalStatusV1::Cancelled => RequestState::Cancelled,
            NeuronFeatureTerminalStatusV1::Indeterminate => RequestState::Indeterminate,
        };
        let observation = TerminalObservation {
            request_id: auth.request_id.clone(),
            reservation_id: auth.reservation_id.clone(),
            worker_id: self.worker_id.clone(),
            worker_generation: 1,
            model_digest: auth.model_digest.clone(),
            payload_digest: auth.payload_digest.clone(),
            terminal_observed: status != RequestState::Indeterminate,
            terminal_status: if status == RequestState::Indeterminate {
                None
            } else {
                Some(status)
            },
            output_digest: if status == RequestState::Completed {
                Some(receipt.output_digest.to_string())
            } else {
                None
            },
            consumed_tokens: if status == RequestState::Completed {
                8
            } else {
                0
            },
            usage_units: receipt.latency_micros.saturating_mul(1000),
        };
        let settled = self
            .control
            .settle(
                &auth.request_id,
                assigned.revision,
                receipt.receipt_digest.to_string(),
                observation.clone(),
            )
            .map_err(|_| NeuronModelError::Rejected)?;
        assert!(
            self.control
                .settle(
                    &auth.request_id,
                    settled.revision,
                    receipt.receipt_digest.to_string(),
                    observation
                )
                .map_err(|_| NeuronModelError::Rejected)?
                .idempotent
        );
        self.cached = Some(receipt.clone());
        Ok(receipt)
    }
}

fn writable(path: &Path) -> Result<std::fs::File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)
        .context("new owner file")
}

#[test]
#[ignore = "requires the preserved completed full-002 calibration and registered CPU Python fixture"]
fn actual_generation_feature_owner_preserves_calibration_rejection() -> Result<()> {
    let fixture_path = PathBuf::from(
        std::env::var_os("HEPTA_NEURON_CALIBRATION_FIXTURE")
            .context("prepared native-fixture.json")?,
    );
    let fixture_bytes = std::fs::read(&fixture_path).context("fixture")?;
    let expected_fixture = std::env::var("HEPTA_NEURON_CALIBRATION_FIXTURE_SHA256")
        .context("independently recorded fixture byte pin")?;
    assert_eq!(
        Digest32::of_bytes(&fixture_bytes).to_string(),
        expected_fixture
    );
    let fixture: Fixture = serde_json::from_slice(&fixture_bytes).context("fixture JSON")?;
    let report_bytes = std::fs::read(fixture.calibration_directory.join("summary.json"))
        .context("measured calibration")?;
    assert_eq!(
        Digest32::of_bytes(&report_bytes).to_string(),
        fixture.calibration_summary_sha256
    );
    let report: Value = serde_json::from_slice(&report_bytes).context("calibration JSON")?;
    assert_eq!(
        report["registration"]["checkpoint"]
            .as_str()
            .context("calibrated model")?,
        fixture.pins.checkpoint_sha256
    );
    assert_eq!(
        report["specification_sha256"]
            .as_str()
            .context("calibrated profile")?,
        fixture.specification_sha256
    );
    let rows = std::fs::read(fixture.calibration_directory.join("rows.jsonl"))
        .context("independent raw rows")?;
    assert_eq!(
        Digest32::of_bytes(&rows).to_string(),
        fixture.calibration_rows_sha256
    );
    let selected = std::str::from_utf8(&rows)
        .context("UTF-8 rows")?
        .lines()
        .map(serde_json::from_str::<Value>)
        .collect::<std::result::Result<Vec<_>, _>>()?
        .into_iter()
        .filter(|row| row["pair_index"] == 704)
        .collect::<Vec<_>>();
    assert_eq!(selected.len(), 1);
    let selected = &selected[0];
    assert_eq!(
        serde_json::from_value::<GenerationRequestV1>(selected["generation_request"].clone())
            .context("recorded request")?,
        fixture.request
    );
    assert_eq!(
        serde_json::from_value::<GenerationStateV1>(selected["previous_state"].clone())
            .context("recorded predecessor")?,
        fixture.previous_state
    );
    assert_eq!(
        selected["drive_q24"],
        serde_json::to_value(&fixture.expected_drive_q24).context("drive JSON")?
    );
    assert_eq!(
        selected["prediction_q24"],
        serde_json::to_value(&fixture.expected_prediction_q24).context("prediction JSON")?
    );
    assert_eq!(
        selected["output_hashes"]["image"]
            .as_str()
            .context("recorded PNG")?,
        fixture.expected_png_sha256
    );
    assert_eq!(
        selected["output_hashes"]["text"]
            .as_str()
            .context("recorded text")?,
        fixture.expected_text_sha256
    );
    let spec_bytes = std::fs::read(fixture.calibration_directory.join("specification.json"))
        .context("frozen specification")?;
    assert_eq!(
        Digest32::of_bytes(&spec_bytes).to_string(),
        fixture.specification_sha256
    );
    assert_eq!(
        fixture.specification_sha256,
        "7472ac00a31a032d164101eb9e691622bdf3b52d5400b9f4ca525a32396c3e49"
    );
    let specification: Value = serde_json::from_slice(&spec_bytes).context("specification JSON")?;
    assert_eq!(report["point_gates_passed"], false);
    assert_eq!(
        report["projection_sha256"].as_str().context("projection")?,
        generation_projection_digest().to_string()
    );
    let output = tempfile::Builder::new()
        .prefix("native-owner-")
        .tempdir_in(&fixture.calibration_directory)
        .context("evidence directory")?
        .keep();
    let raw_digest = generation_json_digest(&fixture.request).context("generation request")?;
    let previous = project_generation_state(&fixture.previous_state)
        .context("complete predecessor projection")?;
    assert_eq!(previous, fixture.expected_prediction_q24);
    let tick = NeuronTickInputV1 {
        tick_id: id(&format!("ndu-neuron:{raw_digest}"))?,
        subject_id: id("validation-pair:704")?,
        logical_sequence: 1,
        monotonic_time_micros: 100_000,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(&previous),
        feature_vector_q24: previous.clone(),
        objective_digest: digest(&fixture.specification_sha256)?,
        // This isolated feature/admission test has no NDU valuation owner.
        // Keep its explicit test context distinct from the model checkpoint.
        ndu_snapshot_digest: Digest32::of_bytes(
            b"test-context:no-NDU-valuation-owner;validation-pair704;persistence-calibration",
        ),
        body_generation: None,
        modulator_digest: None,
    };
    let driver = GenerationDriver::new(
        GenerationRegistrationV1 {
            repository: fixture.repository,
            python: fixture.python,
            artifact_root: fixture.artifact_root,
            checkpoint_name: fixture.checkpoint_name,
            model_id: fixture.model_id.clone(),
            pins: fixture.pins.clone(),
            timeout: Duration::from_secs(/*secs*/ 60),
        },
        vec![fixture.request.clone()],
    )
    .context("registered backend")?;
    let manifest = driver.manifest().context("actual model manifest")?;
    let mut prepared = NeuronFeatureRequest {
        authorization: WorkerRequest {
            request_id: tick.tick_id.as_str().into(),
            reservation_id: "neuron-test-reservation".into(),
            model_digest: manifest.model_digest.clone(),
            payload_digest: String::new(),
            maximum_tokens: 8,
            deadline_ms: 90_000,
            lease_payload_digest: String::new(),
            reservation_model_digest: manifest.model_digest.clone(),
            reservation_maximum_tokens: 8,
            cancelled: false,
        },
        encoder_digest: fixture.pins.source_sha256.clone(),
        head_digest: generation_neuron_head_digest().to_string(),
        weights_digest: fixture.pins.parameters_sha256.clone(),
        input_digest: tick
            .semantic_digest()
            .context("complete tick identity")?
            .to_string(),
        feature_vector_q24: previous.clone(),
        expected_output_width: 96,
    };
    let payload = canonical_neuron_feature_payload_digest(&prepared);
    prepared.authorization.payload_digest = payload.clone();
    prepared.authorization.lease_payload_digest = payload.clone();
    let driver = driver
        .with_neuron_bindings(vec![GenerationNeuronBindingV1 {
            request: prepared.clone(),
            generation_request_sha256: raw_digest.clone(),
            previous_state: fixture.previous_state.clone(),
        }])
        .context("immutable raw request/predecessor binding")?;
    let process_evidence = driver.evidence();
    let feature_evidence = driver.neuron_evidence();
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "neuron-test-worker".into(),
        /*generation*/ 1,
        ResourceGrant {
            grant_id: "explicit-test-grant".into(),
            authority_epoch: 1,
            generation: 1,
            expires_at_ms: 100_000,
            revoked: false,
            maximum_models: 1,
            maximum_active_requests: 1,
            maximum_memory_bytes: 2 * 1024 * 1024 * 1024,
            semantic_digest: Digest32::of_bytes(b"test-authority-only").to_string(),
        },
        driver,
    )
    .context("worker")?;
    worker
        .load_model(/*now_ms*/ 100, manifest.clone())
        .context("load")?;
    let worker_id = worker.worker_id().to_owned();
    let key = MicrobatchKeyV1 {
        scope_id: id("qualification.host")?,
        model_digest: digest(&manifest.model_digest)?,
        generation: Generation::new(/*value*/ 1).context("feature generation")?,
        route_fence: 1,
        authority_epoch: 1,
    };
    let binding = neuron_batch_final_use_binding_v1(&worker_id, &key, &prepared)
        .map_err(|error| anyhow::anyhow!("exact qualification final-use binding: {error:?}"))?;
    // This isolated qualification issuer is not a production trust composition.
    // Execute through the existing signature/nonce owner; never expose the raw
    // managed worker entry just to make this integration fixture callable.
    let signer = SigningKey::from_bytes(/*secret_key*/ &[73; 32]);
    let now = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .context("qualification final-use clock")?
            .as_millis(),
    )
    .context("qualification final-use clock range")?;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "qualification.feature-owner".into(),
        authority_epoch: 1,
        grant_id: "qualification.feature-grant".into(),
        nonce: [73; 32],
        binding,
        not_before_unix_ms: now.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: now
            .checked_add(/*rhs*/ 90_000)
            .context("qualification grant expiry")?,
    };
    let signature = signer
        .sign(
            &grant
                .signing_bytes()
                .context("qualification signing input")?,
        )
        .to_bytes()
        .to_vec();
    let signed = SignedFinalUseGrant { grant, signature };
    let authority_directory = output.join("final-use");
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        std::fs::DirBuilder::new()
            .mode(/*mode*/ 0o700)
            .create(&authority_directory)
            .context("private qualification final-use directory")?;
    }
    // On Windows the existing owner creates its private leaf at this absent path.
    let authority = FinalUseAuthority::open_state_dir(
        &authority_directory,
        signed.grant.signer_id.clone(),
        signer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .context("qualification final-use nonce owner")?;
    let worker = AuthenticatedNeuronMicrobatchWorkerV1::new(
        worker,
        authority,
        MicrobatchLimitsV1 {
            max_pending: 1,
            max_batch_size: 1,
            max_lanes_per_poll: 1,
            max_wait_ms: 1,
        },
    )
    .map_err(|error| anyhow::anyhow!("qualification feature owner: {error:?}"))?;
    let generation = Generation::new(/*value*/ 1).context("generation")?;
    let expected = NeuronFeatureRequestV1 {
        request_id: tick.tick_id.clone(),
        generation,
        model_id: id(&fixture.model_id)?,
        encoder_digest: digest(&prepared.encoder_digest)?,
        head_digest: digest(&prepared.head_digest)?,
        weights_digest: digest(&prepared.weights_digest)?,
        input_digest: digest(&prepared.input_digest)?,
        feature_vector_q24: previous,
        expected_output_width: 96,
    };
    let model_request = NeuronModelRequestV1 {
        request_id: expected.request_id.clone(),
        config_id: id("ndu-neuron-persistence-pilot")?,
        generation,
        model_id: expected.model_id.clone(),
        encoder_digest: expected.encoder_digest,
        head_digest: expected.head_digest,
        weights_digest: expected.weights_digest,
        input_digest: expected.input_digest,
        feature_vector_q24: expected.feature_vector_q24.clone(),
        expected_output_width: 96,
    };
    let mut port = OwnerPort {
        control: DurableInferenceControl::open(
            output.join("inference.journal"),
            /*capacity*/ 8,
        )
        .context("inference owner")?,
        worker,
        worker_id,
        key,
        signed,
        expected: expected.clone(),
        prepared,
        manifest: manifest.clone(),
        cached: None,
    };
    let observed = InferenceControlModelPort::new(&mut port)
        .execute(&model_request)
        .context("real owner feature execution")?;
    assert_eq!(observed.drive_q24, fixture.expected_drive_q24);
    assert_eq!(observed.prediction_q24, fixture.expected_prediction_q24);
    let receipt = port.cached.clone().context("actual typed receipt")?;
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        port.execute_feature(&expected).context("exact retry")?,
        receipt
    );
    let mut changed = expected.clone();
    changed.input_digest = Digest32::of_bytes(b"changed tick context");
    assert_eq!(
        port.execute_feature(&changed),
        Err(NeuronModelError::Rejected)
    );
    let process = process_evidence
        .get(&raw_digest)
        .context("actual child evidence")?;
    let executed = process.execution.as_ref().context("actual model output")?;
    executed
        .verify(&fixture.request)
        .context("raw generation contract")?;
    assert_eq!(executed.png_sha256, fixture.expected_png_sha256);
    assert_eq!(executed.text_sha256, fixture.expected_text_sha256);
    assert_eq!(executed.states[0], fixture.previous_state);
    std::fs::write(
        output.join("process.json"),
        serde_json::to_vec_pretty(&process).context("process JSON")?,
    )
    .context("retain process")?;
    std::fs::write(
        output.join("feature.json"),
        serde_json::to_vec_pretty(&feature_evidence.get(&payload).context("feature evidence")?)
            .context("feature JSON")?,
    )
    .context("retain feature")?;
    std::fs::write(
        output.join("typed-feature-receipt.txt"),
        format!("{receipt:#?}\n"),
    )
    .context("retain complete typed receipt")?;
    let native = SparseConfig {
        model_digest: expected.head_digest,
        normalization_digest: generation_projection_digest(),
        generation,
        width: 96,
        top_k: 12,
        temporal_decay_q24: 8_388_608,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 8_388_608,
        target_activity_q24: 2_097_152,
        threshold_rate_q24: 262_144,
        threshold_min_q24: -16_777_216,
        threshold_max_q24: 16_777_216,
        eligibility_decay_q24: 12_582_912,
    };
    let calibration = &specification["calibration"];
    let config = NeuronRuntimeConfigV1 {
        config_id: model_request.config_id,
        generation,
        model_id: expected.model_id,
        model_manifest_digest: digest(&manifest.model_digest)?,
        encoder_digest: expected.encoder_digest,
        head_digest: expected.head_digest,
        weights_digest: expected.weights_digest,
        tokenizer_digest: digest(&manifest.tokenizer_digest)?,
        preprocessor_digest: digest(&manifest.preprocessor_digest)?,
        quantization_digest: digest(&manifest.quantization_digest)?,
        runtime_digest: digest(&manifest.runtime_digest)?,
        device_digest: digest(&manifest.device_digest)?,
        normalization_digest: generation_projection_digest(),
        native_config_digest: native.digest().context("native config")?,
        input_feature_dimension: 96,
        state_width: 96,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest(&fixture.calibration_summary_sha256)?,
            ood_artifact_digest: digest(
                report["row_set_sha256"]
                    .as_str()
                    .context("raw cohort identity")?,
            )?,
            generation,
            valid_from_sequence: 1,
            expires_after_sequence: 128,
            zero_confidence_error_q24: calibration["zero_confidence_error_q24"]
                .as_i64()
                .context("scale")?,
            maximum_in_domain_error_q24: calibration["maximum_in_domain_error_q24"]
                .as_i64()
                .context("scale")?,
            minimum_confidence_ppm: u32_field(calibration, "minimum_confidence_ppm")?,
            maximum_ood_ppm: u32_field(calibration, "maximum_ood_ppm")?,
            minimum_active_ppm: 105_000,
            maximum_active_ppm: 145_000,
            maximum_projection_count: 0,
            measured_ece_ppm: u32_field(&report, "native_measured_ece_ppm")?,
            maximum_ece_ppm: u32_field(calibration, "maximum_ece_ppm")?,
            measured_false_acceptance_ppm: u32_field(
                &report,
                "native_measured_false_acceptance_ppm",
            )?,
            maximum_false_acceptance_ppm: u32_field(calibration, "maximum_false_acceptance_ppm")?,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 3000,
            p99_latency_micros: 8000,
            transient_allocation_bytes: 524_288,
            checkpoint_bytes: 1_048_576,
            write_amplification_ppm: 4_000_000,
        },
    };
    let scope = JournalScope {
        scope_digest: Digest32::of_bytes(b"local-neuron-pilot-scope"),
        objective_digest: tick.objective_digest,
    };
    let witness = FileAnchorWitnessStore::open(
        writable(&output.join("witness.journal"))?,
        scope,
        generation,
        /*max_records*/ 8,
    )
    .context("separate witness owner")?;
    let admission = NeuronRuntime::bootstrap(
        writable(&output.join("neuron.journal"))?,
        native,
        scope,
        /*max_records*/ 8,
        config,
        witness,
    );
    assert!(matches!(
        admission,
        Err(NeuronRuntimeError::InvalidCalibration)
    ));
    assert_eq!(
        std::fs::metadata(output.join("neuron.journal"))
            .context("journal metadata")?
            .len(),
        0
    );
    let binary = std::fs::read(std::env::current_exe().context("test executable")?)
        .context("test binary bytes")?;
    std::fs::write(output.join("admission.json"), serde_json::to_vec_pretty(&serde_json::json!({
        "schema": "hepta.ndu-v6.neuron-admission-observation.v1", "status": "rejected", "native_error": "InvalidCalibration",
        "measured_ece_ppm": report["native_measured_ece_ppm"], "measured_false_acceptance_ppm": report["native_measured_false_acceptance_ppm"],
        "specification_sha256": fixture.specification_sha256, "calibration_summary_sha256": fixture.calibration_summary_sha256,
        "actual_inference_owner_terminal": "Completed", "model_executed": true, "neuron_checkpoint_committed": false,
        "daemon_activated": false, "authority": "deny_all", "test_binary_sha256": Digest32::of_bytes(&binary).to_string()
    })).context("admission JSON")?).context("retain rejection")?;
    Ok(())
}
