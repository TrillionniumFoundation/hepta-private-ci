//! One local control owner, one original admission, no inference on readback.
//! These test-only reservations and the existing RecordedModel have no product rights.
use super::*;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use pretty_assertions::assert_eq;
use recovery::CONTROL;

const WAIT_CASE: &str = "unresolved_control_holds_and_a_source_change_does_not_resume_it";

// One in-process test dispatcher. Preserve the original output in memory
// while an independent observer inspects the still-unresolved control file.
struct Delayed<'a> {
    owner: &'a mut DurableInferenceControl,
    profile: &'a NeuronRuntimeConfigV1,
    pin: &'a CellFrontierSlotV1,
    semantic: Digest32,
    run_backend: bool,
    held: Option<(NeuronFeatureRequestV1, NeuronFeatureReceiptV1)>,
    calls: usize,
}

impl Delayed<'_> {
    fn admit(&mut self, request: &NeuronFeatureRequestV1) -> NeuronModelRuntimeTupleV1 {
        self.calls += 1;
        assert_eq!(self.calls, 1);
        let owner = &mut self.owner;
        let key = request.request_id.as_str();
        let identity = checked(neuron_feature_request_digest_v1(request));
        let submitted = checked(owner.submit(
            1,
            InferenceRequest {
                request_id: key.to_owned(),
                principal_id: self.pin.scope.principal_digest.to_string(),
                model_digest: self.profile.model_manifest_digest.to_string(),
                payload_digest: identity.to_string(),
                maximum_tokens: 1,
                deadline_ms: 5,
                semantic_digest: self.semantic.to_string(),
            },
        ));
        let reserved = checked(owner.reserve(
            2,
            key,
            submitted.revision,
            Reservation {
                reservation_id: "local-development-only".into(),
                quota_units: 1,
                maximum_tokens: 1,
                authority_epoch: self.pin.writer_epoch,
                valid_until_ms: 5,
            },
        ));
        let assignment = checked(owner.assign(
            key,
            reserved.revision,
            Assignment {
                worker_id: recovery::LOCAL_WORKER.to_owned(),
                worker_generation: self.pin.generation.get(),
                assignment_digest: identity.to_string(),
            },
        ));
        assert_eq!(assignment.state, RequestState::Assigned);
        let r = self.profile;
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: r.model_id.clone(),
            model_manifest_digest: r.model_manifest_digest,
            weights_digest: r.weights_digest,
            tokenizer_digest: r.tokenizer_digest,
            preprocessor_digest: r.preprocessor_digest,
            quantization_digest: r.quantization_digest,
            runtime_digest: r.runtime_digest,
            device_digest: r.device_digest,
        };
        checked(owner.begin_neuron_feature(3, request.clone(), runtime.clone()));
        runtime
    }
}

impl NeuronInferenceControlPort for Delayed<'_> {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let runtime = self.admit(request);
        if self.run_backend {
            let mut backend = RecordedModel::default();
            let output = checked(backend.execute_feature(request));
            assert_eq!(backend.calls, 1);
            assert_eq!(output.runtime_tuple, runtime);
            self.held = Some((request.clone(), output));
        }
        Err(NeuronModelError::Indeterminate)
    }
}

fn selector(name: &str) -> String {
    let (_, module) = checked(module_path!().split_once("::").ok_or("module name"));
    format!("{module}::{name}")
}

fn publication_gap() {
    let case = selector(WAIT_CASE);
    let out = checked(
        Command::new(checked(std::env::current_exe()))
            .env(INIT_ENV, "host-control-wait")
            .args(["--exact", &case, "--nocapture", "--test-threads=1"])
            .output(),
    );
    let log = String::from_utf8_lossy(&out.stdout);
    assert!(out.status.success() && log.contains("1 passed; 0 failed; 0 ignored;"));
    assert!(log.contains("READBACK261 stage=wait policy=true control=true terminal=false"));
    println!("READBACK261 before_publication=true process_exit=0");
}

fn publish(request: NeuronFeatureRequestV1, held: NeuronFeatureReceiptV1) {
    let mut owner = checked(DurableInferenceControl::open(CONTROL, 1));
    let previous =
        checked(checked(owner.neuron_feature_record(&request)).ok_or("no original request"));
    assert_eq!(previous.receipt, None);
    let actual = checked(owner.record_neuron_feature_observation(
        &request,
        held.runtime_tuple.clone(),
        NeuronFeatureObservationV1 {
            encoder_digest: held.encoder_digest,
            head_digest: held.head_digest,
            drive_q24: held.drive_q24.clone(),
            prediction_q24: held.prediction_q24.clone(),
            queue_age_micros: held.queue_age_micros,
            latency_micros: held.latency_micros,
            observed_memory_bytes: held.observed_memory_bytes,
            transient_allocation_bytes: held.transient_allocation_bytes,
            status: held.status,
        },
    ));
    assert_eq!(actual, held);
    let state = checked(
        owner
            .get(request.request_id.as_str())
            .ok_or("request disappeared"),
    );
    assert_eq!(state.state, RequestState::Assigned);
    assert_eq!((state.consumed_tokens, state.usage_units), (0, 0));
    println!(
        "READBACK261 publication request={} terminal={} backend=1",
        actual.request_digest, actual.receipt_digest
    );
}

pub(super) fn run(action: &str) {
    let packet = checked(fs::read("proposal"));
    let left = table("origin", definition_v2());
    let right = table("child", recipe(&packet));
    let (a, b) = (pins(&left), pins(&right));
    let step = query("child", MEMORY, 65, 0);
    let semantic = checked(canonical_cell_step_request_digest_v1(
        &right[MEMORY].definition,
        &step,
    ));
    let profile = right[MEMORY].definition.runtime.clone();
    let source = open_run("origin", left, false);
    let mut child = open_run("child", right, false);
    let first = plan();
    let source_step = &upstream()[MEMORY];
    let contract = prior(source_step, &first);
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    let approved = |source: &Owner, _: &Owner, input: &CellStepInputV1| {
        Ok(input == &step && selected(source, &packet)?)
    };
    if matches!(action, "capture" | "unresolved") {
        assert_eq!(checked(link.host_progress(&contract)), State::Continue);
        assert!(!std::path::Path::new(CONTROL).exists());
        let mut owner = checked(DurableInferenceControl::open(CONTROL, 1));
        let mut sender = Delayed {
            owner: &mut owner,
            profile: &profile,
            pin: &b[MEMORY],
            semantic,
            run_backend: action == "capture",
            held: None,
            calls: 0,
        };
        let ports = Ports::new();
        let mut tick = step.monotonic_micros;
        let sent = link.step_selected(
            &contract,
            &CellRoleEncoderV1(&ports.enc),
            &mut sender,
            step.clone(),
            || {
                tick += 1;
                tick
            },
            approved,
        );
        assert_eq!(
            sent,
            Err(CellExecutionError::Backend(NeuronModelError::Indeterminate))
        );
        assert_eq!(sender.calls, 1);
        assert_eq!(checked(child.snapshot(&step.scope)).revision, 1);
        let held = sender.held;
        drop(child);
        drop(source);
        drop(owner);
        if let Some((request, receipt)) = held {
            let unchanged = checked(fs::read(CONTROL));
            publication_gap();
            assert_eq!(checked(fs::read(CONTROL)), unchanged);
            publish(request, receipt);
        } else {
            assert_eq!(action, "unresolved");
        }
        return;
    }
    let original = checked(fs::read(CONTROL));
    let mut reader = recovery::LocalReadback {
        control_pin: Digest32::of_bytes(&original),
        principal: step.scope.principal_digest,
        semantic,
        epoch: b[MEMORY].writer_epoch,
        read_request: None,
        read_receipt: None,
    };
    let mut policy = false;
    let mut clocks = 0;
    let result = link.recover_selected(
        &contract,
        &recovery::TraceInput,
        &mut reader,
        step.clone(),
        || {
            clocks += 1;
            90
        },
        |s, c, q| {
            policy = true;
            approved(s, c, q)
        },
    );
    assert_eq!(checked(fs::read(CONTROL)), original);
    match action {
        "wait" => {
            assert_eq!(result, Err(CellExecutionError::InferencePending));
            assert_eq!(
                link.host_progress(&contract),
                Err(CellExecutionError::InferencePending)
            );
            assert_eq!(checked(child.snapshot(&step.scope)).revision, 1);
            assert!(policy && reader.read_request.is_some() && reader.read_receipt.is_none());
        }
        "complete" | "retry" | "pin" => {
            let receipt = checked(checked(result).ok_or("current decision"));
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(receipt, checked(child.witnessed_step(&step)).receipt);
            assert_eq!(
                (
                    receipt.cost.queue_age_micros,
                    receipt.cost.model_latency_micros
                ),
                (4, 20)
            );
            assert_eq!(checked(child.snapshot(&step.scope)).revision, 2);
            assert!(policy);
            let fresh = action == "complete";
            assert_eq!(reader.read_request.is_some(), fresh);
            assert_eq!(reader.read_receipt.is_some(), fresh);
            assert_eq!(clocks > 0, fresh);
            if action == "pin" {
                remember(&child, &step, "fraction.commit")
            }
        }
        "stopped" => {
            assert_eq!(result, Ok(None));
            assert!(!policy && reader.read_request.is_none() && reader.read_receipt.is_none());
            assert_eq!(clocks, 0);
        }
        _ => panic!("unexpected recovery step"),
    }
    println!(
        "READBACK261 stage={action} policy={policy} control={} terminal={}",
        reader.read_request.is_some(),
        reader.read_receipt.is_some()
    );
}

#[test]
fn unresolved_control_holds_and_a_source_change_does_not_resume_it() {
    scenario(
        &selector(WAIT_CASE),
        "host-unresolved",
        &[
            "host-select",
            "host-file",
            "host-first",
            "host-second",
            "host-control-unresolved",
            "host-control-wait",
            "host-refresh",
            "host-control-stopped",
        ],
    );
}

#[test]
fn selected_control_readback_commits_once_then_closes() {
    scenario(
        &selector("selected_control_readback_commits_once_then_closes"),
        "host-observed",
        &[
            "host-select",
            "host-file",
            "host-first",
            "host-second",
            "host-control-capture",
            "host-control-complete",
            "host-control-retry",
            "host-control-pin",
            "host-follow",
            "host-use",
            "retire-source",
            "host-control-stopped",
            "host-close-memory",
            "host-close-peer",
            "host-archived",
        ],
    );
}

#[path = "cell_local_worker_tests.rs"]
mod worker;
