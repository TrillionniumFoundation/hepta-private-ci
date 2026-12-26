use super::super::Assignment;
use super::super::InferenceRequest;
use super::super::Reservation;
use super::*;
use crate::NeuronFeatureTerminalStatusV1;
use crate::verify_neuron_feature_receipt_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

// Read through the owning handle so Windows file locks remain in force.
// Restore its cursor before returning to the live journal writer.
fn journal_bytes(mut file: &std::fs::File) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;

    let position = file.stream_position()?;
    file.rewind()?;
    let mut bytes = Vec::new();
    let read_result = file.read_to_end(&mut bytes);
    let restore_result = file.seek(SeekFrom::Start(position));
    read_result?;
    restore_result?;
    Ok(bytes)
}

static NEXT: AtomicU64 = AtomicU64::new(0);
const Q: i64 = 1 << 24;

pub(super) fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    result.unwrap_or_else(|error| panic!("{error:?}"))
}

pub(super) fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) struct Fixture(pub(super) PathBuf);

impl Fixture {
    pub(super) fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-feature-request-journal-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&path));
        Self(path.join("control"))
    }

    pub(super) fn open(&self) -> DurableInferenceControl {
        checked(DurableInferenceControl::open(
            &self.0, /*capacity*/ 2048,
        ))
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(self.0.parent().expect("fixture parent"));
    }
}

pub(super) fn request(name: &str) -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: checked(StableId::new(name)),
        generation: checked(Generation::new(/*value*/ 1)),
        model_id: checked(StableId::new("selected-model")),
        encoder_digest: d("encoder"),
        head_digest: d("head"),
        weights_digest: d("weights"),
        input_digest: d("source-bound-input"),
        feature_vector_q24: vec![Q, Q / 2],
        expected_output_width: 2,
    }
}

pub(super) fn runtime() -> NeuronModelRuntimeTupleV1 {
    NeuronModelRuntimeTupleV1 {
        model_id: checked(StableId::new("selected-model")),
        model_manifest_digest: d("manifest"),
        weights_digest: d("weights"),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
    }
}

pub(super) fn observation(request: &NeuronFeatureRequestV1) -> NeuronFeatureObservationV1 {
    NeuronFeatureObservationV1 {
        encoder_digest: request.encoder_digest,
        head_digest: request.head_digest,
        drive_q24: request.feature_vector_q24.iter().map(|x| x / 2).collect(),
        prediction_q24: vec![0; 2],
        observed_memory_bytes: 4096,
        transient_allocation_bytes: 64,
        queue_age_micros: 7,
        latency_micros: 19,
        status: NeuronFeatureTerminalStatusV1::Succeeded,
    }
}

pub(super) fn assign(
    control: &mut DurableInferenceControl,
    request: &NeuronFeatureRequestV1,
) -> Result<(), Error> {
    let id = request.request_id.as_str();
    let submitted = control.submit(
        /*now_ms*/ 10,
        InferenceRequest {
            request_id: id.to_string(),
            principal_id: "principal".into(),
            model_digest: runtime().model_manifest_digest.to_string(),
            payload_digest: checked(neuron_feature_request_digest_v1(request)).to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: d(id).to_string(),
        },
    )?;
    let reserved = control.reserve(
        /*now_ms*/ 10,
        id,
        submitted.revision,
        Reservation {
            reservation_id: format!("reservation:{id}"),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: 100,
        },
    )?;
    control.assign(
        id,
        reserved.revision,
        Assignment {
            worker_id: "worker".into(),
            worker_generation: 1,
            assignment_digest: d("assignment").to_string(),
        },
    )?;
    Ok(())
}

#[test]
fn existing_journal_reopens_exact_full_numeric_receipt_without_changing_reservation() {
    let fixture = Fixture::new();
    let req = request("run");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    let legacy = control.get("run").cloned();
    drop(control);
    let mut control = fixture.open();
    assert_eq!(control.get("run").cloned(), legacy);
    checked(control.begin_neuron_feature_request(/*now_ms*/ 10, req.clone(), runtime()));
    let receipt =
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    checked(verify_neuron_feature_receipt_v1(&req, &receipt));
    assert_eq!(receipt.drive_q24, vec![Q / 2, Q / 4]);
    let bytes = checked(journal_bytes(&control.file));
    assert_eq!(
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req))),
        receipt
    );
    assert_eq!(checked(journal_bytes(&control.file)), bytes);
    drop(control);
    let control = fixture.open();
    assert_eq!(
        checked(control.neuron_feature_request_record(&req)),
        Some(&NeuronFeatureJournalRecordV1 {
            request: req.clone(),
            runtime: runtime(),
            receipt: Some(receipt),
        })
    );
    assert_eq!(control.get("run").cloned(), legacy);
    assert_eq!(checked(journal_bytes(&control.file)), bytes);
}

#[test]
fn pending_reopen_and_changed_identity_cannot_create_a_second_intent() {
    let fixture = Fixture::new();
    let req = request("pending");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature_request(/*now_ms*/ 10, req.clone(), runtime()));
    assert!(DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048).is_err());
    drop(control);
    let mut control = fixture.open();
    let bytes = checked(journal_bytes(&control.file));
    assert_eq!(
        control.begin_neuron_feature_request(/*now_ms*/ 10, req.clone(), runtime()),
        Err(Error::Conflict)
    );
    let mut changed = req.clone();
    changed.weights_digest = d("latest");
    assert_eq!(
        control.neuron_feature_request_record(&changed),
        Err(Error::Conflict)
    );
    let mut unknown = observation(&req);
    unknown.status = NeuronFeatureTerminalStatusV1::Indeterminate;
    assert_eq!(
        control.record_neuron_feature_observation(&req, runtime(), unknown),
        Err(Error::TerminalObservationMissing)
    );
    assert_eq!(
        checked(control.neuron_feature_request_record(&req))
            .expect("pending")
            .receipt,
        None
    );
    assert_eq!(checked(journal_bytes(&control.file)), bytes);
}

#[test]
fn mismatched_binding_or_actual_output_fails_before_append() {
    let fixture = Fixture::new();
    let req = request("bound");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    let bytes = checked(journal_bytes(&control.file));
    let mut changed = req.clone();
    changed.feature_vector_q24[0] += 1;
    assert_eq!(
        control.begin_neuron_feature_request(/*now_ms*/ 10, changed, runtime()),
        Err(Error::Conflict)
    );
    assert_eq!(checked(journal_bytes(&control.file)), bytes);
    checked(control.begin_neuron_feature_request(/*now_ms*/ 10, req.clone(), runtime()));
    let bytes = checked(journal_bytes(&control.file));
    let mut wrong_runtime = runtime();
    wrong_runtime.device_digest = d("different-device");
    assert_eq!(
        control.record_neuron_feature_observation(&req, wrong_runtime, observation(&req)),
        Err(Error::Conflict)
    );
    let mut invalid = observation(&req);
    invalid.drive_q24[0] = 8 * Q + 1;
    assert!(
        control
            .record_neuron_feature_observation(&req, runtime(), invalid)
            .is_err()
    );
    assert_eq!(checked(journal_bytes(&control.file)), bytes);
}

#[test]
fn cold_replay_rebuilds_the_receipt_and_rejects_a_changed_digest_or_partial_tail() {
    let fixture = Fixture::new();
    let req = request("verified");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature_request(/*now_ms*/ 10, req.clone(), runtime()));
    let receipt =
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    drop(control);
    let text = checked(fs::read_to_string(&fixture.0));
    checked(fs::write(
        &fixture.0,
        text.replace(&receipt.receipt_digest.to_string(), &d("wrong").to_string()),
    ));
    assert!(DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048).is_err());
    checked(fs::write(&fixture.0, format!("{text}{JOURNAL_PREFIX}{{")));
    assert!(DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048).is_err());
}

#[test]
fn pending_receipt_budget_is_protected_from_other_appends_and_released_by_result() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let mut pending = 0;
    for index in 0..2048 {
        let req = request(&format!("budget:{index}"));
        match assign(&mut control, &req) {
            Ok(()) => (),
            Err(Error::CapacityExceeded) => break,
            Err(error) => panic!("{error:?}"),
        }
        match control.begin_neuron_feature_request(/*now_ms*/ 10, req, runtime()) {
            Ok(()) => pending += 1,
            Err(Error::CapacityExceeded) => break,
            Err(error) => panic!("{error:?}"),
        }
    }
    assert!(pending > 0 && pending < 2048);
    let bytes = checked(journal_bytes(&control.file));
    // Blank lines are valid legacy journal content. The common append path must
    // reject their growth while complete pending receipts own this space.
    let remaining = super::super::MAX_JOURNAL_BYTES
        - control.journal_bytes
        - checked(control.all_reserved_bytes());
    let growth = "\n".repeat(remaining as usize + 1);
    assert_eq!(control.append(&growth), Err(Error::CapacityExceeded));
    assert_eq!(checked(journal_bytes(&control.file)), bytes);
    let req = request("budget:0");
    checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    checked(control.append(&growth));
    drop(control);
    let reopened = fixture.open();
    assert!(
        checked(reopened.neuron_feature_request_record(&req))
            .expect("record")
            .receipt
            .is_some()
    );
}

#[cfg(unix)]
#[test]
fn failed_real_file_write_poison_fences_readback_until_reopen() {
    let fixture = Fixture::new();
    let req = request("uncertain");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature_request(/*now_ms*/ 10, req.clone(), runtime()));
    control.file = checked(std::fs::File::open(&fixture.0));
    checked(control.file.try_lock());
    assert!(
        control
            .record_neuron_feature_observation(&req, runtime(), observation(&req))
            .is_err()
    );
    assert_eq!(
        control.neuron_feature_request_record(&req),
        Err(Error::WriterUnavailable)
    );
    drop(control);
    let reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_request_record(&req))
            .expect("pending")
            .receipt,
        None
    );
}

#[test]
fn journal_snapshot_preserves_bytes_cursor_and_writer_exclusion() {
    use std::io::Seek;

    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(assign(&mut control, &request("snapshot")));
    let position = checked(control.file.stream_position());
    let bytes = checked(journal_bytes(&control.file));
    assert!(!bytes.is_empty());
    assert_eq!(checked(control.file.stream_position()), position);
    assert!(matches!(
        DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048),
        Err(Error::WriterUnavailable)
    ));
    drop(control);
    assert_eq!(checked(fs::read(&fixture.0)), bytes);
}
