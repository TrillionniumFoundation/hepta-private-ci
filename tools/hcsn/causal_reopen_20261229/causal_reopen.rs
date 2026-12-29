//! Child of causal_registered::worker. Uses only this unit-test executable.
use super::*;
use crate::CellDecisionReceiptV1;
use std::io::Write;
use std::process::{self, Command};

const CASE: &str = "causal_registered::worker::reopen::registered_process_reopen";
const CHILD: &str = "HCSN_REGISTERED_REOPEN_CHILD_V1";
const ADMITTED: i32 = 71;
const RESPONDED: i32 = 72;
const MEASURED: i32 = 73;
const COMMITTED: i32 = 74;

// Lossless for this fixture's successful DENY_ALL responses. Runtime and head
// metadata are fixed by the registered definition. Preserve all four original
// identities and the actual observed channels. Never re-run the model on read.
#[derive(serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Saved {
    request: String,
    runtime: String,
    output: String,
    receipt: String,
    drive: [i64; 8],
    prediction: [i64; 8],
    memory: u64,
    transient: u64,
    queue: u64,
    latency: u64,
}

impl Saved {
    fn persist(name: &str, r: &NeuronFeatureReceiptV1) {
        assert_eq!(r.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(r.status, NeuronFeatureTerminalStatusV1::Succeeded);
        let wire = Self {
            request: r.request_digest.to_string(),
            runtime: r.runtime_tuple_digest.to_string(),
            output: r.output_digest.to_string(),
            receipt: r.receipt_digest.to_string(),
            drive: checked(r.drive_q24.as_slice().try_into()),
            prediction: checked(r.prediction_q24.as_slice().try_into()),
            memory: r.observed_memory_bytes,
            transient: r.transient_allocation_bytes,
            queue: r.queue_age_micros,
            latency: r.latency_micros,
        };
        let mut out = checked(OpenOptions::new().create_new(true).write(true).open(name));
        checked(out.write_all(&checked(serde_json::to_vec(&wire))));
        checked(out.sync_all());
    }

    fn decode(
        bytes: &[u8], c: &NeuronRuntimeConfigV1, request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let w: Self = serde_json::from_slice(bytes).map_err(|_| NeuronModelError::Rejected)?;
        let parse = |s: &str| s.parse::<Digest32>().map_err(|_| NeuronModelError::Rejected);
        let r = NeuronFeatureReceiptV1 {
            request_digest: parse(&w.request)?,
            runtime_tuple: NeuronModelRuntimeTupleV1 {
                model_id: c.model_id.clone(),
                model_manifest_digest: c.model_manifest_digest,
                weights_digest: c.weights_digest,
                tokenizer_digest: c.tokenizer_digest,
                preprocessor_digest: c.preprocessor_digest,
                quantization_digest: c.quantization_digest,
                runtime_digest: c.runtime_digest,
                device_digest: c.device_digest,
            },
            runtime_tuple_digest: parse(&w.runtime)?,
            encoder_digest: c.encoder_digest,
            head_digest: c.head_digest,
            output_digest: parse(&w.output)?,
            drive_q24: w.drive.to_vec(),
            prediction_q24: w.prediction.to_vec(),
            observed_memory_bytes: w.memory,
            transient_allocation_bytes: w.transient,
            queue_age_micros: w.queue,
            latency_micros: w.latency,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
            receipt_digest: parse(&w.receipt)?,
            authority: AuthorityPosture::DENY_ALL,
        };
        verify_neuron_feature_receipt_v1(request, &r).map_err(|_| NeuronModelError::Rejected)?;
        Ok(r)
    }
}

struct ChildPort<'a> {
    replay: Replay<'a>,
    frame: &'a Frame,
    first: bool,
    cut: i32,
}

impl NeuronInferenceControlPort for ChildPort<'_> {
    fn execute_feature(
        &mut self, request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let r = self.replay.execute_feature(request)?;
        assert_eq!(r.output_digest.to_string(), self.frame.feature);
        Saved::persist(if self.first { "first" } else { "second" }, &r);
        if !self.first && self.cut == RESPONDED {
            process::exit(RESPONDED); // No host queue measurement persisted yet.
        }
        Ok(r)
    }
}

struct ReadOnly<'a> {
    runtime: &'a NeuronRuntimeConfigV1,
    response: Option<&'a [u8]>,
    calls: usize,
}

impl CellInferenceReadbackPortV1 for ReadOnly<'_> {
    fn read_feature(
        &mut self, request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.calls += 1;
        self.response.map(|b| Saved::decode(b, self.runtime, request)).transpose()
    }
}

fn initial(packet: &Packet, g: usize) -> [i64; 8] {
    if g == 0 { [0; 8] } else { forecast(&packet.frames[1]) }
}

fn child(packets: &[Packet; 4], args: &str) -> ! {
    let (case, dir) = args.split_once(':').expect("child case");
    let (index, cut) = case.split_once(',').expect("child coordinates");
    let index = checked(index.parse::<usize>());
    let cut = checked(cut.parse::<i32>());
    assert!(index < 8 && (ADMITTED..=COMMITTED).contains(&cut));
    let root = checked(std::env::current_dir());
    let tmp = checked(std::env::temp_dir().canonicalize());
    assert_eq!(root.parent(), Some(tmp.as_path()));
    assert!(dir.starts_with("registered-cell-"));
    assert_eq!(root.file_name().and_then(|s| s.to_str()), Some(dir));
    assert_eq!(checked(fs::read_dir(&root)).count(), 0);
    let files = Files(root);
    let (packet, g) = (&packets[index/2], index%2);
    let spec = partition(packet, g, d("reopen-fixture"));
    let def = &spec.definition;
    let mut owner = checked(files.open(&spec));
    let mut prior = initial(packet, g);
    for t in 2*g..2*g+2 {
        let first = t % 2 == 0;
        let frame = &packet.frames[t];
        let (req, encoder) = frame_input(&spec, t, frame, &prior);
        let now = req.monotonic_micros;
        let step = checked(enter_cell_step(def, &owner, &encoder, req, now));
        let CellStepEntryV1::Ready(prepared) = step else { panic!("early replay") };
        let mut port = ChildPort {
            replay: Replay {
                runtime: &def.runtime, expected: &encoder, saved: None,
                lose_reply: false, reads: 0,
            },
            frame, first, cut,
        };
        let mut clock = now;
        let inferred = checked(infer_cell_with_clock(*prepared, &mut owner, &mut port, || {
            clock += 1;
            if !first && cut == ADMITTED && clock == now+2 {
                process::exit(ADMITTED); // Admission synced, before dispatch.
            }
            clock
        }));
        if !first && cut == MEASURED {
            process::exit(MEASURED); // Cost persisted, decision still absent.
        }
        let proposal = checked(decide_cell(inferred, now+4));
        let receipt = checked(commit_cell_step(&mut owner, proposal, now+5));
        assert_eq!(receipt.model_output_digest.to_string(), frame.model);
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        if !first && cut == COMMITTED {
            process::exit(COMMITTED); // Owner committed, caller has no reply.
        }
        prior = forecast(frame);
    }
    panic!("missed interruption");
}

struct Scratch(Files);

impl Drop for Scratch {
    fn drop(&mut self) {
        for name in ["first", "second"] {
            let _ = fs::remove_file(self.0.0.join(name));
        }
        // Files then removes its own journal, witness and temporary directory.
    }
}

fn run_child(files: &Files, index: usize, cut: i32) {
    let dir = files.0.file_name().and_then(|s| s.to_str()).expect("temporary directory");
    let output = checked(Command::new(checked(std::env::current_exe()))
        .args(["--exact", CASE, "--test-threads=1", "--nocapture"])
        .current_dir(&files.0)
        .env(CHILD, format!("{index},{cut}:{dir}"))
        .output());
    assert_eq!(output.status.code(), Some(cut), "{}\n{}",
        String::from_utf8_lossy(&output.stdout), String::from_utf8_lossy(&output.stderr));
}

fn check_parent(packet: &Packet, index: usize, cut: i32) -> Option<CellDecisionReceiptV1> {
    let temp = Scratch(Files::fresh());
    let files = &temp.0;
    run_child(files, index, cut);
    let g = index%2;
    let spec = partition(packet, g, d("reopen-fixture"));
    let def = &spec.definition;
    let mut owner = checked(files.open(&spec));
    let image = files.image();
    let t = 2*g+1;
    let first = &packet.frames[t-1];
    let frame = &packet.frames[t];
    let (prev_req, prev_encoder) = frame_input(&spec, t-1, first, &initial(packet, g));
    let replay = checked(enter_cell_step(def, &owner, &prev_encoder, prev_req, 80));
    let CellStepEntryV1::Replayed(prev) = replay else { panic!("lost predecessor") };
    assert_eq!(prev.model_output_digest.to_string(), first.model);
    let prior = forecast(first);
    let (req, encoder) = frame_input(&spec, t, frame, &prior);
    let now = req.monotonic_micros;
    let pending = checked(owner.pending_inference(&req.scope));
    let second = files.0.join("second");
    assert_eq!(second.exists(), cut != ADMITTED);
    if cut != COMMITTED {
        let saved = pending.as_ref().expect("missing admission");
        assert_eq!(saved.host_queue_age_micros, (cut == MEASURED).then_some(1));
        assert!(matches!(
            enter_cell_step(def, &owner, &encoder, req.clone(), now+3),
            Err(CellExecutionError::InferencePending)
        ));
        if cut != MEASURED {
            let mut port = ReadOnly { runtime: &def.runtime, response: None, calls: 0 };
            assert!(matches!(
                recover_cell_inference(def, &owner, &encoder, req.clone(), &mut port, now+3),
                Err(CellExecutionError::UnmeasuredQueueCost)
            ));
            assert_eq!(port.calls, 0);
            // Independent inspection of the fixture file after the host refusal.
            if cut == RESPONDED {
                let feature = crate::cell_inference::feature_request(&saved.model_request);
                let raw = checked(Saved::decode(&checked(fs::read(second)), &def.runtime, &feature));
                assert_eq!(raw.output_digest.to_string(), frame.feature);
            }
            assert_eq!(checked(owner.pending_inference(&req.scope)), pending);
            assert_eq!(files.image(), image);
            return None;
        }
        let good = checked(fs::read(&second));
        let stale = checked(fs::read(files.0.join("first")));
        let mut changed: Saved = checked(serde_json::from_slice(&good));
        changed.drive[0] ^= 1;
        let altered = checked(serde_json::to_vec(&changed));
        for bytes in [None, Some(&stale[..]), Some(&good[..good.len()-1]), Some(&altered[..])] {
            let mut ro = ReadOnly { runtime: &def.runtime, response: bytes, calls: 0 };
            let outcome = recover_cell_inference(def, &owner, &encoder, req.clone(), &mut ro, now+3);
            if bytes.is_none() {
                assert!(matches!(outcome, Err(CellExecutionError::InferencePending)));
            } else {
                assert!(matches!(outcome, Err(CellExecutionError::Backend(NeuronModelError::Rejected))));
            }
            assert_eq!(ro.calls, 1);
            assert_eq!(checked(owner.pending_inference(&req.scope)), pending);
            assert_eq!(files.image(), image);
        }
        let mut ro = ReadOnly { runtime: &def.runtime, response: Some(&good), calls: 0 };
        let step = checked(recover_cell_inference(def, &owner, &encoder, req.clone(), &mut ro, now+3));
        assert_eq!(ro.calls, 1);
        let proposal = checked(decide_cell(step, now+4));
        let accepted = checked(commit_cell_step(&mut owner, proposal, now+5));
        assert_eq!(accepted.model_output_digest.to_string(), frame.model);
        assert_ne!(files.image(), image);
    } else {
        assert!(pending.is_none());
        assert_eq!(files.image(), image);
    }
    let final_image = files.image();
    drop(owner);
    let owner = checked(files.open(&spec));
    assert!(checked(owner.pending_inference(&req.scope)).is_none());
    let retry = checked(enter_cell_step(def, &owner, &encoder, req.clone(), 80));
    let CellStepEntryV1::Replayed(receipt) = retry else { panic!("attempted redispatch") };
    assert_eq!(receipt.checkpoint_before, prev.checkpoint_after);
    assert_eq!(receipt.model_output_digest.to_string(), frame.model);
    assert_eq!(receipt.representation.drive_q24.as_slice(), &frame.scores[..8]);
    assert_eq!(receipt.representation.prediction_q24.as_slice(), prior.as_slice());
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(receipt.cost.queue_age_micros, 4);
    let witnessed = checked(owner.witnessed_checkpoint(
        &req.scope, &req.operation_id, receipt.semantic_request_digest,
    ));
    assert_eq!(witnessed.receipt, *receipt);
    assert_eq!(files.image(), final_image);
    Some(*receipt)
}

#[test]
fn registered_process_reopen() {
    assert_eq!(Digest32::of_bytes(DATA).to_string(), PIN);
    let packets: [Packet; 4] = checked(serde_json::from_slice(DATA));
    if let Some(value) = std::env::var_os(CHILD) {
        child(&packets, value.to_str().expect("child case"));
    }
    for index in 0..8 {
        let packet = &packets[index/2];
        assert!(check_parent(packet, index, ADMITTED).is_none());
        assert!(check_parent(packet, index, RESPONDED).is_none());
        let recovered = check_parent(packet, index, MEASURED).expect("recovery");
        let committed = check_parent(packet, index, COMMITTED).expect("replay");
        assert_eq!(recovered, committed);
    }
}
