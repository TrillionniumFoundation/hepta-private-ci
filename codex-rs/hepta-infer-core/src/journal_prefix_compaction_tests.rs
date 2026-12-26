//! Real local journal histories for the restored prefix maintenance path.
use super::super::generation;
use super::*;
use pretty_assertions::assert_eq;

#[cfg(unix)]
use std::io::Write;

fn generation_binding(payload: &[u8]) -> generation::GenerationBindingV1 {
    generation::GenerationBindingV1 {
        request_id: "prefix-generation".into(),
        principal_id: "mixed-principal".into(),
        worker_generation: 1,
        manifest_digest: [1; 32],
        request_digest: [2; 32],
        predecessor_digest: [3; 32],
        payload_digest: *Digest32::of_bytes(payload).as_array(),
        payload_bytes: payload.len() as u32,
        result_limit_bytes: 4096,
        deadline_micros: 100,
    }
}

fn native_source(control: &mut DurableInferenceControl) -> native::NativeRunRecord {
    checked(control.reserve_native(
        native_request("prefix-native"),
        /*maximum_in_flight*/ 16,
    ));
    checked(control.dispatch_native("prefix-native", native_dispatch()));
    checked(control.native_started("prefix-native", "mixed-turn".into()));
    checked(control.settle_native(
        "prefix-native",
        native::NativeRunOutput {
            thread_id: "mixed-thread".into(),
            turn_id: "mixed-turn".into(),
            model: "mixed-native-model".into(),
            model_provider: "mixed-provider".into(),
            status: native::NativeRunStatus::Completed,
            boundary_status: native::NativeBoundaryStatus::Succeeded,
            output: "original prefix observation".into(),
            observed_output_tokens: None,
            terminal_observed: true,
            stop_reason: None,
            owner_authority: native::NativeOwnerAuthority::ObservedReady,
            codex_terminal_correlation_digest: Some(digest("prefix-correlation").to_string()),
        },
    ))
}

fn begin_capture(
    control: &mut DurableInferenceControl,
    source: &native::NativeRunRecord,
) -> capture::NativeCaptureRequestV1 {
    let request = checked(capture::native_capture_request_v1(
        source,
        digest("prefix-ledger"),
        digest("prefix-observer"),
        digest("prefix-predecessor"),
        r#"{"fixture":"prefix"}"#.into(),
    ));
    checked(control.begin_native_capture(request.clone()));
    request
}

fn reference(bytes: &[u8]) -> serde_json::Value {
    let line = bytes
        .split_inclusive(|byte| *byte == b'\n')
        .rfind(|line| line.starts_with(native::JOURNAL_PREFIX.as_bytes()))
        .expect("native checkpoint reference");
    let json = &line[native::JOURNAL_PREFIX.len()..];
    checked(serde_json::from_slice::<serde_json::Value>(json))["CheckpointReference"].clone()
}

fn directory_files(directory: &std::path::Path) -> Vec<PathBuf> {
    let mut files = Vec::new();
    for entry in checked(fs::read_dir(directory)) {
        let entry = checked(entry);
        let path = entry.path();
        if checked(entry.file_type()).is_dir() {
            files.extend(directory_files(&path));
        } else {
            files.push(path);
        }
    }
    files.sort();
    files
}

#[test]
fn prefix_rewrite_retains_all_pending_families_and_the_live_generation_owner() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    let payload = b"original live generation";
    let binding = generation_binding(payload);
    let (_, mut token) =
        checked(control.admit_generation(/*now_micros*/ 10, binding.clone(), payload));
    let mixed = Mixed::prepare(&mut control);
    let before = checked(held_journal_bytes(&control.file));
    let offset = before
        .windows(local_candidate::JOURNAL_PREFIX.len())
        .position(|bytes| bytes == local_candidate::JOURNAL_PREFIX.as_bytes())
        .expect("first local candidate dependency");
    let expected = snapshot(&control);
    let generations = control.generation.records.clone();
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    let receipt = checked(control.compact_journal());
    assert!(receipt.after_bytes < receipt.before_bytes);
    assert_eq!(receipt.reserved_headroom_bytes, reserved);
    assert!(checked(held_journal_bytes(&control.file)).ends_with(&before[offset..]));
    assert_eq!(snapshot(&control), expected);
    assert_eq!(control.generation.records, generations);
    // This exact token predates both pure replay validations. Replacing the
    // live GenerationJournal with either replay owner would reject it.
    checked(control.dispatch_generation(/*now_micros*/ 11, &mut token));
    assert!(token.is_none());
    let settled =
        checked(control.settle_generation(&binding, b"actual terminal generation".to_vec()));
    for completion in [
        Completion::Capture,
        Completion::Local,
        Completion::Neuron,
        Completion::NativeCandidate,
    ] {
        finish(&mut control, &mixed, completion);
    }
    assert_eq!(reservations(&control), [0; 4]);
    let expected = snapshot(&control);
    let bytes = checked(held_journal_bytes(&control.file));
    drop(control);
    let mut reopened = fixture.open();
    assert_eq!(snapshot(&reopened), expected);
    assert_eq!(
        checked(reopened.generation_record(&binding)),
        Some(&settled)
    );
    assert_eq!(checked(held_journal_bytes(&reopened.file)), bytes);
    let (_, token) = checked(reopened.admit_generation(/*now_micros*/ 200, binding, payload));
    assert!(token.is_none());
}

#[test]
fn prefix_native_archive_preserves_exact_cut_and_extends_the_current_lineage() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let source = native_source(&mut control);
    let first = checked(control.compact_native_journal());
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    let prefix = checked(held_journal_bytes(&control.file));
    let request = begin_capture(&mut control, &source);
    checked(control.record_native_capture_response(
        &request.native_request_id,
        &request.attempt_id,
        &request.request_digest,
        "{}".into(),
    ));
    let mut refined = source
        .observation
        .as_ref()
        .expect("original observation")
        .clone();
    refined.observed_output_tokens = Some(9);
    let current = checked(control.settle_native("prefix-native", refined));
    let before = checked(held_journal_bytes(&control.file));
    let capture = control.capture.records.clone();
    let receipt = checked(control.compact_journal());
    assert!(receipt.after_bytes < receipt.before_bytes);
    let active = checked(held_journal_bytes(&control.file));
    assert!(active.ends_with(&before[prefix.len()..]));
    let first_line = active
        .split_inclusive(|byte| *byte == b'\n')
        .find(|line| line.starts_with(native::JOURNAL_PREFIX.as_bytes()))
        .expect("new native prefix reference");
    let new_reference = reference(first_line);
    assert_eq!(
        new_reference["generation"].as_u64(),
        Some(first.generation + 1)
    );
    let segment = new_reference["archive_segment_digest"]
        .as_str()
        .expect("archive digest");
    let mut archive_directory = fixture.0.as_os_str().to_os_string();
    archive_directory.push(".archive");
    let archived = checked(fs::read(
        PathBuf::from(archive_directory).join(format!("{segment}.journal")),
    ));
    assert_eq!(archived, prefix);
    use sha2::Digest;
    let chain_payload = format!("{}:{segment}", first.archive_chain_digest);
    let mut chain = sha2::Sha256::new();
    chain.update(b"hepta.inference-control.archive-chain.v1\0");
    // Match the native format: domain, u64 big-endian byte length, payload.
    chain.update((chain_payload.len() as u64).to_be_bytes());
    chain.update(chain_payload.as_bytes());
    assert_eq!(
        new_reference["archive_chain_digest"].as_str(),
        Some(format!("{:x}", chain.finalize()).as_str())
    );
    let checkpoint = checked(fs::read(
        new_reference["checkpoint_path"]
            .as_str()
            .expect("checkpoint path"),
    ));
    let value: serde_json::Value = checked(serde_json::from_slice(&checkpoint));
    let cut: native::NativeRunRecord = checked(serde_json::from_value(
        value["records"]["prefix-native"].clone(),
    ));
    assert_eq!(cut, source);
    assert_eq!(control.native_record("prefix-native"), Some(&current));
    assert_eq!(control.capture.records, capture);
    drop(control);
    let reopened = fixture.open();
    assert_eq!(reopened.native_record("prefix-native"), Some(&current));
    assert_eq!(reopened.capture.records, capture);
    assert_eq!(checked(held_journal_bytes(&reopened.file)), active);
}

#[test]
fn growing_prefix_is_rejected_before_new_artifacts_or_state_changes() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let source = native_source(&mut control);
    checked(control.compact_native_journal());
    begin_capture(&mut control, &source);
    // The native-only active prefix is already one reference. Adding the
    // complete inline-set frame would grow it, so it cannot be reclaimed.
    let bytes = checked(held_journal_bytes(&control.file));
    let native = control.native.clone();
    let capture = control.capture.records.clone();
    let capacity = control.journal_capacity_status();
    let files = directory_files(fixture.0.parent().expect("fixture directory"));
    assert_eq!(control.compact_journal(), Err(Error::CapacityExceeded));
    assert_eq!(checked(held_journal_bytes(&control.file)), bytes);
    assert_eq!(control.native, native);
    assert_eq!(control.capture.records, capture);
    assert_eq!(control.journal_capacity_status(), capacity);
    assert_eq!(
        directory_files(fixture.0.parent().expect("fixture directory")),
        files
    );
    assert!(!control.poisoned);
}

#[test]
fn material_and_capture_keep_their_different_native_cuts_and_pending_completions() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    let id = "prefix-material";
    let input = serde_json::json!({
        "threadId": "mixed-thread", "clientUserMessageId": id,
        "input": [{"type": "text", "text": "original input before the answer"}],
    })
    .to_string();
    checked(control.reserve_native(native_request(id), /*maximum_in_flight*/ 16));
    let mut dispatch = native_dispatch();
    dispatch.codex_payload_digest = Some(Digest32::of_bytes(input.as_bytes()).to_string());
    checked(control.dispatch_native(id, dispatch));
    let prefix = checked(held_journal_bytes(&control.file));
    assert_eq!(
        control.begin_native_turn_material(
            id,
            input.replace("original input", "modified input"),
            /*teacher_profile_digest*/ None,
        ),
        Err(Error::Conflict)
    );
    assert_eq!(checked(held_journal_bytes(&control.file)), prefix);
    let material =
        checked(control.begin_native_turn_material(id, input, /*teacher_profile_digest*/ None));
    checked(control.native_started(id, "mixed-turn".into()));
    let source = checked(control.settle_native(
        id,
        native::NativeRunOutput {
            thread_id: "mixed-thread".into(),
            turn_id: "mixed-turn".into(),
            model: "mixed-native-model".into(),
            model_provider: "mixed-provider".into(),
            status: native::NativeRunStatus::Completed,
            boundary_status: native::NativeBoundaryStatus::Succeeded,
            output: "the actual answer after retained input".into(),
            observed_output_tokens: None,
            terminal_observed: true,
            stop_reason: None,
            owner_authority: native::NativeOwnerAuthority::ObservedReady,
            codex_terminal_correlation_digest: Some(digest("material-correlation").to_string()),
        },
    ));
    let capture_request = begin_capture(&mut control, &source);
    let capture = control.capture.records.clone();
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    let material_reserved = control.material.pending_completion_bytes();
    let capture_reserved = control.capture.pending_response_bytes();
    let before = checked(held_journal_bytes(&control.file));
    assert!(material_reserved > 0 && capture_reserved > 0);
    assert_eq!(
        control.compact_native_journal(),
        Err(Error::InvalidTransition)
    );
    assert_eq!(checked(held_journal_bytes(&control.file)), before);
    let receipt = checked(control.compact_journal());
    assert!(receipt.after_bytes < receipt.before_bytes);
    assert_eq!(receipt.reserved_headroom_bytes, reserved);
    assert!(checked(held_journal_bytes(&control.file)).ends_with(&before[prefix.len()..]));
    assert_eq!(checked(control.native_turn_material(id)), Some(&material));
    assert_eq!(control.native_record(id), Some(&source));
    assert_eq!(control.capture.records, capture);
    assert_eq!(
        control.material.pending_completion_bytes(),
        material_reserved
    );
    assert_eq!(control.capture.pending_response_bytes(), capture_reserved);
    let completed = checked(control.complete_native_turn_material(id, /*observed*/ None));
    assert_eq!(
        completed.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    checked(control.record_native_capture_response(
        id,
        &capture_request.attempt_id,
        &capture_request.request_digest,
        "{}".into(),
    ));
    assert_eq!(control.material.pending_completion_bytes(), 0);
    assert_eq!(control.capture.pending_response_bytes(), 0);
    let capture = control.capture.records.clone();
    let after = checked(held_journal_bytes(&control.file));
    drop(control);
    let reopened = fixture.open();
    assert_eq!(checked(reopened.native_turn_material(id)), Some(&completed));
    assert_eq!(reopened.native_record(id), Some(&source));
    assert_eq!(reopened.capture.records, capture);
    assert_eq!(checked(held_journal_bytes(&reopened.file)), after);
}

#[test]
fn shrinking_historical_native_overcommit_keeps_each_liability_and_rejects_new_work() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    let source = native_source(&mut control);
    let offset = checked(held_journal_bytes(&control.file)).len();
    begin_capture(&mut control, &source);
    let original = checked(held_journal_bytes(&control.file));
    drop(control);
    // A real historical file: cold replay already accepts native reservations
    // made before per-run liabilities were charged. No new live API admission
    // or fabricated authority handle is used to bypass today's predicate.
    let mut historical = original[..offset].to_vec();
    for index in 0..10 {
        let event = serde_json::json!({"Reserve": {
            "request": native_request(&format!("historical-{index}")),
            "maximum_in_flight": 16,
        }});
        historical.extend_from_slice(format!("{}{event}\n", native::JOURNAL_PREFIX).as_bytes());
    }
    historical.extend_from_slice(&original[offset..]);
    checked(fs::write(&fixture.0, &historical));
    let mut control = fixture.open();
    let before = snapshot(&control);
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    assert!(reserved > MAX_JOURNAL_BYTES);
    assert_eq!(
        control.reserve_native(
            native_request("must-not-enter"),
            /*maximum_in_flight*/ 16
        ),
        Err(Error::CapacityExceeded)
    );
    let receipt = checked(control.compact_journal());
    assert!(receipt.after_bytes < receipt.before_bytes);
    assert_eq!(receipt.reserved_headroom_bytes, reserved);
    assert_eq!(snapshot(&control), before);
    assert_eq!(
        control.reserve_native(
            native_request("still-must-not-enter"),
            /*maximum_in_flight*/ 16
        ),
        Err(Error::CapacityExceeded)
    );
    let released =
        checked(control.stop_native_before_dispatch("historical-0", "owned terminal stop".into()));
    assert_eq!(released.state, native::NativeReservationState::Released);
    assert!(control.journal_capacity_status().reserved_headroom_bytes > MAX_JOURNAL_BYTES);
    assert_eq!(control.capture.records, before.capture);
    let expected = snapshot(&control);
    drop(control);
    let reopened = fixture.open();
    assert_eq!(snapshot(&reopened), expected);
}

#[cfg(unix)]
#[test]
fn source_replacement_is_rejected_and_the_retained_owner_is_fenced() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    Mixed::prepare(&mut control);
    let original = checked(held_journal_bytes(&control.file));
    let moved = fixture.0.with_file_name("retained-inode");
    checked(fs::rename(&fixture.0, &moved));
    checked(fs::write(
        &fixture.0,
        b"replacement is not the retained owner",
    ));
    assert_eq!(
        control.compact_journal(),
        Err(Error::CorruptJournal("generation journal path identity"))
    );
    assert!(control.poisoned);
    assert_eq!(checked(held_journal_bytes(&control.file)), original);
    assert_eq!(
        checked(fs::read(&fixture.0)),
        b"replacement is not the retained owner"
    );
    assert_eq!(control.append("\n"), Err(Error::WriterUnavailable));
    assert_eq!(
        directory_files(fixture.0.parent().expect("fixture directory")),
        vec![
            fixture.0.clone(),
            fixture.0.with_file_name("control.writer.lock"),
            moved,
        ],
    );
}

#[cfg(unix)]
#[test]
fn same_length_valid_source_drift_is_rejected_without_repair() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    checked(control.submit(
        /*now_ms*/ 10,
        InferenceRequest {
            request_id: "retained-extra".into(),
            principal_id: "mixed-principal".into(),
            model_digest: digest("extra-model").to_string(),
            payload_digest: digest("extra-payload").to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: digest("extra-task").to_string(),
        },
    ));
    Mixed::prepare(&mut control);
    let original = checked(held_journal_bytes(&control.file));
    let changed = checked(String::from_utf8(original.clone()))
        .replacen("retained-extra", "replaced-extra", 1)
        .into_bytes();
    assert_eq!(changed.len(), original.len());
    let mut external = checked(fs::OpenOptions::new().write(true).open(&fixture.0));
    checked(external.write_all(&changed));
    checked(external.sync_all());
    drop(external);
    assert_eq!(
        control.compact_journal(),
        Err(Error::CorruptJournal(
            "checkpoint historical cut differs from owner"
        ))
    );
    assert!(control.poisoned);
    assert_eq!(checked(held_journal_bytes(&control.file)), changed);
    assert_eq!(control.append("\n"), Err(Error::WriterUnavailable));
    assert_eq!(
        directory_files(fixture.0.parent().expect("fixture directory")),
        vec![
            fixture.0.clone(),
            fixture.0.with_file_name("control.writer.lock"),
        ],
    );
}

#[cfg(target_os = "linux")]
#[test]
fn dependent_history_does_not_grant_a_descriptor_owner_path_replacement() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    Mixed::prepare(&mut control);
    let expected = snapshot(&control);
    let bytes = checked(held_journal_bytes(&control.file));
    drop(control);
    let file = checked(
        fs::OpenOptions::new()
            .read(true)
            .append(true)
            .open(&fixture.0),
    );
    let mut control = checked(DurableInferenceControl::open_file(
        file, &fixture.0, /*capacity*/ 16,
    ));
    assert_eq!(
        control.compact_journal(),
        Err(Error::InvalidIdentity(
            "descriptor-only journal has no compaction path"
        ))
    );
    assert_eq!(snapshot(&control), expected);
    assert_eq!(checked(held_journal_bytes(&control.file)), bytes);
    assert!(!control.poisoned);
    assert_eq!(
        directory_files(fixture.0.parent().expect("fixture directory")),
        vec![
            fixture.0.clone(),
            fixture.0.with_file_name("control.writer.lock"),
        ],
    );
}

#[test]
fn empty_prefix_checkpoint_does_not_advance_past_a_retained_later_reference() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let first = checked(control.compact_native_journal());
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    let feature = feature_request("empty-native-feature");
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: feature.model_id.clone(),
        model_manifest_digest: digest("feature-manifest"),
        weights_digest: feature.weights_digest,
        tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"),
        quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"),
        device_digest: digest("device"),
    };
    assign(
        &mut control,
        InferenceRequest {
            request_id: feature.request_id.to_string(),
            principal_id: "mixed-principal".into(),
            model_digest: runtime.model_manifest_digest.to_string(),
            payload_digest: checked(neuron_feature_request_digest_v1(&feature)).to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: digest("feature-task").to_string(),
        },
    );
    checked(control.begin_neuron_feature(/*now_ms*/ 10, feature, runtime));
    let mut historical = checked(held_journal_bytes(&control.file));
    let second = checked(control.compact_native_journal());
    assert_eq!(second.generation, first.generation + 1);
    let compacted = checked(held_journal_bytes(&control.file));
    let second_reference = compacted
        .split_inclusive(|byte| *byte == b'\n')
        .find(|line| line.starts_with(native::JOURNAL_PREFIX.as_bytes()))
        .expect("actual second empty checkpoint");
    historical.extend_from_slice(second_reference);
    drop(control);
    // Both references and both artifacts came from the real maintenance API.
    // Cold replay permits the second reference because native state is empty.
    checked(fs::write(&fixture.0, &historical));
    let mut control = fixture.open();
    let native = control.native.clone();
    let neuron = control.neuron.records.clone();
    let reserved = control.neuron.pending_receipt_bytes();
    let files = directory_files(fixture.0.parent().expect("fixture directory"));
    let offset = historical
        .windows(super::super::neuron::JOURNAL_PREFIX.len())
        .position(|bytes| bytes == super::super::neuron::JOURNAL_PREFIX.as_bytes())
        .expect("feature dependency");
    let receipt = checked(control.compact_journal());
    assert!(receipt.after_bytes < receipt.before_bytes);
    let active = checked(held_journal_bytes(&control.file));
    assert!(active.ends_with(&historical[offset..]));
    assert_eq!(control.native, native);
    assert_eq!(control.neuron.records, neuron);
    assert_eq!(control.neuron.pending_receipt_bytes(), reserved);
    assert_eq!(
        directory_files(fixture.0.parent().expect("fixture directory")),
        files
    );
    drop(control);
    let reopened = fixture.open();
    assert_eq!(reopened.native, native);
    assert_eq!(reopened.neuron.records, neuron);
    assert_eq!(checked(held_journal_bytes(&reopened.file)), active);
}

#[test]
fn a_corrupted_referenced_checkpoint_fences_prefix_maintenance_without_repair() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    let source = native_source(&mut control);
    checked(control.compact_native_journal());
    let value = reference(&checked(held_journal_bytes(&control.file)));
    let checkpoint = PathBuf::from(value["checkpoint_path"].as_str().expect("checkpoint path"));
    checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
    begin_capture(&mut control, &source);
    let active = checked(held_journal_bytes(&control.file));
    let native = control.native.clone();
    let files = directory_files(fixture.0.parent().expect("fixture directory"));
    let original_checkpoint = checked(fs::read(&checkpoint));
    let mut damaged = original_checkpoint.clone();
    damaged[0] ^= 1;
    checked(fs::write(&checkpoint, &damaged));
    assert_eq!(
        control.compact_journal(),
        Err(Error::CorruptJournal("native checkpoint digest"))
    );
    assert!(control.poisoned);
    assert_eq!(control.native, native);
    assert_eq!(checked(held_journal_bytes(&control.file)), active);
    assert_eq!(checked(fs::read(&checkpoint)), damaged);
    assert_eq!(
        directory_files(fixture.0.parent().expect("fixture directory")),
        files
    );
    assert_eq!(control.append("\n"), Err(Error::WriterUnavailable));
    drop(control);
    assert!(matches!(
        DurableInferenceControl::open(&fixture.0, /*capacity*/ 16),
        Err(Error::CorruptJournal("native checkpoint digest"))
    ));
    checked(fs::write(&checkpoint, &original_checkpoint));
    let reopened = fixture.open();
    assert_eq!(reopened.native, native);
    assert_eq!(checked(held_journal_bytes(&reopened.file)), active);
}
