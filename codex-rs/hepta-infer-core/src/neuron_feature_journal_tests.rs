use super::super::Assignment;
use super::super::InferenceRequest;
use super::super::Reservation;
use super::super::neuron::NeuronFeatureBindingV1;
use super::super::neuron::NeuronFeatureOwnerContextV1;
use super::*;
use crate::fixture::FixtureValue;
use codex_hepta_types::Generation;
use std::fs;
use std::io::Write;
use std::path::PathBuf;

struct Fixture {
    directory: PathBuf,
    path: PathBuf,
    dispatch: NeuronFeatureDispatchV1,
    request: InferenceRequest,
}

impl Fixture {
    fn new() -> Self {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .fixture_value("time")
            .as_nanos();
        let directory = std::env::temp_dir().join(format!(
            "hepta-legacy-feature-{}-{nonce}",
            std::process::id()
        ));
        fs::create_dir(&directory).fixture_value("private fixture directory");
        let path = directory.join("control.wal");
        let digest = Digest32::of_bytes;
        let request = NeuronFeatureRequestV1 {
            request_id: StableId::new("legacy.feature.1").fixture_value("id"),
            generation: Generation::new(/*value*/ 3).fixture_value("generation"),
            model_id: StableId::new("model.1").fixture_value("id"),
            encoder_digest: digest(b"encoder"),
            head_digest: digest(b"head"),
            weights_digest: digest(b"weights"),
            input_digest: digest(b"input"),
            feature_vector_q24: vec![1 << 20, -(1 << 19)],
            expected_output_width: 2,
        };
        let runtime_tuple = NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(),
            model_manifest_digest: digest(b"manifest"),
            weights_digest: request.weights_digest,
            tokenizer_digest: digest(b"tokenizer"),
            preprocessor_digest: digest(b"preprocessor"),
            quantization_digest: digest(b"quantization"),
            runtime_digest: digest(b"runtime"),
            device_digest: digest(b"device"),
        };
        let model_digest = runtime_tuple.model_manifest_digest.to_string();
        let mut bytes = b"hepta.infer-worker.neuron-feature-request.v1".to_vec();
        bytes.extend_from_slice(model_digest.as_bytes());
        for value in [
            request.encoder_digest,
            request.head_digest,
            request.weights_digest,
            request.input_digest,
        ] {
            bytes.extend_from_slice(value.to_string().as_bytes());
        }
        bytes.extend_from_slice(&(request.feature_vector_q24.len() as u64).to_be_bytes());
        for value in &request.feature_vector_q24 {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(&(request.expected_output_width as u64).to_be_bytes());
        let control_request = InferenceRequest {
            request_id: request.request_id.to_string(),
            principal_id: "principal.1".into(),
            model_digest,
            payload_digest: digest(&bytes).to_string(),
            maximum_tokens: 128,
            deadline_ms: 10_000,
            semantic_digest: digest(b"semantic").to_string(),
        };
        Self {
            directory,
            path,
            dispatch: NeuronFeatureDispatchV1 {
                request,
                runtime_tuple,
                worker_id: StableId::new("worker.1").fixture_value("id"),
                control_revision: 3,
                resource_grant_digest: digest(b"grant"),
                authority_epoch: 4,
                admitted_at_ms: 100,
            },
            request: control_request,
        }
    }

    fn owner(&self) -> DurableInferenceControl {
        let mut control =
            DurableInferenceControl::open(&self.path, /*capacity*/ 32).fixture_value("open");
        // The older empty prefix is reclaimable; the dependent suffix is not.
        control
            .append(&"\n".repeat(8192))
            .fixture_value("historical padding");
        control
            .submit(/*now_ms*/ 100, self.request.clone())
            .fixture_value("submit");
        control
            .reserve(
                /*now_ms*/ 100,
                &self.request.request_id,
                /*expected_revision*/ 1,
                Reservation {
                    reservation_id: "reservation.1".into(),
                    quota_units: 100,
                    maximum_tokens: 128,
                    authority_epoch: 4,
                    valid_until_ms: 11_000,
                },
            )
            .fixture_value("reserve");
        control
            .assign(
                &self.request.request_id,
                /*expected_revision*/ 2,
                Assignment {
                    worker_id: "worker.1".into(),
                    worker_generation: 3,
                    assignment_digest: Digest32::of_bytes(b"assignment").to_string(),
                },
            )
            .fixture_value("assign");
        control
    }

    fn receipt(&self) -> NeuronFeatureReceiptV1 {
        crate::build_neuron_feature_receipt_v1(
            &self.dispatch.request,
            self.dispatch.runtime_tuple.clone(),
            crate::NeuronFeatureObservationV1 {
                encoder_digest: self.dispatch.request.encoder_digest,
                head_digest: self.dispatch.request.head_digest,
                drive_q24: vec![1 << 21, 0],
                prediction_q24: vec![0, 0],
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 2048,
                queue_age_micros: 7,
                latency_micros: 23,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .fixture_value("observed receipt")
    }

    fn observation(&self, receipt: &NeuronFeatureReceiptV1) -> TerminalObservation {
        TerminalObservation {
            request_id: self.request.request_id.clone(),
            reservation_id: "reservation.1".into(),
            worker_id: "worker.1".into(),
            worker_generation: 3,
            model_digest: self.request.model_digest.clone(),
            payload_digest: self.request.payload_digest.clone(),
            terminal_observed: true,
            terminal_status: Some(RequestState::Completed),
            output_digest: Some(receipt.output_digest.to_string()),
            consumed_tokens: 2,
            usage_units: 1,
        }
    }

    fn append_raw(&self, json: serde_json::Value) {
        let mut file = fs::OpenOptions::new()
            .append(true)
            .open(&self.path)
            .fixture_value("append history");
        writeln!(file, "{JOURNAL_PREFIX}{json}").fixture_value("historical frame");
        file.sync_all().fixture_value("sync");
    }

    fn legacy_begin(&self) -> serde_json::Value {
        let request = &self.dispatch.request;
        let runtime = &self.dispatch.runtime_tuple;
        serde_json::json!({
            "kind": "begin",
            "request": { "request_id": request.request_id.to_string(), "generation": 3,
                "model_id": request.model_id.to_string(),
                "digests": [request.encoder_digest.to_string(), request.head_digest.to_string(),
                    request.weights_digest.to_string(), request.input_digest.to_string()],
                "features_q24": request.feature_vector_q24, "output_width": 2 },
            "runtime": { "model_id": runtime.model_id.to_string(),
                "digests": [runtime.model_manifest_digest.to_string(), runtime.weights_digest.to_string(),
                    runtime.tokenizer_digest.to_string(), runtime.preprocessor_digest.to_string(),
                    runtime.quantization_digest.to_string(), runtime.runtime_digest.to_string(), runtime.device_digest.to_string()] },
            "worker_id": "worker.1", "control_revision": 3,
            "grant_digest": self.dispatch.resource_grant_digest.to_string(),
            "authority_epoch": 4, "admitted_at_ms": 100,
        })
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.directory).fixture_value("remove owned fixture");
    }
}

#[test]
fn original_begin_wire_replays_and_full_receipt_survives_compaction() {
    let fixture = Fixture::new();
    drop(fixture.owner());
    fixture.append_raw(fixture.legacy_begin());
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 32)
        .fixture_value("old V1 replay");
    assert_eq!(
        control
            .neuron_feature_record(&fixture.dispatch.request)
            .expect("readback"),
        Some(&NeuronFeatureRecordV1 {
            dispatch: fixture.dispatch.clone(),
            receipt: None
        })
    );
    let receipt = fixture.receipt();
    control
        .record_neuron_feature_receipt(
            &fixture.dispatch.request,
            /*expected_control_revision*/ 3,
            &receipt,
        )
        .fixture_value("complete original receipt");
    control
        .settle(
            &fixture.request.request_id,
            /*expected_revision*/ 3,
            Digest32::of_bytes(b"observed").to_string(),
            fixture.observation(&receipt),
        )
        .fixture_value("settle");
    drop(control);
    let before = fs::read(&fixture.path).fixture_value("journal");
    let offset = before
        .windows(JOURNAL_PREFIX.len())
        .position(|value| value == JOURNAL_PREFIX.as_bytes())
        .fixture_value("dependent suffix");
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 32)
        .fixture_value("reopen settled");
    control.compact_journal().fixture_value("compact prefix");
    drop(control);
    assert!(
        fs::read(&fixture.path)
            .expect("compacted")
            .ends_with(&before[offset..])
    );
    let control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 32)
        .fixture_value("reopen compacted");
    assert_eq!(
        control
            .neuron_feature_record(&fixture.dispatch.request)
            .expect("readback"),
        Some(&NeuronFeatureRecordV1 {
            dispatch: fixture.dispatch.clone(),
            receipt: Some(receipt)
        })
    );
}

#[test]
fn original_api_rejects_repeated_dispatch_and_inconsistent_settlement() {
    let fixture = Fixture::new();
    let mut control = fixture.owner();
    control
        .begin_neuron_feature(fixture.dispatch.clone())
        .fixture_value("intent");
    let retained_bytes = control.journal_bytes;
    assert_eq!(
        control.begin_neuron_feature(fixture.dispatch.clone()),
        Err(Error::Conflict)
    );
    assert_eq!(control.journal_bytes, retained_bytes);
    let mut different = fixture.dispatch.request.clone();
    different.feature_vector_q24[0] += 1;
    assert_eq!(
        control.neuron_feature_record(&different),
        Err(Error::Conflict)
    );
    let receipt = fixture.receipt();
    control
        .record_neuron_feature_receipt(
            &fixture.dispatch.request,
            /*expected_control_revision*/ 3,
            &receipt,
        )
        .fixture_value("receipt");
    let retained_bytes = control.journal_bytes;
    control
        .record_neuron_feature_receipt(
            &fixture.dispatch.request,
            /*expected_control_revision*/ 99,
            &receipt,
        )
        .fixture_value("exact retry");
    assert_eq!(control.journal_bytes, retained_bytes);
    let mut wrong = fixture.observation(&receipt);
    wrong.output_digest = Some(Digest32::of_bytes(b"foreign output").to_string());
    assert_eq!(
        control.settle(
            &fixture.request.request_id,
            /*expected_revision*/ 3,
            Digest32::of_bytes(b"observed").to_string(),
            wrong.clone()
        ),
        Err(Error::Conflict)
    );
    // Bypass the live API to test an inconsistent historical generic settlement.
    let encoded = super::super::encode_event(&super::super::Event::Settle {
        request_id: fixture.request.request_id.clone(),
        expected_revision: 3,
        observation_digest: Digest32::of_bytes(b"observed").to_string(),
        observation: wrong,
    });
    drop(control);
    writeln!(
        fs::OpenOptions::new()
            .append(true)
            .open(&fixture.path)
            .expect("history"),
        "{encoded}"
    )
    .fixture_value("settlement frame");
    assert!(matches!(
        DurableInferenceControl::open(&fixture.path, /*capacity*/ 32),
        Err(Error::Conflict)
    ));
}

#[cfg(unix)]
#[test]
fn both_query_forms_coexist_and_do_not_reuse_legacy_identity() {
    let fixture = Fixture::new();
    let mut control = fixture.owner();
    control
        .begin_neuron_feature(fixture.dispatch.clone())
        .fixture_value("legacy intent");
    let context = NeuronFeatureOwnerContextV1 {
        reservation_id: "reservation.new".into(),
        principal_id: "principal.1".into(),
        owner_revision: 3,
        worker_id: "worker.1".into(),
        worker_generation: 3,
        scope_digest: Digest32::of_bytes(b"scope").to_string(),
        ndu_snapshot_digest: Digest32::of_bytes(b"ndu").to_string(),
        authority_epoch: 4,
        maximum_tokens: 128,
        quota_units: 100,
        deadline_ms: 10_000,
        reservation_valid_until_ms: 11_000,
    };
    let binding = NeuronFeatureBindingV1::new(
        &fixture.dispatch.request,
        &fixture.dispatch.runtime_tuple,
        context.clone(),
    )
    .fixture_value("binding");
    assert_eq!(
        control.reserve_neuron_feature(/*now_ms*/ 100, binding),
        Err(Error::Conflict)
    );
    let mut request = fixture.dispatch.request.clone();
    request.request_id = StableId::new("new.feature.1").fixture_value("id");
    let binding = NeuronFeatureBindingV1::new(&request, &fixture.dispatch.runtime_tuple, context)
        .fixture_value("binding");
    let modern = control
        .reserve_neuron_feature(/*now_ms*/ 100, binding)
        .fixture_value("new reservation");
    let key = request.request_id.to_string();
    assert_eq!(
        control.neuron_feature_record(&key).expect("String lookup"),
        Some(&modern)
    );
    assert_eq!(
        control
            .neuron_feature_record(key.as_str())
            .expect("str lookup"),
        Some(&modern)
    );
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    control
        .compact_journal()
        .fixture_value("compact mixed pending history");
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    drop(control);
    let mut control =
        DurableInferenceControl::open(&fixture.path, /*capacity*/ 32).fixture_value("mixed replay");
    assert_eq!(
        control.neuron_feature_record(&key).expect("modern replay"),
        Some(&modern)
    );
    assert_eq!(
        control
            .neuron_feature_record(&fixture.dispatch.request)
            .expect("legacy replay"),
        Some(&NeuronFeatureRecordV1 {
            dispatch: fixture.dispatch.clone(),
            receipt: None
        })
    );
    let receipt = fixture.receipt();
    control
        .record_neuron_feature_receipt(
            &fixture.dispatch.request,
            /*expected_control_revision*/ 3,
            &receipt,
        )
        .fixture_value("finish retained legacy work");
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserved - MAX_EVENT_BYTES as u64
    );
    assert_eq!(
        control
            .neuron_feature_record(&key)
            .expect("modern reserve unchanged"),
        Some(&modern)
    );
}

#[test]
fn legacy_unknown_fields_and_duplicate_discriminators_reject() {
    let fixture = Fixture::new();
    drop(fixture.owner());
    let before = fs::read(&fixture.path).fixture_value("prefix");
    for key in ["unexpected", "Admit"] {
        let mut frame = fixture.legacy_begin();
        frame[key] = serde_json::json!({});
        fixture.append_raw(frame);
        assert!(matches!(
            DurableInferenceControl::open(&fixture.path, /*capacity*/ 32),
            Err(Error::CorruptJournal(_))
        ));
        fs::write(&fixture.path, &before).fixture_value("restore fixture prefix");
    }
    let frame = fixture
        .legacy_begin()
        .to_string()
        .replacen('{', "{\"kind\":\"begin\",", 1);
    writeln!(
        fs::OpenOptions::new()
            .append(true)
            .open(&fixture.path)
            .expect("history"),
        "{JOURNAL_PREFIX}{frame}"
    )
    .fixture_value("duplicate frame");
    assert!(matches!(
        DurableInferenceControl::open(&fixture.path, /*capacity*/ 32),
        Err(Error::CorruptJournal(_))
    ));
}

#[test]
fn legacy_completion_reserve_is_included_with_empty_history_at_eof() {
    let fixture = Fixture::new();
    let mut control = fixture.owner();
    let before = control.journal_capacity_status().reserved_headroom_bytes;
    control
        .begin_neuron_feature(fixture.dispatch.clone())
        .fixture_value("intent");
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        before + MAX_EVENT_BYTES as u64
    );
    let physical = control.journal_bytes;
    drop(control);
    let mut file = fs::OpenOptions::new()
        .append(true)
        .open(&fixture.path)
        .fixture_value("history");
    let mut remaining = super::super::MAX_JOURNAL_BYTES - physical - 1;
    let blanks = [b'\n'; 64 * 1024];
    while remaining > 0 {
        let count = remaining.min(blanks.len() as u64) as usize;
        file.write_all(&blanks[..count])
            .fixture_value("old empty lines");
        remaining -= count as u64;
    }
    drop(file);
    assert!(matches!(
        DurableInferenceControl::open(&fixture.path, /*capacity*/ 32),
        Err(Error::CapacityExceeded)
    ));
}

#[test]
fn poisoned_owner_never_turns_either_readback_into_missing_history() {
    let fixture = Fixture::new();
    let mut control = fixture.owner();
    control
        .begin_neuron_feature(fixture.dispatch.clone())
        .fixture_value("intent");
    control.poisoned = true;
    assert_eq!(
        control.neuron_feature_record(&fixture.dispatch.request),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(
        control.neuron_feature_record("new.feature.1"),
        Err(Error::WriterUnavailable)
    );
}
