//! Original observed-meter regressions through the current signed owners.
//! The deterministic Driver supplies fixture observations, not a production
//! model or authenticated physical meter. No observation settles quota.

use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_neuron::NeuronModelRequestV1;
use pretty_assertions::assert_eq;

use super::*;
use crate::neuron_worker_control::WorkerNeuronControlPort;

const Q: i64 = 1 << 24;

enum FixtureOutput {
    Succeeded,
    Indeterminate,
    WrongHead,
}

struct FixtureDriver {
    calls: Arc<AtomicUsize>,
    output: FixtureOutput,
    consumed_tokens: u32,
}

impl ModelDriver for FixtureDriver {
    fn load(&mut self, _manifest: &ModelManifest) -> Result<DriverModelHandle, WorkerError> {
        Ok(DriverModelHandle {
            opaque_id: "actual-loaded-fixture-model".to_owned(),
            observed_memory_bytes: 4_096,
        })
    }

    fn run(
        &mut self,
        _handle: &DriverModelHandle,
        _request: &WorkerRequest,
    ) -> Result<DriverRunObservation, WorkerError> {
        Err(WorkerError::DriverFailure(
            "ordinary output disabled".to_owned(),
        ))
    }

    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), WorkerError> {
        Ok(())
    }
}

impl NeuronFeatureDriver for FixtureDriver {
    fn run_neuron_features(
        &mut self,
        _handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, WorkerError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        let successful = !matches!(self.output, FixtureOutput::Indeterminate);
        Ok(DriverNeuronFeatureObservation {
            terminal_observed: successful,
            succeeded: successful,
            encoder_digest: request.encoder_digest.clone(),
            head_digest: if matches!(self.output, FixtureOutput::WrongHead) {
                fixture_digest(/*value*/ 0xff).to_string()
            } else {
                request.head_digest.clone()
            },
            drive_q24: if successful {
                vec![Q; request.expected_output_width]
            } else {
                Vec::new()
            },
            prediction_q24: if successful {
                vec![0; request.expected_output_width]
            } else {
                Vec::new()
            },
            observed_memory_bytes: 4_096,
            transient_allocation_bytes: 2_048,
            queue_age_micros: 7,
            latency_micros: 20,
        })
    }
}

impl MeteredNeuronFeatureDriver for FixtureDriver {
    fn run_neuron_features_metered(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverMeteredNeuronFeatureObservation, WorkerError> {
        let feature = self.run_neuron_features(handle, request)?;
        Ok(DriverMeteredNeuronFeatureObservation {
            feature,
            consumed_tokens: self.consumed_tokens,
        })
    }
}

fn fixture_digest(value: u8) -> Digest32 {
    Digest32::from_array([value; 32])
}

struct MeterFixture {
    owner: DurableInferenceControl,
    worker: InferenceWorker<FixtureDriver>,
    ndu: NduAuthenticatedOwnerV1,
    projection: NduCurrentProjectionV1,
    authority: FinalUseAuthority,
    signer: SigningKey,
    request: NeuronFeatureRequestV1,
    // Keep both private namespaces alive until their owners have been dropped.
    _root: tempfile::TempDir,
    _ndu_root: tempfile::TempDir,
}

impl MeterFixture {
    fn new(
        calls: Arc<AtomicUsize>,
        output: FixtureOutput,
        consumed_tokens: u32,
    ) -> FixtureResult<Self> {
        let root = tempfile::tempdir()?;
        let signer = SigningKey::from_bytes(&[51; 32]);
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            &root.path().join("authority"),
            "feature.fixture.issuer".into(),
            signer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 7,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            Arc::new(FixedClock),
        )?;
        let ndu_root = private_ndu_directory()?;
        let (ndu, projection) = current_ndu(ndu_root.path(), &authority, &signer)?;
        let mut worker = InferenceWorker::new(
            NOW,
            "worker.1".into(),
            /*generation*/ 3,
            ResourceGrant {
                grant_id: "grant.1".into(),
                authority_epoch: 7,
                generation: 3,
                expires_at_ms: 10_000,
                revoked: false,
                maximum_models: 2,
                maximum_active_requests: 4,
                maximum_memory_bytes: 8_192,
                semantic_digest: fixture_digest(/*value*/ 0x11).to_string(),
            },
            FixtureDriver {
                calls,
                output,
                consumed_tokens,
            },
        )?;
        let request = NeuronFeatureRequestV1 {
            request_id: id("tick.1")?,
            generation: Generation::new(/*value*/ 3)?,
            model_id: id("model.1")?,
            encoder_digest: fixture_digest(/*value*/ 0xaa),
            head_digest: fixture_digest(/*value*/ 0xbb),
            weights_digest: fixture_digest(/*value*/ 0x33),
            input_digest: fixture_digest(/*value*/ 0xcc),
            feature_vector_q24: vec![Q / 4, -(Q / 8)],
            expected_output_width: 5,
        };
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(),
            model_manifest_digest: fixture_digest(/*value*/ 0x22),
            weights_digest: request.weights_digest,
            tokenizer_digest: fixture_digest(/*value*/ 0x44),
            preprocessor_digest: fixture_digest(/*value*/ 0x55),
            quantization_digest: fixture_digest(/*value*/ 0x66),
            runtime_digest: fixture_digest(/*value*/ 0x77),
            device_digest: fixture_digest(/*value*/ 0x88),
        };
        worker.load_model(
            NOW,
            ModelManifest {
                model_id: request.model_id.to_string(),
                model_digest: runtime.model_manifest_digest.to_string(),
                weights_digest: runtime.weights_digest.to_string(),
                tokenizer_digest: runtime.tokenizer_digest.to_string(),
                preprocessor_digest: runtime.preprocessor_digest.to_string(),
                quantization_digest: runtime.quantization_digest.to_string(),
                runtime_digest: runtime.runtime_digest.to_string(),
                device_digest: runtime.device_digest.to_string(),
                maximum_tokens: 128,
            },
        )?;
        let binding = NeuronFeatureBindingV1::new(
            &request,
            &runtime,
            NeuronFeatureOwnerContextV1 {
                reservation_id: "reservation.1".into(),
                principal_id: ndu.context().principal_id.to_string(),
                owner_revision: 4,
                worker_id: worker.worker_id().into(),
                worker_generation: 3,
                scope_digest: ndu.context().principal_scope_digest.to_string(),
                ndu_snapshot_digest: projection.digest().to_string(),
                authority_epoch: 7,
                maximum_tokens: 64,
                quota_units: 10,
                deadline_ms: 3_000,
                reservation_valid_until_ms: 3_500,
            },
        )?;
        let mut owner =
            DurableInferenceControl::open(root.path().join("control.wal"), /*capacity*/ 8)?;
        owner.reserve_neuron_feature(NOW, binding)?;
        Ok(Self {
            owner,
            worker,
            ndu,
            projection,
            authority,
            signer,
            request,
            _root: root,
            _ndu_root: ndu_root,
        })
    }

    fn port(&mut self) -> FixtureResult<WorkerNeuronControlPort<'_, FixtureDriver>> {
        let assignment = CurrentNeuronFeatureAssignmentV1::read(
            &self.owner,
            &self.worker,
            &self.ndu,
            &self.projection,
            &self.authority,
            self.request.request_id.as_str(),
        )?;
        let grant = signed(
            &self.signer,
            assignment.final_use_binding().clone(),
            "feature.effect.grant",
            /*nonce*/ 4,
        )?;
        let token = self
            .authority
            .claim(&grant, assignment.final_use_binding())?;
        Ok(WorkerNeuronControlPort::from_current_assignment(
            &mut self.owner,
            &mut self.worker,
            &self.ndu,
            &self.projection,
            &self.authority,
            assignment,
            token,
        )?)
    }
}

#[test]
fn native_worker_single_use_port_executes_exact_neuron_model_port() -> FixtureResult<()> {
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut fixture = MeterFixture::new(
        Arc::clone(&calls),
        FixtureOutput::Succeeded,
        /*consumed_tokens*/ 4,
    )?;
    let typed = fixture.request.clone();
    let mut control = fixture.port()?;
    assert!(control.reservation_unconsumed());
    let actual = InferenceControlModelPort::new(&mut control).execute(&NeuronModelRequestV1 {
        request_id: typed.request_id.clone(),
        config_id: id("neuron.config.1")?,
        generation: typed.generation,
        model_id: typed.model_id.clone(),
        encoder_digest: typed.encoder_digest,
        head_digest: typed.head_digest,
        weights_digest: typed.weights_digest,
        input_digest: typed.input_digest,
        feature_vector_q24: typed.feature_vector_q24.clone(),
        expected_output_width: typed.expected_output_width,
    })?;
    assert_eq!(actual.drive_q24, vec![Q; 5]);
    assert_eq!(actual.prediction_q24, vec![0; 5]);
    assert_eq!(actual.runtime_receipt.weights_digest, typed.weights_digest);
    assert_eq!(
        actual.runtime_receipt.tokenizer_digest,
        fixture_digest(/*value*/ 0x44)
    );
    assert_eq!(
        actual.runtime_receipt.runtime_digest,
        fixture_digest(/*value*/ 0x77)
    );
    assert!(!actual.output_digest.is_zero());
    assert_eq!(actual.runtime_receipt.resident_bytes, 4_096);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert!(!control.reservation_unconsumed());
    let metered = control.metered_result_v1().ok_or("actual backend usage")?;
    assert!(metered.validate_integrity());
    assert_eq!(metered.consumed_tokens, 4);
    assert_eq!(metered.request_id, typed.request_id.as_str());
    assert_eq!(metered.reservation_id, "reservation.1");
    assert_eq!(metered.neuron_generation, typed.generation);
    assert_eq!(metered.status, NeuronFeatureTerminalStatusV1::Succeeded);
    let mut changed = metered.clone();
    changed.consumed_tokens = 64; // reserved quota is not actual usage
    assert!(!changed.validate_integrity());
    assert_eq!(
        control.execute_feature(&typed),
        Err(NeuronModelError::Rejected),
        "a successful reservation cannot be reused"
    );
    assert!(control.metered_result_v1().is_none());
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn native_worker_port_maps_unobserved_terminal_and_driver_drift() -> FixtureResult<()> {
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut fixture = MeterFixture::new(
        Arc::clone(&calls),
        FixtureOutput::Indeterminate,
        /*consumed_tokens*/ 4,
    )?;
    let typed = fixture.request.clone();
    let mut port = fixture.port()?;
    let receipt = port.execute_feature(&typed)?;
    assert_eq!(receipt.status, NeuronFeatureTerminalStatusV1::Indeterminate);
    assert_eq!(
        port.metered_result_v1().map(|value| value.status),
        Some(NeuronFeatureTerminalStatusV1::Indeterminate)
    );
    assert!(receipt.drive_q24.is_empty());
    assert!(receipt.prediction_q24.is_empty());
    assert!(!port.reservation_unconsumed());
    drop(port);
    drop(fixture);

    let mut fixture = MeterFixture::new(
        Arc::clone(&calls),
        FixtureOutput::WrongHead,
        /*consumed_tokens*/ 4,
    )?;
    let mut port = fixture.port()?;
    assert_eq!(
        port.execute_feature(&typed),
        Err(NeuronModelError::Indeterminate),
        "driver identity drift after invocation has an unknown effect outcome"
    );
    assert!(port.metered_result_v1().is_none());
    assert_eq!(
        port.execute_feature(&typed),
        Err(NeuronModelError::Rejected)
    );
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    Ok(())
}

#[test]
fn post_driver_token_overrun_is_indeterminate_and_unrepeatable_across_ports() -> FixtureResult<()> {
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut fixture = MeterFixture::new(
        Arc::clone(&calls),
        FixtureOutput::Succeeded,
        /*consumed_tokens*/ 65,
    )?;
    let typed = fixture.request.clone();
    {
        let mut port = fixture.port()?;
        // The request is authorized for 64 tokens but the backend observed
        // consuming 65. The effect may already have happened, so rejection
        // as "safe to retry" is incorrect.
        assert_eq!(
            port.execute_feature(&typed),
            Err(NeuronModelError::Indeterminate)
        );
        assert!(!port.reservation_unconsumed());
        assert!(port.metered_result_v1().is_none());
    }
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let retained = fixture
        .owner
        .neuron_feature_record(typed.request_id.as_str())?
        .ok_or("actual retained indeterminate record")?;
    assert_eq!(retained.state(), NeuronFeatureStateV1::Indeterminate);
    let capacity_after_attempt = fixture.authority.capacity()?;
    // Current durable terminality rejects reconstruction before another
    // grant or port exists, preserving the original no-second-dispatch oracle.
    assert!(matches!(
        CurrentNeuronFeatureAssignmentV1::read(
            &fixture.owner,
            &fixture.worker,
            &fixture.ndu,
            &fixture.projection,
            &fixture.authority,
            typed.request_id.as_str(),
        ),
        Err(NeuronFeatureDispatchErrorV1 {
            cause: NeuronFeatureDispatchCauseV1::Intent(NeuronFeatureIntentError::Control(
                ControlError::InvalidTransition
            )),
            effect: NeuronFeatureEffectCertaintyV1::NotStarted,
            journal: NeuronFeatureJournalOutcomeV1::Unchanged,
            observation: None,
            witness: None,
        })
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.authority.capacity()?, capacity_after_attempt);
    Ok(())
}
