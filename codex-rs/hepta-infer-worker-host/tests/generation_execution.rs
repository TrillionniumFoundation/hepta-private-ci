use std::cell::RefCell;
use std::collections::BTreeMap;
use std::rc::Rc;
use std::str::FromStr;

use codex_hepta_infer_worker_host::model_worker::*;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionModelV1;
use codex_hepta_ndu::GenerationCompletionStateV1;
use codex_hepta_ndu::GenerationEmissionV1;
use codex_hepta_ndu::GenerationExecutionConfigV1;
use codex_hepta_ndu::GenerationExecutionDecisionV1;
use codex_hepta_ndu::GenerationExecutionPhaseV1;
use codex_hepta_ndu::GenerationExecutionStopV1;
use codex_hepta_ndu::GenerationOutcomeV1;
use codex_hepta_ndu::GenerationRefinementV1;
use codex_hepta_ndu::GenerationUtilityV1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

#[derive(Default)]
struct Store {
    calls: usize,
    outputs: BTreeMap<String, Vec<u8>>,
    error: Option<Error>,
}

struct LinearDriver {
    store: Rc<RefCell<Store>>,
    status: ExecutionStatus,
}

impl ModelDriver for LinearDriver {
    fn load(&mut self, _manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        Ok(DriverModelHandle {
            opaque_id: "handle".into(),
            observed_memory_bytes: 16,
        })
    }
    fn run(
        &mut self,
        _handle: &DriverModelHandle,
        request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error> {
        let input = match request.payload_digest.as_str() {
            digest if digest == Digest32::of_bytes(b"input-one").to_string() => 1_i64,
            digest if digest == Digest32::of_bytes(b"input-two").to_string() => 2_i64,
            _ => return Err(Error::PayloadMismatch),
        };
        let bytes = (3 * input + 2).to_le_bytes().to_vec();
        let output = Digest32::of_bytes(&bytes).to_string();
        let mut store = self.store.borrow_mut();
        store.calls += 1;
        if let Some(error) = &store.error {
            return Err(error.clone());
        }
        store.outputs.insert(output.clone(), bytes);
        Ok(DriverRunObservation {
            terminal_observed: self.status != ExecutionStatus::Indeterminate,
            succeeded: self.status == ExecutionStatus::Succeeded,
            output_digest: Some(output),
            consumed_tokens: 1,
            observed_memory_bytes: 16,
        })
    }
    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> {
        Ok(())
    }
}

struct Validator {
    store: Rc<RefCell<Store>>,
    config: GenerationExecutionConfigV1,
    reject: bool,
    wrong_output: bool,
    calls: usize,
}

impl GenerationOutputValidatorV1 for Validator {
    fn validate(
        &mut self,
        decision: &GenerationExecutionDecisionV1,
        observation: &InferenceExecutionObservation,
    ) -> Result<GenerationWorkerEvidenceV1, String> {
        self.calls += 1;
        if self.reject {
            return Err("fixture validator rejected output".into());
        }
        let digest = observation
            .output_digest
            .as_deref()
            .ok_or("missing output")?;
        let store = self.store.borrow();
        let bytes = store
            .outputs
            .get(digest)
            .ok_or("output absent from actual artifact store")?;
        if Digest32::of_bytes(bytes).to_string() != digest {
            return Err("changed output bytes".into());
        }
        let raw: [u8; 8] = bytes
            .as_slice()
            .try_into()
            .map_err(|_| "invalid output length")?;
        let value = i64::from_le_bytes(raw);
        let interpretation = match (decision.action, value) {
            (GenerationActionV1::Refine(1), 5) => GenerationWorkerInterpretationV1::Refined {
                next_state: 2,
                observation_digest: Digest32::of_bytes(bytes),
            },
            (GenerationActionV1::Emit, 8) => GenerationWorkerInterpretationV1::Completed,
            _ => return Err("fixture content does not satisfy the expected step".into()),
        };
        Ok(GenerationWorkerEvidenceV1 {
            task_digest: self.config.task_digest,
            validator_digest: self.config.validator_digest,
            output_digest: if self.wrong_output {
                Digest32::of_bytes(b"unrelated output")
            } else {
                Digest32::from_str(digest).map_err(|error| error.to_string())?
            },
            interpretation,
        })
    }
}

struct Fixture {
    worker: InferenceWorker<LinearDriver>,
    session: GenerationWorkerSessionV1,
    validator: Validator,
    store: Rc<RefCell<Store>>,
    manifest: ModelManifest,
}

fn fixture(status: ExecutionStatus) -> Result<Fixture, Box<dyn std::error::Error>> {
    let store = Rc::new(RefCell::new(Store::default()));
    let digest = Digest32::of_bytes(b"fixture model").to_string();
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
            semantic_digest: Digest32::of_bytes(b"fixture grant").to_string(),
        },
        LinearDriver {
            store: Rc::clone(&store),
            status,
        },
    )?;
    worker.load_model(/*now_ms*/ 1, manifest.clone())?;
    let config = GenerationExecutionConfigV1 {
        session_id: 9,
        task_digest: Digest32::of_bytes(b"fixture task"),
        validator_digest: Digest32::of_bytes(b"fixture validator"),
        initial_state: 0,
        initial_observation_digest: Digest32::of_bytes(b"fixture initial state"),
    };
    let emission = |utility| GenerationCompletionStateV1 {
        emission: Some(GenerationEmissionV1 {
            utility,
            cost_units: 1,
        }),
        refinements: vec![],
    };
    let finite = GenerationCompletionModelV1 {
        states: vec![
            GenerationCompletionStateV1 {
                emission: None,
                refinements: vec![
                    GenerationRefinementV1 {
                        cost_units: 1,
                        utility_charge: 0.0,
                        outcomes: vec![GenerationOutcomeV1 {
                            probability: 1.0,
                            next_state: 1,
                        }],
                    },
                    GenerationRefinementV1 {
                        cost_units: 2,
                        utility_charge: 0.0,
                        outcomes: vec![GenerationOutcomeV1 {
                            probability: 1.0,
                            next_state: 2,
                        }],
                    },
                ],
            },
            emission(/*utility*/ 0.2),
            emission(/*utility*/ 0.9),
        ],
        budget_units: 3,
        horizon: 1,
        utility: GenerationUtilityV1::ExpectedValue,
    };
    let session = GenerationWorkerSessionV1::new(&worker, "model", config, finite)?;
    let validator = Validator {
        store: Rc::clone(&store),
        config,
        reject: false,
        wrong_output: false,
        calls: 0,
    };
    Ok(Fixture {
        worker,
        session,
        validator,
        store,
        manifest,
    })
}

fn request(manifest: &ModelManifest, request_id: &str, input: &[u8]) -> WorkerRequest {
    let payload_digest = Digest32::of_bytes(input).to_string();
    WorkerRequest {
        request_id: request_id.into(),
        reservation_id: format!("reservation-{request_id}"),
        model_digest: manifest.model_digest.clone(),
        payload_digest: payload_digest.clone(),
        maximum_tokens: 16,
        deadline_ms: 50,
        lease_payload_digest: payload_digest,
        reservation_model_digest: manifest.model_digest.clone(),
        reservation_maximum_tokens: 16,
        cancelled: false,
    }
}

#[test]
fn actual_driver_bytes_feed_solver_state_and_explicit_completion()
-> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    let first = f.session.plan()?;
    assert_eq!(
        (first.action, first.cost_units),
        (GenerationActionV1::Refine(1), 2)
    );
    let first_receipt = f.session.execute(
        &mut f.worker,
        /*now_ms*/ 2,
        first,
        request(&f.manifest, "first", b"input-one"),
        &mut f.validator,
    )?;
    assert_eq!(
        (
            first_receipt.after.state,
            first_receipt.after.remaining_units,
            first_receipt.execution.consumed_tokens,
            first_receipt.phase
        ),
        (2, 1, 1, GenerationExecutionPhaseV1::Ready)
    );
    assert_eq!(f.session.completion(), None);
    let last = f.session.plan()?;
    assert_eq!(last.action, GenerationActionV1::Emit);
    let receipt = f.session.execute(
        &mut f.worker,
        /*now_ms*/ 3,
        last,
        request(&f.manifest, "last", b"input-two"),
        &mut f.validator,
    )?;
    assert_eq!(
        (
            receipt.phase,
            receipt.after.remaining_units,
            f.store.borrow().calls,
            f.validator.calls
        ),
        (GenerationExecutionPhaseV1::Sealed, 0, 2, 2)
    );
    let completed = f.session.completion().ok_or("completion missing")?;
    assert_eq!(
        completed.output_digest.to_string(),
        receipt.execution.output_digest.ok_or("output missing")?
    );
    Ok(())
}

#[test]
fn stale_decision_and_invalid_authorization_never_dispatch_or_spend()
-> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    let initial = f.session.snapshot();
    let mut decision = f.session.plan()?;
    decision.cost_units += 1;
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request(&f.manifest, "invalid", b"input-one"),
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::DecisionMismatch)
    ));
    let decision = f.session.plan()?;
    let mut wrong = request(&f.manifest, "invalid", b"input-one");
    wrong.lease_payload_digest = Digest32::of_bytes(b"wrong lease").to_string();
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            wrong,
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::Worker(Error::PayloadMismatch))
    ));
    assert_eq!(
        (
            f.session.snapshot(),
            f.session.phase(),
            f.store.borrow().calls
        ),
        (initial, GenerationExecutionPhaseV1::Ready, 0)
    );
    Ok(())
}

#[test]
fn request_reuse_and_changed_loaded_model_are_rejected_before_next_dispatch()
-> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    let first = f.session.plan()?;
    f.session.execute(
        &mut f.worker,
        /*now_ms*/ 2,
        first,
        request(&f.manifest, "same", b"input-one"),
        &mut f.validator,
    )?;
    let last = f.session.plan()?;
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 3,
            last,
            request(&f.manifest, "same", b"input-two"),
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::ReusedRequest)
    ));
    f.worker.unload_model(/*now_ms*/ 3, "model")?;
    let mut changed = f.manifest.clone();
    changed.weights_digest = Digest32::of_bytes(b"replacement weights").to_string();
    f.worker.load_model(/*now_ms*/ 3, changed)?;
    assert!(matches!(
        f.session.execute(
            &mut f.worker,
            /*now_ms*/ 4,
            last,
            request(&f.manifest, "fresh", b"input-two"),
            &mut f.validator
        ),
        Err(GenerationWorkerErrorV1::BindingMismatch)
    ));
    assert_eq!(
        (f.session.snapshot().remaining_units, f.store.borrow().calls),
        (1, 1)
    );
    Ok(())
}

#[test]
fn physical_failure_and_unknown_terminality_do_not_call_validator_or_retry()
-> Result<(), Box<dyn std::error::Error>> {
    for (status, reason) in [
        (ExecutionStatus::Failed, GenerationExecutionStopV1::Failed),
        (
            ExecutionStatus::Indeterminate,
            GenerationExecutionStopV1::Indeterminate,
        ),
    ] {
        let mut f = fixture(status)?;
        let decision = f.session.plan()?;
        assert!(matches!(
            f.session.execute(
                &mut f.worker,
                /*now_ms*/ 2,
                decision,
                request(&f.manifest, "first", b"input-one"),
                &mut f.validator
            ),
            Err(GenerationWorkerErrorV1::Terminal(_))
        ));
        assert_eq!(
            (
                f.session.phase(),
                f.session.snapshot().remaining_units,
                f.store.borrow().calls,
                f.validator.calls,
                f.session.completion()
            ),
            (GenerationExecutionPhaseV1::Stopped(reason), 1, 1, 0, None)
        );
        assert!(f.session.plan().is_err());
    }
    Ok(())
}

#[test]
fn successful_driver_requires_validated_matching_output() -> Result<(), Box<dyn std::error::Error>>
{
    for wrong_output in [false, true] {
        let mut f = fixture(ExecutionStatus::Succeeded)?;
        f.validator.reject = !wrong_output;
        f.validator.wrong_output = wrong_output;
        let decision = f.session.plan()?;
        let error = f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request(&f.manifest, "first", b"input-one"),
            &mut f.validator,
        );
        assert!(
            matches!(error, Err(GenerationWorkerErrorV1::Validation { execution, .. }) if execution.status == ExecutionStatus::Succeeded)
        );
        assert_eq!(
            (
                f.session.phase(),
                f.session.completion(),
                f.store.borrow().calls
            ),
            (
                GenerationExecutionPhaseV1::Stopped(GenerationExecutionStopV1::Failed),
                None,
                1
            )
        );
    }
    Ok(())
}

#[test]
fn cancellation_preserves_zero_physical_work_and_stops_the_admitted_step()
-> Result<(), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    let decision = f.session.plan()?;
    let mut cancelled = request(&f.manifest, "cancelled", b"input-one");
    cancelled.cancelled = true;
    let result = f.session.execute(
        &mut f.worker,
        /*now_ms*/ 2,
        decision,
        cancelled,
        &mut f.validator,
    );
    assert!(
        matches!(result, Err(GenerationWorkerErrorV1::Terminal(observed)) if observed.status == ExecutionStatus::Cancelled && observed.consumed_tokens == 0)
    );
    assert_eq!(
        (
            f.session.phase(),
            f.session.snapshot().remaining_units,
            f.store.borrow().calls,
            f.validator.calls
        ),
        (
            GenerationExecutionPhaseV1::Stopped(GenerationExecutionStopV1::Rejected),
            1,
            0,
            0
        )
    );
    Ok(())
}

#[test]
fn driver_errors_stop_without_inventing_a_physical_observation()
-> Result<(), Box<dyn std::error::Error>> {
    for (error, reason) in [
        (
            Error::DriverFailure("dispatch acknowledgement missing".into()),
            GenerationExecutionStopV1::Indeterminate,
        ),
        (Error::PayloadMismatch, GenerationExecutionStopV1::Rejected),
    ] {
        let mut f = fixture(ExecutionStatus::Succeeded)?;
        f.store.borrow_mut().error = Some(error.clone());
        let decision = f.session.plan()?;
        let result = f.session.execute(
            &mut f.worker,
            /*now_ms*/ 2,
            decision,
            request(&f.manifest, "error", b"input-one"),
            &mut f.validator,
        );
        assert!(matches!(result, Err(GenerationWorkerErrorV1::Worker(actual)) if actual == error));
        assert_eq!(
            (
                f.session.phase(),
                f.session.snapshot().remaining_units,
                f.store.borrow().calls,
                f.validator.calls,
                f.session.completion()
            ),
            (GenerationExecutionPhaseV1::Stopped(reason), 1, 1, 0, None)
        );
        assert!(f.session.plan().is_err());
    }
    Ok(())
}

#[path = "generation_execution/local_candidate_tests.rs"]
mod local_candidate_tests;

#[path = "generation_execution/observed_path_tests.rs"]
mod observed_path_tests;

#[path = "generation_execution/encoder_completion_tests.rs"]
mod encoder_completion_tests;
