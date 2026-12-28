//! Interface fixtures use a finite scalar backend, not a media decoder.
use super::*;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

type FixtureResult = Result<(), Box<dyn std::error::Error>>;

struct TestEncoder(Rc<RefCell<usize>>);
impl SharedEncoderDriver for TestEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        *self.0.borrow_mut() += 1;
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn artifact(
    encoder: &[u8],
    request_id: &str,
) -> Result<(SharedFeatureBatchV1, usize), Box<dyn std::error::Error>> {
    let calls = Rc::new(RefCell::new(/*value*/ 0));
    let generation = Generation::new(/*value*/ 7)?;
    let encoder_digest = Digest32::of_bytes(encoder);
    let input = vec![2_i64 << 24];
    let mut owner =
        SharedEncoderOwnerV1::new(encoder_digest, generation, TestEncoder(Rc::clone(&calls)))?;
    let batch = owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(request_id)?,
            generation,
            encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        },
        &[StableId::new("cell-a")?, StableId::new("cell-b")?],
    )?;
    let count = *calls.borrow();
    Ok((batch, count))
}

struct SameInputDriver {
    store: Rc<RefCell<Store>>,
    status: ExecutionStatus,
}
impl ModelDriver for SameInputDriver {
    fn load(&mut self, _manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        Ok(DriverModelHandle {
            opaque_id: "same-input".into(),
            observed_memory_bytes: 16,
        })
    }
    fn run(
        &mut self,
        _handle: &DriverModelHandle,
        request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error> {
        let input = [2_i64 << 24];
        if request.payload_digest != canonical_shared_encoder_input_digest_v1(&input).to_string() {
            return Err(Error::PayloadMismatch);
        }
        let bytes = (3 * (input[0] >> 24) + 2).to_le_bytes().to_vec();
        let digest = Digest32::of_bytes(&bytes).to_string();
        let mut store = self.store.borrow_mut();
        store.calls += 1;
        store.outputs.insert(digest.clone(), bytes);
        Ok(DriverRunObservation {
            terminal_observed: self.status != ExecutionStatus::Indeterminate,
            succeeded: self.status == ExecutionStatus::Succeeded,
            output_digest: Some(digest),
            consumed_tokens: 1,
            observed_memory_bytes: 16,
        })
    }
    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> {
        Ok(())
    }
}

struct EncodedValidator {
    store: Rc<RefCell<Store>>,
    config: GenerationExecutionConfigV1,
    observation: Digest32,
    reject: bool,
    wrong_task: bool,
    wrong_output: bool,
    calls: usize,
}
impl GenerationOutputValidatorV1 for EncodedValidator {
    fn validate(
        &mut self,
        decision: &GenerationExecutionDecisionV1,
        output: &InferenceExecutionObservation,
    ) -> Result<GenerationWorkerEvidenceV1, String> {
        self.calls += 1;
        if self.reject {
            return Err("fixed task rejection".into());
        }
        let digest = output.output_digest.as_deref().ok_or("no output")?;
        let store = self.store.borrow();
        let bytes = store.outputs.get(digest).ok_or("no actual artifact")?;
        if Digest32::of_bytes(bytes).to_string() != digest || *bytes != 8_i64.to_le_bytes() {
            return Err("artifact validation failed".into());
        }
        let interpretation = match decision.action {
            GenerationActionV1::Emit => GenerationWorkerInterpretationV1::Completed,
            GenerationActionV1::Refine(0) => GenerationWorkerInterpretationV1::Refined {
                next_state: 1,
                observation_digest: self.observation,
            },
            _ => return Err("unsupported fixture action".into()),
        };
        Ok(GenerationWorkerEvidenceV1 {
            task_digest: if self.wrong_task {
                Digest32::of_bytes(b"wrong task")
            } else {
                self.config.task_digest
            },
            validator_digest: self.config.validator_digest,
            output_digest: if self.wrong_output {
                Digest32::of_bytes(b"wrong output")
            } else {
                Digest32::from_str(digest).map_err(|e| e.to_string())?
            },
            interpretation,
        })
    }
}

struct EncodedFixture {
    worker: InferenceWorker<SameInputDriver>,
    session: GenerationWorkerSessionV1,
    validator: EncodedValidator,
    store: Rc<RefCell<Store>>,
    manifest: ModelManifest,
    batch: SharedFeatureBatchV1,
    binding: GenerationEncoderBindingV1,
}

fn encoded_fixture(
    status: ExecutionStatus,
    refine: bool,
) -> Result<EncodedFixture, Box<dyn std::error::Error>> {
    let (batch, encoder_calls) = artifact(b"fixed encoder", "encoder-request")?;
    assert_eq!(encoder_calls, 1);
    let binding =
        GenerationEncoderBindingV1::from_shared_encoder(&batch, &StableId::new("cell-a")?)?;
    let store = Rc::new(RefCell::new(Store::default()));
    let digest = Digest32::of_bytes(b"same-input fixture model").to_string();
    let manifest = ModelManifest {
        model_id: "model".into(),
        model_digest: digest.clone(),
        weights_digest: digest.clone(),
        tokenizer_digest: digest.clone(),
        preprocessor_digest: digest.clone(),
        quantization_digest: digest.clone(),
        runtime_digest: digest.clone(),
        device_digest: digest,
        maximum_tokens: 16,
    };
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 1,
        "worker".into(),
        /*generation*/ 2,
        ResourceGrant {
            grant_id: "grant".into(),
            authority_epoch: 1,
            generation: 2,
            expires_at_ms: 100,
            revoked: false,
            maximum_models: 2,
            maximum_active_requests: 1,
            maximum_memory_bytes: 128,
            semantic_digest: Digest32::of_bytes(b"grant").to_string(),
        },
        SameInputDriver {
            store: Rc::clone(&store),
            status,
        },
    )?;
    worker.load_model(/*now_ms*/ 1, manifest.clone())?;
    let config = GenerationExecutionConfigV1 {
        session_id: 19,
        task_digest: Digest32::of_bytes(b"scalar output must equal eight"),
        validator_digest: Digest32::of_bytes(b"actual bytes validator"),
        initial_state: 0,
        initial_observation_digest: binding.observation_digest(),
    };
    let emission = GenerationCompletionStateV1 {
        emission: Some(GenerationEmissionV1 {
            utility: 0.9,
            cost_units: 1,
        }),
        refinements: vec![],
    };
    let states = if refine {
        vec![
            GenerationCompletionStateV1 {
                emission: None,
                refinements: vec![GenerationRefinementV1 {
                    cost_units: 1,
                    utility_charge: 0.0,
                    outcomes: vec![GenerationOutcomeV1 {
                        probability: 1.0,
                        next_state: 1,
                    }],
                }],
            },
            emission,
        ]
    } else {
        vec![emission]
    };
    let session = GenerationWorkerSessionV1::new(
        &worker,
        "model",
        config,
        GenerationCompletionModelV1 {
            states,
            budget_units: 3,
            horizon: u16::from(refine),
            utility: GenerationUtilityV1::ExpectedValue,
        },
    )?;
    let validator = EncodedValidator {
        store: Rc::clone(&store),
        config,
        observation: binding.observation_digest(),
        reject: false,
        wrong_task: false,
        wrong_output: false,
        calls: 0,
    };
    Ok(EncodedFixture {
        worker,
        session,
        validator,
        store,
        manifest,
        batch,
        binding,
    })
}

fn encoded_request(f: &EncodedFixture, id: &str) -> WorkerRequest {
    let payload = f.binding.input_digest().to_string();
    WorkerRequest {
        request_id: id.into(),
        reservation_id: format!("reservation-{id}"),
        model_digest: f.manifest.model_digest.clone(),
        payload_digest: payload.clone(),
        maximum_tokens: 16,
        deadline_ms: 50,
        lease_payload_digest: payload,
        reservation_model_digest: f.manifest.model_digest.clone(),
        reservation_maximum_tokens: 16,
        cancelled: false,
    }
}

#[test]
fn encoder_completion_actual_bytes_seal_once() -> FixtureResult {
    let mut f = encoded_fixture(ExecutionStatus::Succeeded, /*refine*/ false)?;
    let decision = f.session.plan()?;
    let request = encoded_request(&f, "emit");
    let receipt = f.session.execute_with_shared_encoder(
        &mut f.worker,
        /*now_ms*/ 2,
        decision,
        request.clone(),
        f.binding.clone(),
        &mut f.validator,
    )?;
    assert_eq!(receipt.encoder(), &f.binding);
    assert_eq!(
        receipt.encoder().encoder_generation(),
        Generation::new(/*value*/ 7)?
    );
    assert_eq!(receipt.step().execution.worker_generation, 2);
    assert_eq!(
        receipt.step().execution.payload_digest,
        f.binding.input_digest().to_string()
    );
    assert_eq!(
        receipt.completion().map(|c| c.output_digest),
        Some(Digest32::of_bytes(&8_i64.to_le_bytes()))
    );
    assert_eq!(receipt.step().phase, GenerationExecutionPhaseV1::Sealed);
    assert_eq!(receipt.completion(), receipt.completion());
    let repeated = f.session.execute_with_shared_encoder(
        &mut f.worker,
        /*now_ms*/ 2,
        decision,
        request,
        f.binding.clone(),
        &mut f.validator,
    );
    assert!(matches!(
        repeated,
        Err(GenerationEncoderErrorV1::Worker(
            GenerationWorkerErrorV1::Control(_)
        ))
    ));
    assert_eq!(
        (
            f.store.borrow().calls,
            f.validator.calls,
            f.session.snapshot().remaining_units
        ),
        (1, 1, 2)
    );
    Ok(())
}

#[test]
fn encoder_completion_refinement_and_duplicate_request() -> FixtureResult {
    let mut f = encoded_fixture(ExecutionStatus::Succeeded, /*refine*/ true)?;
    let first = f.session.plan()?;
    let request = encoded_request(&f, "refine");
    let receipt = f.session.execute_with_shared_encoder(
        &mut f.worker,
        /*now_ms*/ 2,
        first,
        request.clone(),
        f.binding.clone(),
        &mut f.validator,
    )?;
    assert_eq!(receipt.completion(), None);
    assert_eq!(receipt.step().after.state, 1);
    let second = f.session.plan()?;
    let repeated = f.session.execute_with_shared_encoder(
        &mut f.worker,
        /*now_ms*/ 2,
        second,
        request,
        f.binding.clone(),
        &mut f.validator,
    );
    assert!(matches!(
        repeated,
        Err(GenerationEncoderErrorV1::Worker(
            GenerationWorkerErrorV1::ReusedRequest
        ))
    ));
    assert_eq!(
        (f.store.borrow().calls, f.session.snapshot().remaining_units),
        (1, 2)
    );
    let request = encoded_request(&f, "emit");
    let completed = f.session.execute_with_shared_encoder(
        &mut f.worker,
        /*now_ms*/ 2,
        second,
        request,
        f.binding.clone(),
        &mut f.validator,
    )?;
    assert!(completed.completion().is_some());
    assert_eq!(
        (
            f.store.borrow().calls,
            f.validator.calls,
            f.session.snapshot().remaining_units
        ),
        (2, 2, 1)
    );
    Ok(())
}

#[test]
fn encoder_completion_cell_and_full_observation_binding() -> FixtureResult {
    let mut f = encoded_fixture(ExecutionStatus::Succeeded, /*refine*/ false)?;
    assert!(matches!(
        GenerationEncoderBindingV1::from_shared_encoder(&f.batch, &StableId::new("absent")?),
        Err(GenerationEncoderErrorV1::CellNotBound)
    ));
    let (other, _) = artifact(b"other encoder", "encoder-request")?;
    let (other_request, _) = artifact(b"fixed encoder", "other-request")?;
    let bindings = [
        GenerationEncoderBindingV1::from_shared_encoder(&f.batch, &StableId::new("cell-b")?)?,
        GenerationEncoderBindingV1::from_shared_encoder(&other, &StableId::new("cell-a")?)?,
        GenerationEncoderBindingV1::from_shared_encoder(&other_request, &StableId::new("cell-a")?)?,
    ];
    for binding in bindings {
        assert_eq!(binding.feature_digest(), f.binding.feature_digest());
        assert_eq!(binding.input_digest(), f.binding.input_digest());
        let decision = f.session.plan()?;
        let request = encoded_request(&f, "emit");
        let result = f.session.execute_with_shared_encoder(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request,
            binding,
            &mut f.validator,
        );
        assert!(matches!(
            result,
            Err(GenerationEncoderErrorV1::ObservationBindingMismatch)
        ));
    }
    assert_eq!(
        (
            f.store.borrow().calls,
            f.validator.calls,
            f.session.snapshot().remaining_units
        ),
        (0, 0, 3)
    );
    Ok(())
}

#[test]
fn encoder_completion_rejects_other_input_before_dispatch() -> FixtureResult {
    let mut f = encoded_fixture(ExecutionStatus::Succeeded, /*refine*/ false)?;
    let decision = f.session.plan()?;
    let mut request = encoded_request(&f, "emit");
    request.payload_digest = Digest32::of_bytes(b"other input").to_string();
    request.lease_payload_digest = request.payload_digest.clone();
    let result = f.session.execute_with_shared_encoder(
        &mut f.worker,
        /*now_ms*/ 2,
        decision,
        request,
        f.binding.clone(),
        &mut f.validator,
    );
    assert!(matches!(
        result,
        Err(GenerationEncoderErrorV1::InputBindingMismatch)
    ));
    assert_eq!(
        (f.store.borrow().calls, f.session.snapshot().remaining_units),
        (0, 3)
    );
    Ok(())
}

#[test]
fn encoder_completion_validator_failure_preserves_charge() -> FixtureResult {
    let mut f = encoded_fixture(ExecutionStatus::Succeeded, /*refine*/ false)?;
    f.validator.reject = true;
    let decision = f.session.plan()?;
    let request = encoded_request(&f, "emit");
    let error = f.session.execute_with_shared_encoder(
        &mut f.worker,
        /*now_ms*/ 2,
        decision,
        request,
        f.binding.clone(),
        &mut f.validator,
    );
    assert!(matches!(
        error,
        Err(GenerationEncoderErrorV1::Worker(
            GenerationWorkerErrorV1::Validation { .. }
        ))
    ));
    assert_eq!(
        f.session.phase(),
        GenerationExecutionPhaseV1::Stopped(GenerationExecutionStopV1::Failed)
    );
    assert_eq!(
        (
            f.store.borrow().calls,
            f.validator.calls,
            f.session.snapshot().remaining_units
        ),
        (1, 1, 2)
    );
    assert_eq!(f.session.completion(), None);
    Ok(())
}

#[test]
fn encoder_completion_rejects_task_or_output_substitution() -> FixtureResult {
    for wrong_task in [false, true] {
        let mut f = encoded_fixture(ExecutionStatus::Succeeded, /*refine*/ false)?;
        f.validator.wrong_task = wrong_task;
        f.validator.wrong_output = !wrong_task;
        let decision = f.session.plan()?;
        let request = encoded_request(&f, "emit");
        let result = f.session.execute_with_shared_encoder(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request,
            f.binding.clone(),
            &mut f.validator,
        );
        assert!(matches!(
            result,
            Err(GenerationEncoderErrorV1::Worker(
                GenerationWorkerErrorV1::Validation { .. }
            ))
        ));
        assert_eq!(
            (
                f.store.borrow().calls,
                f.validator.calls,
                f.session.snapshot().remaining_units
            ),
            (1, 1, 2)
        );
        assert_eq!(f.session.completion(), None);
    }
    Ok(())
}

#[test]
fn encoder_completion_failed_or_unknown_is_not_complete() -> FixtureResult {
    for status in [ExecutionStatus::Failed, ExecutionStatus::Indeterminate] {
        let mut f = encoded_fixture(status, /*refine*/ false)?;
        let decision = f.session.plan()?;
        let request = encoded_request(&f, "emit");
        let result = f.session.execute_with_shared_encoder(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request,
            f.binding.clone(),
            &mut f.validator,
        );
        assert!(matches!(
            result,
            Err(GenerationEncoderErrorV1::Worker(
                GenerationWorkerErrorV1::Terminal(_)
            ))
        ));
        assert_eq!(
            (
                f.store.borrow().calls,
                f.validator.calls,
                f.session.snapshot().remaining_units
            ),
            (1, 0, 2)
        );
        assert_eq!(f.session.completion(), None);
        assert!(f.session.plan().is_err());
    }
    Ok(())
}

#[test]
fn encoder_completion_cancel_and_deadline_keep_original_gates() -> FixtureResult {
    for cancelled in [false, true] {
        let mut f = encoded_fixture(ExecutionStatus::Succeeded, /*refine*/ false)?;
        let decision = f.session.plan()?;
        let mut request = encoded_request(&f, "emit");
        request.cancelled = cancelled;
        let result = f.session.execute_with_shared_encoder(
            &mut f.worker,
            if cancelled { 2 } else { 51 },
            decision,
            request,
            f.binding.clone(),
            &mut f.validator,
        );
        if cancelled {
            assert!(matches!(
                result,
                Err(GenerationEncoderErrorV1::Worker(
                    GenerationWorkerErrorV1::Terminal(_)
                ))
            ));
            assert_eq!(
                f.session.phase(),
                GenerationExecutionPhaseV1::Stopped(GenerationExecutionStopV1::Rejected)
            );
            assert_eq!(f.session.snapshot().remaining_units, 2);
        } else {
            assert!(matches!(
                result,
                Err(GenerationEncoderErrorV1::Worker(
                    GenerationWorkerErrorV1::Worker(Error::DeadlineExpired)
                ))
            ));
            assert_eq!(f.session.phase(), GenerationExecutionPhaseV1::Ready);
            assert_eq!(f.session.snapshot().remaining_units, 3);
        }
        assert_eq!(
            (
                f.store.borrow().calls,
                f.validator.calls,
                f.session.completion()
            ),
            (0, 0, None)
        );
    }
    Ok(())
}
