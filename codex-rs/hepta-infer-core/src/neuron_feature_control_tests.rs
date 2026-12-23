use super::*;
use std::fs;
use std::fs::File;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use crate::NeuronFeatureObservationV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::build_neuron_feature_receipt_v1;
use crate::durable_control::TerminalObservation;

fn prepared(label: &str) -> (PathBuf, DurableInferenceControl, NeuronFeatureRequestV1, NeuronModelRuntimeTupleV1) {
    let nonce = SystemTime::now().duration_since(UNIX_EPOCH).expect("time").as_nanos();
    let path = std::env::temp_dir().join(format!("hepta-feature-owner-{label}-{nonce}.journal"));
    let request = NeuronFeatureRequestV1 {
        request_id: StableId::new("request.1").expect("id"),
        generation: Generation::new(/*value*/ 2).expect("generation"),
        model_id: StableId::new("model.1").expect("id"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        head_digest: Digest32::of_bytes(b"head"),
        weights_digest: Digest32::of_bytes(b"weights"),
        input_digest: Digest32::of_bytes(b"input"),
        feature_vector_q24: vec![1 << 23, -(1 << 22)], expected_output_width: 1,
    };
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: request.model_id.clone(), model_manifest_digest: Digest32::of_bytes(b"manifest"),
        weights_digest: request.weights_digest, tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
        quantization_digest: Digest32::of_bytes(b"quantization"),
        runtime_digest: Digest32::of_bytes(b"runtime"), device_digest: Digest32::of_bytes(b"device"),
    };
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("open");
    owner.submit(/*now_ms*/ 100, InferenceRequest {
        request_id: request.request_id.to_string(), principal_id: "principal.1".to_string(),
        model_digest: runtime.model_manifest_digest.to_string(),
        payload_digest: Digest32::of_bytes(b"worker payload").to_string(),
        maximum_tokens: 128, deadline_ms: 1_000,
        semantic_digest: neuron_feature_request_digest_v1(&request).expect("digest").to_string(),
    }).expect("submit");
    owner.reserve(/*now_ms*/ 100, "request.1", /*expected_revision*/ 1, Reservation {
        reservation_id: "reservation.1".to_string(), quota_units: 100, maximum_tokens: 128,
        authority_epoch: 4, valid_until_ms: 900,
    }).expect("reserve");
    owner.assign("request.1", /*expected_revision*/ 2, Assignment {
        worker_id: "worker.1".to_string(), worker_generation: 2,
        assignment_digest: Digest32::of_bytes(b"assignment").to_string(),
    }).expect("assign");
    (path, owner, request, runtime)
}

fn fresh(owner: &mut DurableInferenceControl, request: &NeuronFeatureRequestV1, runtime: &NeuronModelRuntimeTupleV1) -> NeuronFeaturePermitV1 {
    match owner.begin_neuron_feature(/*now_ms*/ 100, request.clone(), runtime.clone()).expect("begin") {
        NeuronFeatureBeginV1::Fresh(permit) => permit,
        NeuronFeatureBeginV1::Existing(_) => panic!("first admission must be fresh"),
    }
}

fn observation(request: &NeuronFeatureRequestV1, runtime: &NeuronModelRuntimeTupleV1, status: NeuronFeatureTerminalStatusV1) -> NeuronFeatureReceiptV1 {
    let succeeded = status == NeuronFeatureTerminalStatusV1::Succeeded;
    build_neuron_feature_receipt_v1(request, runtime.clone(), NeuronFeatureObservationV1 {
        encoder_digest: request.encoder_digest, head_digest: request.head_digest,
        drive_q24: if succeeded { vec![1 << 22] } else { vec![] },
        prediction_q24: if succeeded { vec![-(1 << 22)] } else { vec![] },
        observed_memory_bytes: 1_024, transient_allocation_bytes: 64,
        queue_age_micros: 7, latency_micros: 83, status,
    }).expect("valid receipt")
}

fn settle_real_usage(owner: &mut DurableInferenceControl, status: RequestState) {
    let record = owner.get("request.1").expect("generic").clone();
    let reservation = record.reservation.expect("reservation");
    let assignment = record.assignment.expect("assignment");
    owner.settle("request.1", record.revision, Digest32::of_bytes(b"usage observation").to_string(), TerminalObservation {
        request_id: record.request.request_id, reservation_id: reservation.reservation_id,
        worker_id: assignment.worker_id, worker_generation: assignment.worker_generation,
        model_digest: record.request.model_digest, payload_digest: record.request.payload_digest,
        terminal_observed: true, terminal_status: Some(status),
        output_digest: (status == RequestState::Completed).then(|| Digest32::of_bytes(b"physical output").to_string()),
        consumed_tokens: 7, usage_units: 19,
    }).expect("separate real usage observation");
}

#[test]
fn full_receipt_reopens_and_readback_does_not_settle_or_append() {
    let (path, mut owner, request, runtime) = prepared("readback");
    let generic = owner.get("request.1").expect("generic").clone();
    let permit = fresh(&mut owner, &request, &runtime);
    let receipt = observation(&request, &runtime, NeuronFeatureTerminalStatusV1::Succeeded);
    let expected = owner.record_neuron_feature(permit, receipt.clone()).expect("record");
    assert_eq!(expected.receipt, Some(receipt));
    assert_eq!(owner.get("request.1"), Some(&generic));
    let bytes = fs::read(&path).expect("journal");
    assert_eq!(owner.neuron_feature_record("request.1").expect("read"), Some(&expected));
    let NeuronFeatureBeginV1::Existing(cached) = owner.begin_neuron_feature(
        /*now_ms*/ 2_000, request.clone(), runtime.clone(),
    ).expect("expired request can read the original observation") else { panic!("redispatch") };
    assert_eq!(cached, expected);
    assert_eq!(fs::read(&path).expect("journal"), bytes);
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
    assert_eq!(reopened.neuron_feature_record("request.1").expect("read"), Some(&expected));
    assert_eq!(reopened.get("request.1"), Some(&generic));
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn pending_never_redispatches_and_old_owner_permit_cannot_survive_reopen() {
    let (path, mut owner, request, runtime) = prepared("pending");
    let permit = fresh(&mut owner, &request, &runtime);
    let pending = owner.neuron_feature_record("request.1").expect("read").cloned().expect("pending");
    assert!(matches!(owner.begin_neuron_feature(/*now_ms*/ 100, request.clone(), runtime.clone()), Ok(NeuronFeatureBeginV1::Existing(_))));
    drop(owner);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
    let bytes = fs::read(&path).expect("journal");
    assert!(matches!(reopened.begin_neuron_feature(/*now_ms*/ 100, request.clone(), runtime.clone()), Ok(NeuronFeatureBeginV1::Existing(_))));
    assert_eq!(reopened.record_neuron_feature(permit, observation(&request, &runtime, NeuronFeatureTerminalStatusV1::Succeeded)), Err(Error::Conflict));
    assert_eq!(reopened.neuron_feature_record("request.1").expect("read"), Some(&pending));
    assert_eq!(fs::read(&path).expect("journal"), bytes);
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn cancellation_and_late_success_preserve_intent_after_generic_completion() {
    let (path, mut owner, request, runtime) = prepared("cancel-race");
    let permit = fresh(&mut owner, &request, &runtime);
    owner.cancel("request.1", /*expected_revision*/ 3).expect("cancel intent");
    let receipt = observation(&request, &runtime, NeuronFeatureTerminalStatusV1::Succeeded);
    let expected = owner.record_neuron_feature(permit, receipt.clone()).expect("physical observation");
    assert!(expected.cancelled);
    assert_eq!(expected.receipt, Some(receipt));
    settle_real_usage(&mut owner, RequestState::Completed);
    let generic = owner.get("request.1").expect("generic").clone();
    assert_eq!((generic.state, generic.consumed_tokens, generic.usage_units), (RequestState::Completed, 7, 19));
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
    assert_eq!(reopened.neuron_feature_record("request.1").expect("read"), Some(&expected));
    assert_eq!(reopened.get("request.1"), Some(&generic));
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn direct_cancelled_settlement_latches_intent_without_a_cancel_event() {
    let (path, mut owner, request, runtime) = prepared("settled-cancel");
    let permit = fresh(&mut owner, &request, &runtime);
    let mut expected = owner.record_neuron_feature(permit, observation(&request, &runtime, NeuronFeatureTerminalStatusV1::Succeeded)).expect("record");
    assert!(!expected.cancelled);
    settle_real_usage(&mut owner, RequestState::Cancelled);
    expected.cancelled = true;
    assert_eq!(owner.neuron_feature_record("request.1").expect("read"), Some(&expected));
    let generic = owner.get("request.1").expect("generic").clone();
    assert_eq!((generic.state, generic.consumed_tokens, generic.usage_units), (RequestState::Cancelled, 7, 19));
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
    assert_eq!(reopened.neuron_feature_record("request.1").expect("read"), Some(&expected));
    assert_eq!(reopened.get("request.1"), Some(&generic));
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn mismatched_bindings_and_expired_reservations_never_admit() {
    let (path, mut owner, request, runtime) = prepared("binding");
    let before = fs::read(&path).expect("journal");
    let mut wrong_generation = request.clone();
    wrong_generation.generation = Generation::new(/*value*/ 3).expect("generation");
    let mut wrong_feature = request.clone();
    wrong_feature.feature_vector_q24[0] += 1;
    let mut wrong_manifest = runtime.clone();
    wrong_manifest.model_manifest_digest = Digest32::of_bytes(b"other manifest");
    for (candidate, manifest) in [(wrong_generation, runtime.clone()), (wrong_feature, runtime.clone()), (request.clone(), wrong_manifest)] {
        assert!(matches!(owner.begin_neuron_feature(/*now_ms*/ 100, candidate, manifest), Err(Error::AssignmentMismatch)));
    }
    for now_ms in [0, 900] {
        assert!(matches!(owner.begin_neuron_feature(now_ms, request.clone(), runtime.clone()), Err(Error::InvalidTime)));
    }
    assert_eq!(owner.neuron_feature_record("request.1").expect("read"), None);
    assert_eq!(fs::read(&path).expect("journal"), before);
    drop(owner);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn full_runtime_mismatch_keeps_the_original_pending() {
    let (path, mut owner, request, runtime) = prepared("runtime");
    let permit = fresh(&mut owner, &request, &runtime);
    let pending = owner.neuron_feature_record("request.1").expect("read").cloned().expect("pending");
    let mut wrong_runtime = runtime.clone();
    wrong_runtime.device_digest = Digest32::of_bytes(b"other device");
    let before = fs::read(&path).expect("journal");
    assert_eq!(owner.record_neuron_feature(permit, observation(&request, &wrong_runtime, NeuronFeatureTerminalStatusV1::Succeeded)), Err(Error::AssignmentMismatch));
    assert_eq!(owner.neuron_feature_record("request.1").expect("read"), Some(&pending));
    assert_eq!(fs::read(&path).expect("journal"), before);
    assert!(matches!(owner.begin_neuron_feature(/*now_ms*/ 100, request, runtime), Ok(NeuronFeatureBeginV1::Existing(_))));
    drop(owner);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn unsuccessful_observations_keep_actual_cost_and_do_not_settle_tokens() {
    for status in [NeuronFeatureTerminalStatusV1::Failed, NeuronFeatureTerminalStatusV1::Cancelled, NeuronFeatureTerminalStatusV1::Indeterminate] {
        let (path, mut owner, request, runtime) = prepared("non-success");
        let generic = owner.get("request.1").expect("generic").clone();
        let permit = fresh(&mut owner, &request, &runtime);
        let receipt = observation(&request, &runtime, status);
        let expected = owner.record_neuron_feature(permit, receipt.clone()).expect("record");
        assert_eq!(expected.receipt, Some(receipt));
        assert_eq!(owner.get("request.1"), Some(&generic));
        drop(owner);
        let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
        assert_eq!(reopened.neuron_feature_record("request.1").expect("read"), Some(&expected));
        drop(reopened);
        fs::remove_file(path).expect("cleanup");
    }
}

#[test]
fn uncertain_receipt_write_fences_reads_and_reopens_as_existing_pending() {
    let (path, mut owner, request, runtime) = prepared("io-fence");
    let permit = fresh(&mut owner, &request, &runtime);
    let pending = owner.neuron_feature_record("request.1").expect("read").cloned().expect("pending");
    owner.file = File::open(&path).expect("read-only descriptor forces real write failure");
    assert!(matches!(owner.record_neuron_feature(permit, observation(&request, &runtime, NeuronFeatureTerminalStatusV1::Succeeded)), Err(Error::Io(_))));
    assert_eq!(owner.neuron_feature_record("request.1"), Err(Error::WriterUnavailable));
    drop(owner);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen durable prefix");
    let NeuronFeatureBeginV1::Existing(actual) = reopened.begin_neuron_feature(/*now_ms*/ 100, request, runtime).expect("pending") else { panic!("redispatch") };
    assert_eq!(actual, pending);
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}

#[test]
fn legacy_writes_cannot_spend_the_feature_response_reservation() {
    let (path, mut owner, request, runtime) = prepared("capacity");
    let permit = fresh(&mut owner, &request, &runtime);
    let generic = owner.get("request.1").expect("generic").clone();
    let bytes = fs::read(&path).expect("journal");
    let actual_bytes = owner.journal_bytes;
    // Inject only the bounded journal meter at its limit; avoid allocating a
    // 64 MiB fixture. The legacy command must reject before any durable write.
    owner.journal_bytes = crate::durable_control::MAX_JOURNAL_BYTES - RESPONSE_RESERVE_BYTES - 1;
    assert_eq!(owner.cancel("request.1", /*expected_revision*/ 3), Err(Error::CapacityExceeded));
    assert_eq!(owner.get("request.1"), Some(&generic));
    assert_eq!(fs::read(&path).expect("journal"), bytes);
    owner.journal_bytes = actual_bytes;
    let expected = owner.record_neuron_feature(permit, observation(&request, &runtime, NeuronFeatureTerminalStatusV1::Succeeded)).expect("reserved receipt");
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("reopen");
    assert_eq!(reopened.neuron_feature_record("request.1").expect("read"), Some(&expected));
    drop(reopened);
    fs::remove_file(path).expect("cleanup");
}
