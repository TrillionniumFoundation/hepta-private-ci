//! Synthetic report fixtures over real temporary files; no neural/codec claim.
use super::*;
use serde_json::{Value, json};
use crate::model_worker::{DriverModelHandle, DriverRunObservation, Error, InferenceWorker,
    ModelDriver, ResourceGrant, GenerationWorkerSessionV1};
use codex_hepta_ndu::{GenerationCompletionModelV1, GenerationEmissionV1,
    GenerationCompletionStateV1, GenerationUtilityV1};

fn digest(label: &str) -> String { Digest32::of_bytes(label.as_bytes()).to_string() }
fn setup(path: PathBuf) -> (AudioTextCompletionValidatorV1, InferenceExecutionObservation) {
    let config = GenerationExecutionConfigV1 { session_id: 7, initial_state: 0,
        task_digest: Digest32::of_bytes(b"task"), validator_digest: Digest32::of_bytes(b"profile"),
        initial_observation_digest: Digest32::of_bytes(b"initial") };
    let decision = GenerationExecutionDecisionV1 {
        before: codex_hepta_ndu::GenerationExecutionSnapshotV1 { session_id: 7, version: 0, state: 0,
            remaining_refinements: 0, remaining_units: 9, observation_digest: config.initial_observation_digest },
        version: 1, action: GenerationActionV1::Emit, value: 0.5, cost_units: 2,
    };
    let manifest = manifest();
    let request = request();
    let validator = AudioTextCompletionValidatorV1::for_emit(config, decision, 3,
        &manifest, &request, path).expect("fixture contract");
    let observation = InferenceExecutionObservation { request_id: request.request_id,
        reservation_id: request.reservation_id, worker_generation: 3,
        model_digest: manifest.model_digest, payload_digest: AUDIO_TEXT_PAYLOAD_SHA256_V1.into(),
        status: ExecutionStatus::Succeeded, output_digest: None, consumed_tokens: 32,
        observed_memory_bytes: 1024, terminal_observed: true };
    (validator, observation)
}
fn manifest() -> ModelManifest {
    ModelManifest { model_id: "audio-model".into(), model_digest: digest("model"),
        weights_digest: digest("weights"), tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"), quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"), device_digest: digest("device"), maximum_tokens: 32 }
}
fn request() -> WorkerRequest {
    WorkerRequest { request_id: "audio-request".into(), reservation_id: "audio-reservation".into(),
        model_digest: digest("model"), payload_digest: AUDIO_TEXT_PAYLOAD_SHA256_V1.into(),
        maximum_tokens: 32, deadline_ms: 1000, lease_payload_digest: AUDIO_TEXT_PAYLOAD_SHA256_V1.into(),
        reservation_model_digest: digest("model"), reservation_maximum_tokens: 32, cancelled: false }
}
fn fixture(v: &AudioTextCompletionValidatorV1) -> Value {
    let text = "synthetic text fixture";
    let canvas = [vec![0;8],vec![42;32]].concat();
    let linear = json!({"kind":"linear","input_shape":[1,1,1],"output_shape":[1,1,1],
        "completed":true,"macs":1});
    let conv = json!({"kind":"conv1d","input_shape":[1,1,1],"output_shape":[1,1,1],
        "completed":true,"macs":1,"in_channels":1,"out_channels":1,"groups":1,"kernel_size":[1]});
    let resources = json!({"VmRSS_bytes":1024,"VmHWM_bytes":1024,"ru_maxrss_process_bytes":1024,
        "cuda_allocated":1024,"cuda_reserved":1024,"cuda_peak_allocated":1024,"cuda_peak_reserved":1024});
    let chunks = [json!({
        "schema":"hepta.omni.real-audio-text-request.v1","passed":true,
        "model_revision":"2233ee1ae2aa2b63e00466197afdeea0ca9e0901",
        "seed":20261220,"max_new_tokens":32,"requested_denoising_steps":8,
        "actual_generate_attempts":1,"actual_optimizer_updates":0,"actual_backward_calls":0,
        "audio_input_is_continuous_sensevoice":true,"audio_output_decoder_called":false,
        "image_or_video_output_claimed":false,
        "linear_and_conv_macs_exclude_attention_norm_resample_fbank_softmax_and_quantization":true,
        "non_mac_model_and_preprocessing_operations_in_request_wall":true,
        "request_wall_excludes_final_evidence_write":true,
        "owner_binding":serde_json::from_str::<Value>(&v.binding_json().unwrap()).unwrap(),
    }), json!({
        "owner_checkpoint":{"all_shards_verified":true,"tensor_keys":1260,"audio_keys":921,
            "original_shard_bytes":16075690238_u64,"shards":[
            {"name":"model-00001-of-00004.safetensors","bytes":4992396112_u64,"sha256":"8b35dfdb5e496fd487d09b57b993bfd42726f8883d8b248c72a9c3e4aa623089"},
            {"name":"model-00002-of-00004.safetensors","bytes":4991481280_u64,"sha256":"87ad192520ebda1eb404f566dea689c95d2e3aa52ea7d1bef508419f2a829e18"},
            {"name":"model-00003-of-00004.safetensors","bytes":4828352366_u64,"sha256":"cf26b729c709cfe7d4937b9f8361c079708e8a1bfe8ffa71e85e34e814382b49"},
            {"name":"model-00004-of-00004.safetensors","bytes":1263460480_u64,"sha256":"c1110575f31d68d39ddd890f3935971a2c76d8add5e112b2aad9098d34090d43"}]},
        "owner_text_payload":{"media_type":AUDIO_TEXT_MEDIA_TYPE_V1,"encoding":"utf-8","bytes":text.len(),
            "sha256":digest(text),"semantic_accuracy_evaluated":false,"full_physical_mac":null},
        "input_preparation":{"wav_sha256":"504c3f2eeb5d25fc7a846aefd7f33b093d3aaf4a5f8dbcd01ee75bd8fe44860f",
            "pcm_sha256":"ac8fa95aa43cd70d947a7f7acdf729e85b5074abb8b88800ff35574b3d47eeea",
            "source_rate":24000,"model_rate":16000,"original_pcm_frame_range":[0,24000],
            "input_ids":vec![1;8],"pcm_decode_attempts":1,"resample_attempts":1,"frontend_attempts":1,
            "prompt":"<|im_start|>system\nPlease response the input audio.<|im_end|>\n<|im_start|>user\n\n<|audio|><|im_end|>\n<|im_start|>assistant\n",
            "context_tokens":5,"feature_shape":[1,560],"feature_lengths":[1],
            "audio_indices":[[[0,0,0,0,0]],[[1,2,3,4,5]]]},
        "canvas":canvas,"generated_token_ids":vec![42;32],"generated_token_strings":vec!["t";32],
        "decoded_text":text,"history":[canvas],"remaining_masks":0,"nontext_media_positions":[],
        "linear_calls":vec![linear;479],"conv1d_calls":vec![conv;70],
        "core_calls":[{"kind":"frontend","index":0,"completed":true},
            {"kind":"audio_encoder","index":0,"completed":true,"output_shape":[1,5,512]},{"kind":"audio_projection","index":0,"completed":true,"output_shape":[1,5,3584]},
            {"kind":"lm_head","index":0,"completed":true}],
    }), json!({
        "backbone_calls":[{"index":0,"shape":[1,40,3584],"linear_begin":282,"linear_end":479,"completed":true}],
        "call_counts":{"frontend":1,"audio_encoder":1,"audio_projection":1,"lm_head":1},
        "completed_linear_macs":479,"completed_conv1d_macs":70,"incomplete_operator_calls":0,
        "cleanup_errors":[],"resources_before":resources,"resources_after":resources,
        "request_wall_ns":100,"request_cpu_ns":50,"payload_completion_is_not_asr_accuracy":true,
        "owner_binding_wall_ns":1,"owner_binding_cpu_ns":1,
        "owner_payload_projection_wall_ns":1,"owner_payload_projection_cpu_ns":1,
    })];
    let mut report = serde_json::Map::new();
    for chunk in chunks {
        let Value::Object(fields) = chunk else { unreachable!("fixture object literal"); };
        report.extend(fields);
    }
    Value::Object(report)
}
fn write_report(path: &PathBuf, value: &Value) -> String {
    let mut raw = serde_json::to_vec(value).unwrap(); raw.push(b'\n');
    std::fs::write(path, &raw).unwrap();
    Digest32::of_bytes(&raw).to_string()
}

#[test]
fn audio_report_completion_keeps_payload_identity_and_partial_work() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("AUDIO_REQUEST.json");
    let (mut v, mut o) = setup(path.clone());
    o.output_digest = Some(write_report(&path, &fixture(&v)));
    let decision = v.decision;
    let evidence = v.validate(&decision, &o).unwrap();
    assert_eq!(evidence.interpretation, GenerationWorkerInterpretationV1::Completed);
    let r = v.receipt().unwrap();
    assert_eq!((r.actual_backbone_calls, r.completed_linear_macs, r.completed_conv1d_macs), (1,479,70));
    assert_eq!(r.text_sha256, Digest32::of_bytes(b"synthetic text fixture"));
    assert_eq!(r.text_bytes, 22);
    assert_eq!(r.media_type, AUDIO_TEXT_MEDIA_TYPE_V1);
    assert!(r.full_physical_mac.is_none() && !r.semantic_accuracy_evaluated);
    assert!(v.validation_io().complete && v.validation_io().read_calls_attempted > 0);
    let read = v.validation_io().read_bytes_returned;
    assert!(v.validate(&decision, &o).is_err());
    assert_eq!(v.validation_io().read_bytes_returned, read);
}
fn reject_report(change: fn(&mut Value)) {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("AUDIO_REQUEST.json");
    let (mut v, mut o) = setup(path.clone());
    let mut value = fixture(&v); change(&mut value);
    o.output_digest = Some(write_report(&path, &value));
    let decision = v.decision;
    assert!(v.validate(&decision, &o).is_err());
    assert!(v.receipt().is_none() && !v.validation_io().complete);
    assert!(v.validation_io().error.is_some() && v.validation_io().read_bytes_returned > 0);
}
#[test]
fn audio_report_rejects_foreign_request_and_decision_bindings() {
    for change in [
        (|r: &mut Value| r["owner_binding"]["request_id"] = json!("other")) as fn(&mut Value),
        |r| r["owner_binding"]["worker_generation"] = json!(4),
        |r| r["owner_binding"]["modeled_cost_units"] = json!(1),
        |r| r["owner_binding"]["observation_digest"] = json!(digest("other")),
    ] { reject_report(change); }
}
#[test]
fn audio_report_rejects_incomplete_decoder_media_and_cleanup() {
    for change in [
        (|r: &mut Value| r["generated_token_ids"][0] = json!(151666)) as fn(&mut Value),
        |r| r["generated_token_strings"][0] = json!("<|audio_12|>"),
        |r| r["decoded_text"] = json!(" "),
        |r| r["cleanup_errors"] = json!([{"message":"failed hook removal"}]),
        |r| r["owner_payload_error"] = json!({"message":"projection failed"}),
    ] { reject_report(change); }
}
#[test]
fn audio_report_rejects_changed_input_checkpoint_and_cost_rows() {
    for change in [
        (|r: &mut Value| r["input_preparation"]["pcm_sha256"] = json!(digest("other"))) as fn(&mut Value),
        |r| r["owner_checkpoint"]["shards"][0]["sha256"] = json!(digest("other")),
        |r| r["linear_calls"][0]["macs"] = json!(2),
        |r| { r["conv1d_calls"][0].as_object_mut().unwrap().remove("in_channels"); },
        |r| r["core_calls"][1]["output_shape"] = json!([1,5,3584]),
        |r| r["backbone_calls"][0]["completed"] = json!(false),
    ] { reject_report(change); }
}
#[test]
fn audio_report_rejects_stale_whole_artifact_digest() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("AUDIO_REQUEST.json");
    let (mut v, mut o) = setup(path.clone());
    let value = fixture(&v);
    o.output_digest = Some(write_report(&path, &value));
    let mut bytes = std::fs::read(&path).unwrap(); bytes.push(b' ');
    std::fs::write(&path, bytes).unwrap();
    let decision = v.decision;
    assert_eq!(v.validate(&decision, &o).unwrap_err(), "whole actual report digest");
    assert!(v.receipt().is_none() && v.validation_io().read_bytes_returned > 0);
}
#[cfg(unix)]
#[test]
fn audio_report_reader_rejects_link_oversize_and_duplicate_known_field() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("AUDIO_REQUEST.json");
    let (mut v, mut o) = setup(path.clone());
    let target = dir.path().join("target.json");
    o.output_digest = Some(write_report(&target, &fixture(&v)));
    std::os::unix::fs::symlink(&target, &path).unwrap();
    let decision = v.decision;
    assert!(v.validate(&decision, &o).is_err());
    assert_eq!(v.validation_io().read_bytes_returned, 0);
    std::fs::remove_file(&path).unwrap();
    std::fs::write(&path, vec![b' '; artifact::REPORT_CAP+1]).unwrap();
    let (mut v, o2) = setup(path.clone()); let decision = v.decision;
    let mut o2 = o2; o2.output_digest = o.output_digest.clone();
    assert!(v.validate(&decision, &o2).is_err());
    assert_eq!(v.validation_io().read_bytes_returned, 0);
    let (mut v, mut o) = setup(path.clone());
    let raw = serde_json::to_string(&fixture(&v)).unwrap();
    let raw = format!("{{\"passed\":true,{}", &raw[1..]);
    std::fs::write(&path, raw.as_bytes()).unwrap();
    o.output_digest = Some(Digest32::of_bytes(raw.as_bytes()).to_string());
    let decision = v.decision;
    assert!(v.validate(&decision, &o).is_err());
    assert!(v.receipt().is_none());
}
#[test]
fn audio_report_contract_rejects_refine_cancelled_and_foreign_payload() {
    let dir = tempfile::tempdir().unwrap(); let path = dir.path().join("AUDIO_REQUEST.json");
    let (v, _) = setup(path.clone()); let mut decision = v.decision;
    decision.action = GenerationActionV1::Refine(0);
    assert!(AudioTextCompletionValidatorV1::for_emit(v.config, decision, 3, &manifest(), &request(), path.clone()).is_err());
    let mut r = request(); r.cancelled = true;
    assert!(AudioTextCompletionValidatorV1::for_emit(v.config, v.decision, 3, &manifest(), &r, path.clone()).is_err());
    r = request(); r.payload_digest = digest("different input");
    r.lease_payload_digest = r.payload_digest.clone();
    assert!(AudioTextCompletionValidatorV1::for_emit(v.config, v.decision, 3, &manifest(), &r, path).is_err());
}

struct FileFixtureDriver {
    path: PathBuf,
    runs: std::rc::Rc<std::cell::Cell<u32>>,
}
impl ModelDriver for FileFixtureDriver {
    fn load(&mut self, _manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        Ok(DriverModelHandle { opaque_id: "synthetic-file".into(), observed_memory_bytes: 1024 })
    }
    fn run(&mut self, _handle: &DriverModelHandle, _request: &WorkerRequest)
        -> Result<DriverRunObservation, Error> {
        self.runs.set(self.runs.get()+1);
        let raw = std::fs::read(&self.path).map_err(|e| Error::DriverFailure(e.to_string()))?;
        Ok(DriverRunObservation { terminal_observed: true, succeeded: true,
            output_digest: Some(Digest32::of_bytes(&raw).to_string()),
            consumed_tokens: 32, observed_memory_bytes: 1024 })
    }
    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> { Ok(()) }
}
#[test]
fn audio_report_existing_session_seals_or_stops_without_refunding_modeled_units() {
    // This file driver is exclusively a test fixture. It is not a neural backend.
    for complete in [true, false] {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("AUDIO_REQUEST.json");
        let (mut validator, _) = setup(path.clone());
        let runs = std::rc::Rc::new(std::cell::Cell::new(0));
        let driver = FileFixtureDriver { path: path.clone(), runs: runs.clone() };
        let grant = ResourceGrant { grant_id: "fixture-grant".into(), authority_epoch: 1,
            generation: 3, expires_at_ms: 10000, revoked: false, maximum_models: 1,
            maximum_active_requests: 1, maximum_memory_bytes: 4096, semantic_digest: digest("grant") };
        let mut worker = InferenceWorker::new(0, "fixture-worker".into(), 3, grant, driver).unwrap();
        worker.load_model(0, manifest()).unwrap();
        let model = GenerationCompletionModelV1 { states: vec![GenerationCompletionStateV1 {
            emission: Some(GenerationEmissionV1 { utility: 0.5, cost_units: 2 }), refinements: vec![] }],
            budget_units: 9, horizon: 0, utility: GenerationUtilityV1::ExpectedValue };
        let mut session = GenerationWorkerSessionV1::new(&worker, "audio-model", validator.config, model).unwrap();
        let decision = session.plan().unwrap();
        assert_eq!(decision, validator.decision);
        let mut report = fixture(&validator);
        if !complete { report["remaining_masks"] = json!(1); }
        write_report(&path, &report);
        let result = session.execute(&mut worker, 1, decision, request(), &mut validator);
        assert_eq!(runs.get(), 1);
        assert_eq!(session.snapshot().remaining_units, 7);
        if complete {
            assert!(result.is_ok() && session.completion().is_some() && validator.receipt().is_some());
            assert_eq!(session.phase(), codex_hepta_ndu::GenerationExecutionPhaseV1::Sealed);
        } else {
            assert!(result.is_err() && session.completion().is_none() && validator.receipt().is_none());
            assert_eq!(session.phase(), codex_hepta_ndu::GenerationExecutionPhaseV1::Stopped(
                codex_hepta_ndu::GenerationExecutionStopV1::Failed));
        }
        assert!(session.plan().is_err());
        assert_eq!(runs.get(), 1);
    }
}

fn two_step_fixture(v: &AudioTextCompletionValidatorV1) -> Value {
    let mut r=fixture(v);
    let canvas=r["canvas"].clone();
    r["history"]=json!([canvas.clone(),canvas]);
    r["history"][0][8]=json!(151666); // Earlier post-update states may still have masks.
    r["backbone_calls"].as_array_mut().unwrap().push(json!({
        "index":1,"shape":[1,40,3584],"linear_begin":479,"linear_end":676,"completed":true}));
    let line=r["linear_calls"][0].clone();
    r["linear_calls"].as_array_mut().unwrap().extend(vec![line;197]);
    r["core_calls"].as_array_mut().unwrap().push(json!({"kind":"lm_head","index":1,"completed":true}));
    r["call_counts"]["lm_head"]=json!(2);
    r["completed_linear_macs"]=json!(676);
    r
}
#[test]
fn audio_report_zero_prefix_is_not_prompt_token_identity() {
    let dir=tempfile::tempdir().unwrap(); let path=dir.path().join("AUDIO_REQUEST.json");
    let (mut v,mut o)=setup(path.clone()); let r=two_step_fixture(&v);
    assert_ne!(r["canvas"][0],r["input_preparation"]["input_ids"][0]);
    o.output_digest=Some(write_report(&path,&r));
    let decision=v.decision;
    assert!(v.validate(&decision,&o).is_ok());
}
#[test]
fn audio_report_rejects_prompt_tokens_substituted_for_zero_prefix() {
    reject_report(|r| {r["canvas"][0]=json!(1); r["history"][0][0]=json!(1);});
}
#[test]
fn audio_report_rejects_history_not_final_canvas_and_earlier_prefix_change() {
    reject_report(|r| r["history"][0][39]=json!(43));
    let dir=tempfile::tempdir().unwrap(); let path=dir.path().join("AUDIO_REQUEST.json");
    let (mut v,mut o)=setup(path.clone()); let mut r=two_step_fixture(&v);
    r["history"][0][0]=json!(1);
    o.output_digest=Some(write_report(&path,&r));
    let decision=v.decision;
    assert!(v.validate(&decision,&o).is_err());
}
#[test]
fn audio_report_rejects_linear_frontend_gap_with_valid_row_lengths() {
    reject_report(|r| {r["backbone_calls"][0]["linear_begin"]=json!(281);
                       r["backbone_calls"][0]["linear_end"]=json!(478);});
}
