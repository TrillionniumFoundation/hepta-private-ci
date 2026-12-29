//! Explicit process experiment. Only the incoming, freshly admitted request is
//! eligible for the local test relay. No state restoration dispatches a worker.
use super::*;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde_json::json;
use std::io::Read;
use std::io::Write;

const HEAD: &str = "e6d78695666f3a57168dd688129fcac681e41e37e83125debf51db728124aa4c";
const CATALOG: &str = "9d80f85f3a1ab5003627ec3d46e392c0314f32a69b6e4c9eeb4f53111e5c1fe7";

// The proposal supplies only the delay. This separately selected development
// bundle pins a new fixed qualification head before any child journal exists.
fn profile(packet: &[u8]) -> Trace {
    let mut trace = recipe(packet);
    let r = &mut trace.runtime;
    trace.native.model_digest = checked(HEAD.parse());
    r.head_digest = trace.native.model_digest;
    r.native_config_digest = checked(trace.native.digest());
    r.model_id = id("qualification.trace.cpu");
    r.model_manifest_digest = d(&format!("qualification.trace.cpu/{CATALOG}"));
    r.weights_digest = checked(CATALOG.parse());
    r.tokenizer_digest = d("qualification.no-tokenizer");
    r.preprocessor_digest = r.encoder_digest;
    r.quantization_digest = d("qualification.q24");
    r.runtime_digest = d("qualification.gated-v2");
    r.device_digest = d("qualification.cpu");
    trace.bundle_digest = d(&format!(
        "qualification.bundle/{}/{HEAD}/{CATALOG}",
        trace.bundle_digest
    ));
    trace
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Reply {
    request: String,
    payload: String,
    runtime: String,
    output: String,
    receipt: String,
    drive: [i64; 2],
    prediction: [i64; 2],
    measurements: [u64; 4],
    succeeded: bool,
    authority: bool,
}

struct Relay<'a> {
    inner: Delayed<'a>,
    stage: &'a str,
    prior: i64,
}

impl NeuronInferenceControlPort for Relay<'_> {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let runtime = self.inner.admit(request);
        let owner = &mut self.inner.owner;
        let entry = checked(
            owner
                .get(request.request_id.as_str())
                .ok_or("original owner"),
        );
        let lease = checked(entry.reservation.as_ref().ok_or("original lease"));
        let target = checked(entry.assignment.as_ref().ok_or("original assignment"));
        assert_eq!(entry.state, RequestState::Assigned);
        assert_eq!(
            request.feature_vector_q24,
            vec![if self.stage == "first" { Q } else { 0 }, self.prior]
        );
        assert_eq!(
            target.assignment_digest,
            checked(neuron_feature_request_digest_v1(request)).to_string()
        );
        assert_eq!(target.worker_generation, request.generation.get());
        assert_eq!(entry.request.payload_digest, target.assignment_digest);
        assert_eq!(entry.request.maximum_tokens, lease.maximum_tokens);
        assert!(
            checked(owner.neuron_feature_record(request))
                .is_some_and(|v| v.receipt.is_none() && v.runtime == runtime)
        );
        if self.stage == "wait" {
            return Err(NeuronModelError::Indeterminate);
        }
        let active = json!({
            "request_id":entry.request.request_id, "request_digest":entry.request.payload_digest,
            "principal":entry.request.principal_id, "semantic":entry.request.semantic_digest,
            "input_digest":request.input_digest.to_string(),"feature":request.feature_vector_q24,
            "model":request.model_id.as_str(),"manifest":entry.request.model_digest,
            "encoder":request.encoder_digest.to_string(),"head":request.head_digest.to_string(),
            "catalog":request.weights_digest.to_string(),"width":request.expected_output_width,
            "reservation":lease.reservation_id,"quota":lease.quota_units,"tokens":lease.maximum_tokens,
            "deadline":entry.request.deadline_ms,"valid_until":lease.valid_until_ms,
            "epoch":lease.authority_epoch,"worker":target.worker_id,"generation":target.worker_generation,
        });
        // Retain the owner and its lock while the independent backend runs.
        println!("SEND269 {active}");
        checked(std::io::stdout().flush());
        let mut bytes = Vec::new();
        checked(std::io::stdin().take(4097).read_to_end(&mut bytes));
        assert!(bytes.len() <= 4096);
        let reply: Reply = checked(serde_json::from_slice(&bytes));
        assert!(reply.succeeded && !reply.authority);
        assert_eq!(reply.request, target.assignment_digest);
        assert_ne!(reply.payload, reply.request);
        let [resident, transient, queue, latency] = reply.measurements;
        let physical = NeuronFeatureObservationV1 {
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            drive_q24: reply.drive.to_vec(),
            prediction_q24: reply.prediction.to_vec(),
            observed_memory_bytes: resident,
            transient_allocation_bytes: transient,
            queue_age_micros: queue,
            latency_micros: latency,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt = checked(build_neuron_feature_receipt_v1(
            request,
            runtime.clone(),
            physical.clone(),
        ));
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(receipt.runtime_tuple_digest.to_string(), reply.runtime);
        assert_eq!(receipt.output_digest.to_string(), reply.output);
        assert_eq!(receipt.receipt_digest.to_string(), reply.receipt);
        assert_eq!(
            checked(owner.record_neuron_feature_observation(request, runtime, physical)),
            receipt
        );
        println!("SAVED269 {}", receipt.receipt_digest);
        if self.stage == "commit-later" {
            return Err(NeuronModelError::Indeterminate);
        }
        Ok(receipt)
    }
}

fn export(packet: &[u8]) {
    let first = plan();
    let source = &upstream()[MEMORY];
    let original = prior(source, &first);
    for (name, t) in [("next.json", 65), ("follow.json", 66)] {
        let document = document::Document {
            origin: document_owner("origin", definition_v2()),
            child: document_owner("child", profile(packet)),
            active: d("frontier"),
            retired: d("retired"),
            source_step: source.clone(),
            source_header: original.source_header,
            source_head: original.source_head,
            initial: first.to_vec(),
            next: query("child", MEMORY, t, 0),
        };
        let bytes = checked(document.bytes());
        assert_eq!(
            checked(document::Document::parse(&bytes)).next,
            document.next
        );
        store(name, &bytes);
    }
}

#[test]
#[ignore = "requires the matching, independent worker-host qualification relay"]
fn consume_terminal_then_close() {
    let step = checked(std::env::var("HEPTA_TEST_INFLIGHT_CELL_V1"));
    let phase = step.as_str();
    let cwd = checked(std::env::current_dir());
    assert!(cwd.file_name().is_some_and(|s| {
        s.to_string_lossy()
            .starts_with("hepta-cell-journal-worker-")
    }));
    if phase == "prepare" {
        freeze();
        export(&checked(fs::read("proposal")));
        return;
    }
    if phase == "retire" {
        stage("retire-source");
        return;
    }
    let packet = checked(fs::read("proposal"));
    let left = table("origin", definition_v2());
    let right = table("child", profile(&packet));
    let (a, b) = (pins(&left), pins(&right));
    let origin = open_run("origin", left, false);
    let initial = plan();
    let inputs = upstream();
    let contract = prior(&inputs[MEMORY], &initial);
    let create = phase == "first";
    let next = query("child", MEMORY, 65, 0);
    let following = query("child", MEMORY, 66, 0);
    let command = match phase {
        "first" => &initial[MEMORY],
        "peer" => &initial[PEER],
        "commit-later" | "wait" => &next,
        "follow" => &following,
        _ => panic!("unknown local phase"),
    };
    assert!(checked(selected(&origin, &packet)));
    let approved = |s: &Owner, c: &Owner, q: &CellStepInputV1| {
        let versions = c.version_vector();
        Ok(q == command
            && versions.len() == b.len()
            && versions.iter().zip(&b).all(|((id, digest), pin)| {
                id == &pin.scope.cell_id && digest == &pin.definition_digest
            })
            && selected(s, &packet)?)
    };
    let semantic = checked(canonical_cell_step_request_digest_v1(
        &right[usize::from(phase == "peer")].definition,
        command,
    ));
    let runtime = right[MEMORY].definition.runtime.clone();
    let mut child = open_run("child", right, create);
    let previous = if matches!(phase, "follow" | "commit-later" | "wait") {
        let prior = if phase == "follow" {
            &next
        } else {
            &initial[MEMORY]
        };
        let view = checked(child.witnessed_step(prior));
        let state = checked(
            view.partition_snapshot
                .checkpoint
                .as_ref()
                .ok_or("prior checkpoint"),
        );
        assert_eq!(view.receipt.checkpoint_after, state.digest());
        let value = checked(i64::try_from(raw_state(state) / F));
        assert_ne!(value, 0);
        println!("PRIOR269 {} {value}", state.digest());
        Some((value, view.receipt.checkpoint_after))
    } else {
        None
    };
    let mut link = checked(CellFrontierLinkV1::attach(
        &origin,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    let mut ports = Ports::new();
    let encoder = CellRoleEncoderV1(&ports.enc);
    if phase == "peer" {
        assert_eq!(
            checked(link.host_progress(&contract)),
            State::Initialize(PEER)
        );
        let progress = checked(link.initialize_selected(
            &contract,
            &encoder,
            &mut ports.model,
            || 52,
            approved,
        ));
        assert!(matches!(progress, Progress::Committed { index: PEER, .. }));
        ports.counts(0, 1);
        return;
    }
    let control = match phase {
        "first" => "first.control",
        "follow" => "follow.control",
        _ => CONTROL,
    };
    assert!(!std::path::Path::new(control).exists());
    let mut owner = checked(DurableInferenceControl::open(control, 1));
    let mut relay = Relay {
        inner: Delayed {
            owner: &mut owner,
            profile: &runtime,
            pin: &b[MEMORY],
            semantic,
            run_backend: false,
            held: None,
            calls: 0,
        },
        stage: phase,
        prior: previous.map_or(0, |row| row.0),
    };
    let mut tick = command.monotonic_micros;
    let clock = || {
        tick += 1;
        tick
    };
    let actual = if create {
        assert_eq!(
            checked(link.host_progress(&contract)),
            State::Initialize(MEMORY)
        );
        let progress =
            checked(link.initialize_selected(&contract, &encoder, &mut relay, clock, approved));
        let Progress::Committed {
            index: MEMORY,
            receipt,
        } = progress
        else {
            panic!("first missing")
        };
        *receipt
    } else {
        assert_eq!(checked(link.host_progress(&contract)), State::Continue);
        let sent = link.step_selected(
            &contract,
            &encoder,
            &mut relay,
            command.clone(),
            clock,
            approved,
        );
        if phase != "follow" {
            assert_eq!(
                sent,
                Err(CellExecutionError::Backend(NeuronModelError::Indeterminate))
            );
            assert_eq!(relay.inner.calls, 1);
            assert_eq!(checked(child.snapshot(&command.scope)).revision, 1);
            return;
        }
        checked(checked(sent).ok_or("follow missing"))
    };
    assert_eq!(relay.inner.calls, 1);
    if let Some((_, checkpoint)) = previous {
        assert_eq!(actual.checkpoint_before, checkpoint);
    }
    assert_eq!(actual.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(actual, checked(child.witnessed_step(command)).receipt);
    println!("COMMIT269 {}", actual.checkpoint_after);
}
