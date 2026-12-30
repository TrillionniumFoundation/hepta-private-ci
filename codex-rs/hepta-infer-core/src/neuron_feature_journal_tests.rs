use super::super::Assignment;
use super::super::InferenceRequest;
use super::super::Reservation;
use super::*;
use crate::NeuronFeatureTerminalStatusV1;
use crate::verify_neuron_feature_receipt_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT: AtomicU64 = AtomicU64::new(0);
const Q: i64 = 1 << 24;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    result.unwrap_or_else(|error| panic!("{error:?}"))
}

fn owned_journal_bytes(control: &mut DurableInferenceControl) -> Vec<u8> {
    // Inspect the retained writer without reopening its mandatory-locked path.
    checked(super::super::native::read_native_private_handle(
        &mut control.file,
        super::super::MAX_JOURNAL_BYTES,
    ))
}

fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-feature-journal-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&path));
        Self(path.join("control"))
    }

    fn open(&self) -> DurableInferenceControl {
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

fn request(name: &str) -> NeuronFeatureRequestV1 {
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

fn runtime() -> NeuronModelRuntimeTupleV1 {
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

fn observation(request: &NeuronFeatureRequestV1) -> NeuronFeatureObservationV1 {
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

fn assign(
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
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let receipt =
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    checked(verify_neuron_feature_receipt_v1(&req, &receipt));
    assert_eq!(receipt.drive_q24, vec![Q / 2, Q / 4]);
    let bytes = owned_journal_bytes(&mut control);
    assert_eq!(
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req))),
        receipt
    );
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    drop(control);
    let mut control = fixture.open();
    assert_eq!(
        checked(control.neuron_feature_record(&req)),
        Some(&NeuronFeatureJournalRecordV1 {
            request: req.clone(),
            runtime: runtime(),
            receipt: Some(receipt),
        })
    );
    assert_eq!(control.get("run").cloned(), legacy);
    assert_eq!(owned_journal_bytes(&mut control), bytes);
}

#[test]
fn pending_reopen_and_changed_identity_cannot_create_a_second_intent() {
    let fixture = Fixture::new();
    let req = request("pending");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    assert!(DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048).is_err());
    drop(control);
    let mut control = fixture.open();
    let bytes = owned_journal_bytes(&mut control);
    assert_eq!(
        control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()),
        Err(Error::Conflict)
    );
    let mut changed = req.clone();
    changed.weights_digest = d("latest");
    assert_eq!(
        control.neuron_feature_record(&changed),
        Err(Error::Conflict)
    );
    let mut unknown = observation(&req);
    unknown.status = NeuronFeatureTerminalStatusV1::Indeterminate;
    assert_eq!(
        control.record_neuron_feature_observation(&req, runtime(), unknown),
        Err(Error::TerminalObservationMissing)
    );
    assert_eq!(
        checked(control.neuron_feature_record(&req))
            .expect("pending")
            .receipt,
        None
    );
    assert_eq!(owned_journal_bytes(&mut control), bytes);
}

#[test]
fn mismatched_binding_or_actual_output_fails_before_append() {
    let fixture = Fixture::new();
    let req = request("bound");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    let bytes = owned_journal_bytes(&mut control);
    let mut changed = req.clone();
    changed.feature_vector_q24[0] += 1;
    assert_eq!(
        control.begin_neuron_feature(/*now_ms*/ 10, changed, runtime()),
        Err(Error::Conflict)
    );
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let bytes = owned_journal_bytes(&mut control);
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
    assert_eq!(owned_journal_bytes(&mut control), bytes);
}

#[test]
fn cold_replay_rebuilds_the_receipt_and_rejects_a_changed_digest_or_partial_tail() {
    let fixture = Fixture::new();
    let req = request("verified");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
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

    // Pre-fill the real journal with idempotent legacy Submit entries, leaving
    // room for several pending receipts at the unchanged 64 MiB boundary.
    let filler = request("budget:legacy-filler");
    checked(assign(&mut control, &filler));
    let entry = format!(
        "{}\n",
        super::super::encode_event(&super::super::Event::Submit(
            control
                .get(filler.request_id.as_str())
                .expect("assigned filler")
                .request
                .clone(),
        )),
    );
    let headroom = 8 * MAX_EVENT_BYTES as u64;
    let mut remaining = control
        .journal_capacity_status()
        .admissible_bytes
        .checked_sub(headroom)
        .expect("journal has room for pending receipts");
    while remaining >= entry.len() as u64 {
        let count = (remaining / entry.len() as u64).min(1024) as usize;
        let chunk = entry.repeat(count);
        checked(control.append(&chunk));
        remaining -= chunk.len() as u64;
    }
    if remaining != 0 {
        checked(control.append(&"\n".repeat(remaining as usize)));
    }
    assert_eq!(control.journal_capacity_status().admissible_bytes, headroom);

    let mut pending = 0;
    for index in 0..2048 {
        let req = request(&format!("budget:{index}"));
        match assign(&mut control, &req) {
            Ok(()) => (),
            Err(Error::CapacityExceeded) => break,
            Err(error) => panic!("{error:?}"),
        }
        match control.begin_neuron_feature(/*now_ms*/ 10, req, runtime()) {
            Ok(()) => pending += 1,
            Err(Error::CapacityExceeded) => break,
            Err(error) => panic!("{error:?}"),
        }
    }
    assert!(pending > 0 && pending < 2048);
    let bytes = owned_journal_bytes(&mut control);
    // Blank lines are valid legacy journal content. The common append path must
    // reject their growth while complete pending receipts own this space.
    let remaining = super::super::MAX_JOURNAL_BYTES
        - control.journal_bytes
        - control.neuron.pending_receipt_bytes();
    let growth = "\n".repeat(remaining as usize + 1);
    assert_eq!(control.append(&growth), Err(Error::CapacityExceeded));
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    let req = request("budget:0");
    checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    checked(control.append(&growth));
    drop(control);
    let reopened = fixture.open();
    assert!(
        checked(reopened.neuron_feature_record(&req))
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
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    control.file = checked(std::fs::File::open(&fixture.0));
    checked(control.file.try_lock());
    assert!(
        control
            .record_neuron_feature_observation(&req, runtime(), observation(&req))
            .is_err()
    );
    assert_eq!(
        control.neuron_feature_record(&req),
        Err(Error::WriterUnavailable)
    );
    drop(control);
    let reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(&req))
            .expect("pending")
            .receipt,
        None
    );
}

#[test]
fn inline_compaction_refuses_full_feature_facts_before_creating_artifacts() {
    for terminal in [false, true] {
        let fixture = Fixture::new();
        let req = request("inline-retained");
        let mut control = fixture.open();
        checked(assign(&mut control, &req));
        checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
        if terminal {
            checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
        }
        let retained = checked(control.neuron_feature_record(&req)).cloned();
        let original = owned_journal_bytes(&mut control);
        assert_eq!(control.compact_journal(), Err(Error::InvalidTransition));
        assert_eq!(owned_journal_bytes(&mut control), original);
        assert_eq!(
            checked(fs::read_dir(fixture.0.parent().expect("fixture parent"))).count(),
            1
        );
        assert_eq!(
            checked(control.neuron_feature_record(&req)),
            retained.as_ref()
        );
        drop(control);
        let reopened = fixture.open();
        assert_eq!(
            checked(reopened.neuron_feature_record(&req)),
            retained.as_ref()
        );
    }
}

#[test]
fn native_compaction_reopens_pending_and_terminal_feature_records() {
    let fixture = Fixture::new();
    let pending = request("native-pending");
    let terminal = request("native-terminal");
    let mut control = fixture.open();
    for req in [&pending, &terminal] {
        checked(assign(&mut control, req));
        checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    }
    checked(control.record_neuron_feature_observation(
        &terminal,
        runtime(),
        observation(&terminal),
    ));
    let pending_record = checked(control.neuron_feature_record(&pending)).cloned();
    let terminal_record = checked(control.neuron_feature_record(&terminal)).cloned();
    let pending_owner = control.get(pending.request_id.as_str()).cloned();
    let terminal_owner = control.get(terminal.request_id.as_str()).cloned();
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    assert_eq!(reserved, MAX_EVENT_BYTES as u64);
    checked(control.compact_native_journal());
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(&pending)),
        pending_record.as_ref()
    );
    assert_eq!(
        checked(reopened.neuron_feature_record(&terminal)),
        terminal_record.as_ref()
    );
    assert_eq!(
        reopened.get(pending.request_id.as_str()),
        pending_owner.as_ref()
    );
    assert_eq!(
        reopened.get(terminal.request_id.as_str()),
        terminal_owner.as_ref()
    );
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    let receipt = checked(reopened.record_neuron_feature_observation(
        &pending,
        runtime(),
        observation(&pending),
    ));
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        0
    );
    drop(reopened);
    let reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(&pending))
            .expect("retained pending identity")
            .receipt
            .as_ref(),
        Some(&receipt)
    );
}

#[test]
fn generation_completion_preserves_pending_feature_space_and_cold_readback() {
    use super::super::generation::GenerationBindingV1;

    let fixture = Fixture::new();
    let req = request("feature-with-generation");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let retained = checked(control.neuron_feature_record(&req)).cloned();
    let owner = control.get(req.request_id.as_str()).cloned();
    let feature_space = control.journal_capacity_status().reserved_headroom_bytes;
    assert_eq!(feature_space, MAX_EVENT_BYTES as u64);

    let payload = b"original generation input";
    let binding = GenerationBindingV1 {
        request_id: "independent-generation".to_string(),
        principal_id: "principal".to_string(),
        worker_generation: 1,
        manifest_digest: d("generation-manifest").into_array(),
        request_digest: d("generation-request").into_array(),
        predecessor_digest: d("generation-predecessor").into_array(),
        payload_digest: Digest32::of_bytes(payload).into_array(),
        payload_bytes: payload.len() as u32,
        result_limit_bytes: 256,
        deadline_micros: 100,
    };
    let (_, mut token) =
        checked(control.admit_generation(/*now_micros*/ 10, binding.clone(), payload));
    assert!(control.journal_capacity_status().reserved_headroom_bytes > feature_space);
    checked(control.dispatch_generation(/*now_micros*/ 11, &mut token));
    assert!(token.is_none());
    let completed =
        checked(control.settle_generation(&binding, b"observed generation result".to_vec()));
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        feature_space
    );
    assert_eq!(
        checked(control.neuron_feature_record(&req)),
        retained.as_ref()
    );
    assert_eq!(control.get(req.request_id.as_str()), owner.as_ref());

    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(
        checked(reopened.generation_record(&binding)),
        Some(&completed)
    );
    assert_eq!(
        checked(reopened.neuron_feature_record(&req)),
        retained.as_ref()
    );
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        feature_space
    );
    checked(reopened.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        0
    );
    assert_eq!(
        checked(reopened.generation_record(&binding)),
        Some(&completed)
    );
}

#[test]
fn native_compaction_preserves_pending_receipt_space_at_the_actual_wal_limit() {
    let fixture = Fixture::new();
    let req = request("native-capacity-boundary");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let retained = checked(control.neuron_feature_record(&req)).cloned();
    let owner = control.get(req.request_id.as_str()).cloned();
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    assert_eq!(reserved, MAX_EVENT_BYTES as u64);

    // Exact duplicate Submit records are valid retained legacy history. Use
    // those full records instead of millions of one-byte blank lines while
    // filling the real 64 MiB journal; no configured bound is reduced.
    let entry = format!(
        "{}\n",
        super::super::encode_event(&super::super::Event::Submit(
            owner.as_ref().expect("assigned owner").request.clone(),
        )),
    );
    assert!(entry.len() * 1024 <= super::super::MAX_JOURNAL_LINE_BYTES);
    let mut remaining = control.journal_capacity_status().admissible_bytes;
    while remaining >= entry.len() as u64 {
        let count = (remaining / entry.len() as u64).min(1024) as usize;
        let chunk = entry.repeat(count);
        checked(control.append(&chunk));
        remaining -= chunk.len() as u64;
    }
    if remaining != 0 {
        checked(control.append(&"\n".repeat(remaining as usize)));
    }
    let original_bytes = control.journal_bytes;
    assert_eq!(original_bytes + reserved, super::super::MAX_JOURNAL_BYTES);
    let original_digest =
        Digest32::of_bytes(&checked(super::super::native::read_native_private_handle(
            &mut control.file,
            super::super::MAX_JOURNAL_BYTES,
        )));

    // With no removable native rows, its new reference consumes real bytes.
    // Failure must retain the same active owner and its still-pending receipt.
    assert_eq!(
        control.compact_native_journal(),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.journal_bytes, original_bytes);
    assert_eq!(checked(control.file.metadata()).len(), original_bytes);
    assert_eq!(
        Digest32::of_bytes(&checked(super::super::native::read_native_private_handle(
            &mut control.file,
            super::super::MAX_JOURNAL_BYTES,
        ))),
        original_digest
    );
    assert_eq!(
        checked(control.neuron_feature_record(&req)),
        retained.as_ref()
    );
    assert_eq!(control.get(req.request_id.as_str()), owner.as_ref());
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    assert!(DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048).is_err());

    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(&req)),
        retained.as_ref()
    );
    assert_eq!(reopened.get(req.request_id.as_str()), owner.as_ref());
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    let receipt =
        checked(reopened.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        0
    );
    checked(reopened.compact_native_journal());
    drop(reopened);
    let reopened = fixture.open();
    assert_eq!(
        checked(reopened.neuron_feature_record(&req))
            .expect("retained completed identity")
            .receipt
            .as_ref(),
        Some(&receipt)
    );
    assert_eq!(reopened.get(req.request_id.as_str()), owner.as_ref());
}

#[test]
fn complete_receipt_tail_requires_replay_sync_before_healthy_readback() {
    use super::super::sync_faults;

    let fixture = Fixture::new();
    let req = request("sync-uncertain");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let owner = control.get(req.request_id.as_str()).cloned();
    let pending = checked(control.neuron_feature_record(&req)).cloned();
    let previous_bytes = control.journal_bytes;
    let expected = checked(crate::build_neuron_feature_receipt_v1(
        &req,
        runtime(),
        observation(&req),
    ));

    // Real write_all and flush complete before this controlled refusal. It
    // exercises the unknown-sync path without claiming an actual OS failure.
    let rejection = sync_faults::RejectNext::arm();
    assert_eq!(
        control.record_neuron_feature_observation(&req, runtime(), observation(&req)),
        Err(Error::Io(sync_faults::MESSAGE.to_string()))
    );
    assert!(rejection.was_consumed());
    drop(rejection);
    assert!(control.poisoned);
    assert_eq!(control.journal_bytes, previous_bytes);
    assert_eq!(
        control.neuron.records.get(req.request_id.as_str()),
        pending.as_ref()
    );
    assert_eq!(
        control.neuron_feature_record(&req),
        Err(Error::WriterUnavailable)
    );
    assert!(checked(control.file.metadata()).len() > previous_bytes);
    assert!(matches!(
        DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048),
        Err(Error::WriterUnavailable)
    ));
    let complete_tail = checked(super::super::native::read_native_private_handle(
        &mut control.file,
        super::super::MAX_JOURNAL_BYTES,
    ));
    assert!(complete_tail.ends_with(b"\n"));
    drop(control);

    // Replay reaches its sync boundary only after validating the full receipt.
    // Refusing there must not expose the now-visible tail as a healthy owner.
    let rejection = sync_faults::RejectNext::arm();
    assert!(matches!(
        DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048),
        Err(Error::Io(message)) if message == sync_faults::MESSAGE
    ));
    assert!(rejection.was_consumed());
    drop(rejection);
    assert_eq!(checked(fs::read(&fixture.0)), complete_tail);

    // With no injection, the original File::sync_all runs before readback.
    let mut reopened = fixture.open();
    assert!(!reopened.poisoned);
    assert_eq!(
        checked(reopened.neuron_feature_record(&req)),
        Some(&NeuronFeatureJournalRecordV1 {
            request: req.clone(),
            runtime: runtime(),
            receipt: Some(expected.clone()),
        })
    );
    checked(verify_neuron_feature_receipt_v1(&req, &expected));
    assert_eq!(reopened.get(req.request_id.as_str()), owner.as_ref());
    assert_eq!(reopened.journal_bytes, complete_tail.len() as u64);
    assert_eq!(
        checked(super::super::native::read_native_private_handle(
            &mut reopened.file,
            super::super::MAX_JOURNAL_BYTES,
        )),
        complete_tail
    );
    assert!(matches!(
        DurableInferenceControl::open(&fixture.0, /*capacity*/ 2048),
        Err(Error::WriterUnavailable)
    ));
}

#[cfg(target_os = "linux")]
#[test]
fn owned_descriptor_replay_sync_does_not_reopen_its_diagnostic_path() {
    use super::super::sync_faults;
    use std::os::unix::fs::MetadataExt;

    let fixture = Fixture::new();
    let req = request("owned-sync");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let expected =
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    let owner = control.get(req.request_id.as_str()).cloned();
    let original = checked(control.file.metadata());
    let bytes = checked(super::super::native::read_native_private_handle(
        &mut control.file,
        super::super::MAX_JOURNAL_BYTES,
    ));
    drop(control);

    let retained = fixture.0.with_file_name("retained-file");
    let label = fixture.0.with_file_name("absent-parent").join("diagnostic");
    let file = checked(
        std::fs::OpenOptions::new()
            .read(true)
            .append(true)
            .open(&fixture.0),
    );
    checked(fs::rename(&fixture.0, &retained));
    checked(fs::write(&fixture.0, b"replacement must remain untouched"));
    let rejection = sync_faults::RejectNext::arm();
    assert!(matches!(
        DurableInferenceControl::open_file(file, &label, /*capacity*/ 2048),
        Err(Error::Io(message)) if message == sync_faults::MESSAGE
    ));
    assert!(rejection.was_consumed());
    drop(rejection);
    assert_eq!(checked(fs::read(&retained)), bytes);
    assert_eq!(
        checked(fs::read(&fixture.0)),
        b"replacement must remain untouched"
    );
    assert!(!label.parent().expect("diagnostic parent").exists());

    let file = checked(
        std::fs::OpenOptions::new()
            .read(true)
            .append(true)
            .open(&retained),
    );
    let reopened = checked(DurableInferenceControl::open_file(
        file, &label, /*capacity*/ 2048,
    ));
    let actual = checked(reopened.file.metadata());
    assert_eq!(
        (actual.dev(), actual.ino()),
        (original.dev(), original.ino())
    );
    assert_eq!(reopened.journal_path(), label);
    assert_eq!(
        checked(reopened.neuron_feature_record(&req))
            .expect("retained receipt")
            .receipt
            .as_ref(),
        Some(&expected)
    );
    assert_eq!(reopened.get(req.request_id.as_str()), owner.as_ref());
    assert!(!label.parent().expect("diagnostic parent").exists());
    assert_eq!(
        checked(fs::read(&fixture.0)),
        b"replacement must remain untouched"
    );
    assert!(matches!(
        DurableInferenceControl::open(&retained, /*capacity*/ 2048),
        Err(Error::WriterUnavailable)
    ));
}

#[test]
fn feature_intent_rejections_preserve_pending_cancelled_and_invalid_binding_bytes() {
    let fixture = Fixture::new();
    let req = request("rejected-intent");
    let mut control = fixture.open();
    checked(control.submit(
        /*now_ms*/ 10,
        InferenceRequest {
            request_id: req.request_id.to_string(),
            principal_id: "principal".into(),
            model_digest: runtime().model_manifest_digest.to_string(),
            payload_digest: checked(neuron_feature_request_digest_v1(&req)).to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: d(req.request_id.as_str()).to_string(),
        },
    ));
    let pending = control.get(req.request_id.as_str()).cloned();
    let bytes = owned_journal_bytes(&mut control);
    assert_eq!(
        control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(control.get(req.request_id.as_str()).cloned(), pending);
    assert_eq!(owned_journal_bytes(&mut control), bytes);

    // The existing helper repeats the same idempotent Submit, then reserves
    // and assigns this exact request through the real journal owner.
    checked(assign(&mut control, &req));
    let assigned = control.get(req.request_id.as_str()).cloned();
    let bytes = owned_journal_bytes(&mut control);
    let mut invalid = req.clone();
    invalid.head_digest = Digest32::ZERO;
    assert_eq!(
        control.begin_neuron_feature(/*now_ms*/ 10, invalid, runtime()),
        Err(Error::InvalidDigest("neuron request"))
    );
    assert_eq!(control.get(req.request_id.as_str()).cloned(), assigned);
    assert_eq!(checked(control.neuron_feature_record(&req)), None);
    assert_eq!(owned_journal_bytes(&mut control), bytes);

    let revision = control
        .get(req.request_id.as_str())
        .expect("assigned")
        .revision;
    checked(control.cancel(req.request_id.as_str(), revision));
    let cancelling = control.get(req.request_id.as_str()).cloned();
    let bytes = owned_journal_bytes(&mut control);
    assert_eq!(
        control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(control.get(req.request_id.as_str()).cloned(), cancelling);
    assert_eq!(checked(control.neuron_feature_record(&req)), None);
    assert_eq!(owned_journal_bytes(&mut control), bytes);
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(reopened.get(req.request_id.as_str()).cloned(), cancelling);
    assert_eq!(checked(reopened.neuron_feature_record(&req)), None);
    assert_eq!(owned_journal_bytes(&mut reopened), bytes);
}

#[test]
fn unresolved_feature_intent_preserves_legacy_indeterminate_settlement_on_reopen() {
    let fixture = Fixture::new();
    let req = request("unknown-observation");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let pending = checked(control.neuron_feature_record(&req))
        .expect("persisted feature intent")
        .clone();
    assert_eq!(pending.receipt, None);
    let revision = control
        .get(req.request_id.as_str())
        .expect("assigned")
        .revision;
    let settled = checked(control.settle(
        req.request_id.as_str(),
        revision,
        d("unknown-terminal-observation").to_string(),
        super::super::TerminalObservation {
            request_id: req.request_id.to_string(),
            reservation_id: format!("reservation:{}", req.request_id),
            worker_id: "worker".into(),
            worker_generation: 1,
            model_digest: runtime().model_manifest_digest.to_string(),
            payload_digest: checked(neuron_feature_request_digest_v1(&req)).to_string(),
            terminal_observed: false,
            terminal_status: None,
            output_digest: None,
            consumed_tokens: 1,
            usage_units: 1,
        },
    ));
    assert_eq!(settled.state, RequestState::Indeterminate);
    assert!(!settled.terminal_observed);
    assert_eq!(checked(control.neuron_feature_record(&req)), Some(&pending));
    let owner = control.get(req.request_id.as_str()).cloned();
    let bytes = owned_journal_bytes(&mut control);
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(reopened.get(req.request_id.as_str()).cloned(), owner);
    assert_eq!(
        checked(reopened.neuron_feature_record(&req)),
        Some(&pending)
    );
    assert_eq!(owned_journal_bytes(&mut reopened), bytes);
}

#[cfg(test)]
#[path = "neuron_feature_journal_cursor_tests.rs"]
mod cursor_tests;
