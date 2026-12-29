//! Offline synthetic composition and durable-control interop. No remote runtime.
use c::durable_control as dc;
use codex_hepta_infer_core as c;
#[path = "/modules/composition.rs"]
pub mod composition;
#[path = "/modules/model_worker.rs"]
pub mod model_worker;
use crate::composition as cp;
use crate::model_worker as w;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::cell::Cell;
use std::rc::Rc;

const Q: i64 = 1 << 24;
const MID: &str = "model.local";
const WORKER: &str = "local.runner";
const JOURNAL: &str = "example.journal";
const CELLS: [&str; 2] = ["cell.a", "cell.b"];

fn ok<T, E: std::fmt::Debug>(v: Result<T, E>) -> T {
    v.unwrap_or_else(|e| panic!("positive fixture: {e:?}"))
}

fn h(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn model() -> w::ModelManifest {
    w::ModelManifest {
        model_id: MID.into(),
        model_digest: h("encoder").to_string(),
        weights_digest: h("weights").to_string(),
        tokenizer_digest: h("tokenizer").to_string(),
        preprocessor_digest: h("preprocessor").to_string(),
        quantization_digest: h("quantization").to_string(),
        runtime_digest: h("runtime").to_string(),
        device_digest: h("device").to_string(),
        maximum_tokens: 1,
    }
}

fn runtime(m: &w::ModelManifest) -> c::NeuronModelRuntimeTupleV1 {
    c::NeuronModelRuntimeTupleV1 {
        model_id: ok(StableId::new(MID)),
        model_manifest_digest: ok(m.model_digest.parse()),
        weights_digest: ok(m.weights_digest.parse()),
        tokenizer_digest: ok(m.tokenizer_digest.parse()),
        preprocessor_digest: ok(m.preprocessor_digest.parse()),
        quantization_digest: ok(m.quantization_digest.parse()),
        runtime_digest: ok(m.runtime_digest.parse()),
        device_digest: ok(m.device_digest.parse()),
    }
}

// This driver implements arithmetic only. Both heads use the same two Q24 inputs.
struct Linear(Rc<Cell<usize>>);
impl w::ModelDriver for Linear {
    fn load(&mut self, m: &w::ModelManifest) -> Result<w::DriverModelHandle, w::Error> {
        assert_eq!(m.model_id, MID);
        Ok(w::DriverModelHandle {
            opaque_id: "tiny".into(),
            observed_memory_bytes: 1088,
        })
    }
    fn run(
        &mut self,
        _: &w::DriverModelHandle,
        _: &w::WorkerRequest,
    ) -> Result<w::DriverRunObservation, w::Error> {
        unreachable!("not a text request")
    }
    fn unload(&mut self, handle: w::DriverModelHandle) -> Result<(), w::Error> {
        assert_eq!(handle.opaque_id, "tiny");
        Ok(())
    }
}
impl w::NeuronFeatureDriver for Linear {
    fn run_neuron_features(
        &mut self,
        handle: &w::DriverModelHandle,
        r: &w::NeuronFeatureRequest,
    ) -> Result<w::DriverNeuronFeatureObservation, w::Error> {
        assert_eq!(handle.opaque_id, "tiny");
        self.0.set(self.0.get() + 1);
        let (x, y) = (r.feature_vector_q24[0], r.feature_vector_q24[1]);
        let drive = vec![x + y, x - y];
        let pred = if r.head_digest == h(CELLS[0]).to_string() {
            vec![drive[0], -drive[1]]
        } else {
            assert_eq!(r.head_digest, h(CELLS[1]).to_string());
            vec![drive[1] / 2, drive[0] / 2]
        };
        Ok(w::DriverNeuronFeatureObservation {
            terminal_observed: true,
            succeeded: true,
            encoder_digest: r.encoder_digest.clone(),
            head_digest: r.head_digest.clone(),
            drive_q24: drive,
            prediction_q24: pred,
            observed_memory_bytes: 1088,
            transient_allocation_bytes: 32,
            queue_age_micros: 3,
            latency_micros: 7,
        })
    }
}

fn request(cell: &str, pool: &cp::SharedEncoderPool) -> c::NeuronFeatureRequestV1 {
    let key = ok(pool.key_for_cell(cell));
    let head = ok(pool.head_for_cell(cell));
    c::NeuronFeatureRequestV1 {
        request_id: ok(StableId::new(format!("req.{cell}"))),
        generation: ok(Generation::new(1)),
        model_id: ok(StableId::new(MID)),
        encoder_digest: ok(key.encoder_digest.parse()),
        head_digest: ok(head.head_digest.parse()),
        weights_digest: ok(key.weights_digest.parse()),
        input_digest: h("pair.q24"),
        feature_vector_q24: vec![Q, -Q / 2],
        expected_output_width: 2,
    }
}

fn host_request(r: &c::NeuronFeatureRequestV1, o: &dc::RequestRecord) -> w::NeuronFeatureRequest {
    let s = o.reservation.as_ref().expect("fixture reservation");
    let a = o.assignment.as_ref().expect("fixture assignment");
    assert_eq!(a.worker_generation, r.generation.get());
    assert_eq!(a.worker_id, WORKER);
    assert_eq!(
        o.request.payload_digest,
        ok(c::neuron_feature_request_digest_v1(r)).to_string()
    );
    let mut req = w::NeuronFeatureRequest {
        authorization: w::WorkerRequest {
            request_id: o.request.request_id.clone(),
            reservation_id: s.reservation_id.clone(),
            model_digest: o.request.model_digest.clone(),
            payload_digest: String::new(),
            maximum_tokens: o.request.maximum_tokens,
            deadline_ms: o.request.deadline_ms,
            lease_payload_digest: String::new(),
            reservation_model_digest: o.request.model_digest.clone(),
            reservation_maximum_tokens: s.maximum_tokens,
            cancelled: false,
        },
        encoder_digest: r.encoder_digest.to_string(),
        head_digest: r.head_digest.to_string(),
        weights_digest: r.weights_digest.to_string(),
        input_digest: r.input_digest.to_string(),
        feature_vector_q24: r.feature_vector_q24.clone(),
        expected_output_width: r.expected_output_width,
    };
    let d = w::canonical_neuron_feature_payload_digest(&req);
    req.authorization.payload_digest = d.clone();
    req.authorization.lease_payload_digest = d;
    req
}

fn begin(
    j: &mut dc::DurableInferenceControl,
    r: &c::NeuronFeatureRequestV1,
    m: &c::NeuronModelRuntimeTupleV1,
) {
    let id = r.request_id.as_str();
    let pending = ok(j.submit(
        10,
        dc::InferenceRequest {
            request_id: id.into(),
            principal_id: "fixture".into(),
            model_digest: m.model_manifest_digest.to_string(),
            payload_digest: ok(c::neuron_feature_request_digest_v1(r)).to_string(),
            maximum_tokens: 1,
            deadline_ms: 200,
            semantic_digest: h(id).to_string(),
        },
    ));
    let reserved = ok(j.reserve(
        10,
        id,
        pending.revision,
        dc::Reservation {
            reservation_id: format!("slot.{id}"),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: 200,
        },
    ));
    let assigned = ok(j.assign(
        id,
        reserved.revision,
        dc::Assignment {
            worker_id: WORKER.into(),
            worker_generation: 1,
            assignment_digest: h(&format!("batch.{id}")).to_string(),
        },
    ));
    assert_eq!(assigned.state, dc::RequestState::Assigned);
    ok(j.begin_neuron_feature(10, r.clone(), m.clone()));
}

fn persist(
    j: &mut dc::DurableInferenceControl,
    r: &c::NeuronFeatureRequestV1,
    z: &c::NeuronFeatureReceiptV1,
) {
    ok(c::verify_neuron_feature_receipt_v1(r, z));
    assert_eq!(z.status, c::NeuronFeatureTerminalStatusV1::Succeeded);
    let observed = c::NeuronFeatureObservationV1 {
        encoder_digest: z.encoder_digest,
        head_digest: z.head_digest,
        drive_q24: z.drive_q24.clone(),
        prediction_q24: z.prediction_q24.clone(),
        observed_memory_bytes: z.observed_memory_bytes,
        transient_allocation_bytes: z.transient_allocation_bytes,
        queue_age_micros: z.queue_age_micros,
        latency_micros: z.latency_micros,
        status: z.status,
    };
    let saved = ok(j.record_neuron_feature_observation(r, z.runtime_tuple.clone(), observed));
    assert_eq!(&saved, z);
}

fn finish(
    j: &mut dc::DurableInferenceControl,
    r: &c::NeuronFeatureRequestV1,
    z: &c::NeuronFeatureReceiptV1,
) {
    let id = r.request_id.as_str();
    let o = j.get(id).expect("owner");
    assert_eq!(o.state, dc::RequestState::Assigned);
    let s = o.reservation.as_ref().expect("reserved");
    let a = o.assignment.as_ref().expect("assigned");
    let v = dc::TerminalObservation {
        request_id: id.into(),
        reservation_id: s.reservation_id.clone(),
        worker_id: a.worker_id.clone(),
        worker_generation: a.worker_generation,
        model_digest: o.request.model_digest.clone(),
        payload_digest: z.request_digest.to_string(),
        terminal_observed: true,
        terminal_status: Some(dc::RequestState::Completed),
        output_digest: Some(z.output_digest.to_string()),
        consumed_tokens: 0,
        usage_units: 0,
    };
    let done = ok(j.settle(id, o.revision, z.receipt_digest.to_string(), v));
    assert_eq!(done.state, dc::RequestState::Completed);
}

fn main() {
    let stage = std::env::args().nth(1).expect("phase");
    let mut pool = ok(cp::SharedEncoderPool::new(1, 2));
    let model = model();
    let rt = runtime(&model);
    for (i, cell) in CELLS.iter().enumerate() {
        let entry = cp::CompositionManifestV1::from_model_manifest(
            &model,
            cell.to_string(),
            h("norm").to_string(),
            h(cell).to_string(),
            1024,
            32,
        );
        assert_eq!(ok(pool.attach_manifest(entry)).encoder_loaded, i == 0);
    }
    let key = ok(pool.key_for_cell(CELLS[0]));
    let fan = ok(pool.fanout(&key, &CELLS.map(String::from)));
    assert_eq!(
        (
            fan.active_cells,
            fan.resident_encoders,
            fan.shared_memory_bytes,
            fan.private_head_memory_bytes
        ),
        (2, 1, 1024, 64)
    );
    assert_eq!(ok(pool.total_resident_memory_bytes()), 1088);
    let mut j = ok(dc::DurableInferenceControl::open(JOURNAL, 32));
    let calls = Rc::new(Cell::new(0));
    let mut worker = if stage == "compute" {
        let local = w::ResourceGrant {
            grant_id: "synthetic".into(),
            authority_epoch: 1,
            generation: 1,
            expires_at_ms: 200,
            revoked: false,
            maximum_models: 1,
            maximum_active_requests: 1,
            maximum_memory_bytes: 1136,
            semantic_digest: h("local").to_string(),
        };
        let mut instance = ok(w::InferenceWorker::new(
            10,
            WORKER.into(),
            1,
            local,
            Linear(calls.clone()),
        ));
        assert!(ok(instance.load_model(10, model)).terminal_observed);
        Some(instance)
    } else {
        None
    };
    for cell in CELLS {
        let req = request(cell, &pool);
        let id = req.request_id.as_str();
        if stage == "prepare" {
            begin(&mut j, &req, &rt);
        }
        let rec = ok(j.neuron_feature_record(&req)).expect("persisted request");
        assert_eq!(rec.runtime, rt);
        let o = j.get(id).expect("owner");
        let held = o.revision;
        if stage == "prepare" || stage == "compute" {
            assert_eq!(o.state, dc::RequestState::Assigned);
            assert!(rec.receipt.is_none());
            if stage == "prepare" {
                println!("pending {cell} {held}");
                continue;
            }
            let wreq = host_request(&req, o);
            let wd = wreq.authorization.payload_digest.clone();
            let out = ok(worker
                .as_mut()
                .expect("compute phase")
                .run_neuron_features_receipt(20, MID, wreq));
            assert_eq!(out.runtime_tuple, rt);
            persist(&mut j, &req, &out);
            assert_eq!(j.get(id).expect("assigned").revision, held);
            println!("worker {cell} {wd}");
        }
        let z = ok(j.neuron_feature_record(&req))
            .expect("lookup")
            .receipt
            .clone()
            .expect("stored output");
        ok(c::verify_neuron_feature_receipt_v1(&req, &z));
        assert_eq!(z.status, c::NeuronFeatureTerminalStatusV1::Succeeded);
        assert!(!z.authority.grants_any());
        if stage == "settle" {
            finish(&mut j, &req, &z);
        }
        let owner = j.get(id).expect("bound");
        if stage == "settle" || stage == "read" {
            assert_eq!(owner.state, dc::RequestState::Completed);
            assert_eq!(
                owner.terminal_observation_digest,
                Some(z.receipt_digest.to_string())
            );
        } else {
            assert_eq!(stage, "compute");
        }
        println!(
            "receipt {cell} {} {} {} {} {} {} {} {} {} {} {} {} {}",
            owner.revision,
            z.request_digest,
            z.runtime_tuple_digest,
            z.output_digest,
            z.receipt_digest,
            z.drive_q24[0],
            z.drive_q24[1],
            z.prediction_q24[0],
            z.prediction_q24[1],
            z.observed_memory_bytes,
            z.transient_allocation_bytes,
            z.queue_age_micros,
            z.latency_micros
        );
    }
    if let Some(mut w) = worker {
        assert!(ok(w.unload_model(30, MID)).terminal_observed);
    }
    for cell in CELLS {
        ok(pool.detach_cell(cell));
    }
    assert_eq!(pool.resident_encoder_count(), 0);
    assert_eq!(calls.get(), if stage == "compute" { 2 } else { 0 });
    println!(
        "stage {stage} {} {} {} {}",
        fan.resident_encoders,
        fan.shared_memory_bytes,
        fan.private_head_memory_bytes,
        calls.get()
    );
}
