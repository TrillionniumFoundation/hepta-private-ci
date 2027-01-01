//! New controls only. These use the real journal and real temporary files.
//! No model, native backend, old suite, H call, or provider is invoked.
//! PFT_F32_RAW_TEST_ROOT must name an already-created private directory.
//! Every case directory is create-only and is retained, including on failure.

use super::*;
use crate::durable_control::Assignment;
use crate::durable_control::InferenceRequest;
use crate::durable_control::Reservation;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

#[cfg(unix)]
use std::os::unix::fs::DirBuilderExt;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;

fn case_root(label: &str) -> PathBuf {
    sidecar::require_platform().expect("these filesystem controls require Unix");
    let root = PathBuf::from(std::env::var_os("PFT_F32_RAW_TEST_ROOT").expect("explicit test root"));
    assert!(root.is_absolute());
    let metadata = fs::symlink_metadata(&root).expect("root exists");
    assert!(metadata.file_type().is_dir());
    #[cfg(unix)]
    assert_eq!(metadata.mode() & 0o777, 0o700);
    let path = root.join(label);
    let mut builder = fs::DirBuilder::new();
    #[cfg(unix)]
    builder.mode(0o700);
    builder.create(&path).expect("create-only case");
    path
}

fn create_file(path: &Path, bytes: &[u8]) {
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    options.mode(0o600);
    let mut file = options.open(path).expect("create-only file");
    file.write_all(bytes).expect("write fixture");
    file.sync_all().expect("sync fixture");
    File::open(path.parent().expect("parent")).expect("parent handle")
        .sync_all().expect("sync parent");
}

fn binding(id: &str) -> F32RawBindingV1 {
    F32RawBindingV1 {
        request_id: id.into(),
        f32_request_digest: "1".repeat(64),
        model_manifest_digest: "2".repeat(64),
        input_digest: "3".repeat(64),
        body_manifest_digest: "4".repeat(64),
        parent_head_digest: "5".repeat(64),
        candidate_head_digest: "6".repeat(64),
        field_digest: "7".repeat(64),
        field_generation: 1,
        router_digest: "8".repeat(64),
        head_kernel_digest: "9".repeat(64),
        software_digest: "a".repeat(64),
        source_freeze_digest: "b".repeat(64),
    }
}

fn observation(claim: F32RawProducerClaimV1) -> F32RawObservationV1 {
    F32RawObservationV1 {
        claim,
        source_observation_digest: "c".repeat(64),
        selected_head_digest: Some("6".repeat(64)),
        hidden_digest: Some("d".repeat(64)),
        terminal_reference_digest: None,
        cpu_us: None,
        wall_us: None,
        peak_rss_bytes: None,
    }
}

fn assign(control: &mut DurableInferenceControl, binding: &F32RawBindingV1) {
    let request = InferenceRequest {
        request_id: binding.request_id.clone(),
        principal_id: "test.principal".into(),
        model_digest: binding.model_manifest_digest.clone(),
        payload_digest: f32_raw_binding_digest_v1(binding).expect("binding digest"),
        maximum_tokens: 1,
        deadline_ms: 1_000,
        semantic_digest: "e".repeat(64),
    };
    control.submit(100, request).expect("real submit");
    control.reserve(100, &binding.request_id, 1, Reservation {
        reservation_id: format!("reservation.{}", binding.request_id),
        quota_units: 1,
        maximum_tokens: 1,
        authority_epoch: 1,
        valid_until_ms: 900,
    }).expect("real reserve");
    control.assign(&binding.request_id, 2, Assignment {
        worker_id: "test.worker".into(),
        worker_generation: 1,
        assignment_digest: "f".repeat(64),
    }).expect("real assign");
}

fn open_assigned(root: &Path, id: &str) -> (DurableInferenceControl, F32RawBindingV1) {
    let mut control = DurableInferenceControl::open(root.join("control.journal"), 128)
        .expect("real owner");
    let binding = binding(id);
    assign(&mut control, &binding);
    (control, binding)
}

fn raw() -> Vec<u8> {
    // Literal byte pattern only. No floating-point calculation or model.
    (0..F32_LOGITS_BYTES_V1).map(|index| (index % 251) as u8).collect()
}

fn emit(root: &Path, name: &str, value: serde_json::Value) {
    let result = serde_json::json!({
        "schema": "hepta.f32_raw.filesystem_control.v1",
        "name": name,
        "status": "passed",
        "model_calls": 0,
        "native_calls": 0,
        "authority_claim": false,
        "facts": value,
    });
    let encoded = serde_json::to_vec_pretty(&result).expect("encode actual");
    assert!(encoded.len() <= 32 * 1024);
    create_file(&root.join("CASE_RESULT.json"), &encoded);
    println!("F32_RAW_CONTROL {}", serde_json::to_string(&result).expect("stdout JSON"));
}

fn facts(readback: &F32RawReadbackV1) -> serde_json::Value {
    serde_json::json!({
        "record": readback.record,
        "file_status": format!("{:?}", readback.file_status),
        "returned_bytes": readback.bytes.as_ref().map(Vec::len),
        "observed_digest": readback.observed_digest,
        "complete_retention_verified": readback.complete_retention_verified(),
        "profile_shape_matches": readback.profile_shape_matches(),
        "native_validated": readback.native_validated(),
        "execution_authorized": readback.execution_authorized(),
        "redispatch_allowed": readback.redispatch_allowed(),
    })
}

#[test]
fn full_profile_roundtrip_and_duplicate_fence() {
    let root = case_root("full-profile");
    let path = root.join("control.journal");
    let (mut control, binding) = open_assigned(&root, "full");
    assert!(matches!(DurableInferenceControl::open(&path, 128), Err(Error::WriterUnavailable)));
    control.begin_f32_raw_v1(110, binding.clone()).expect("intent");
    let bytes = raw();
    let result = control.retain_f32_raw_v1(120, &binding,
        observation(F32RawProducerClaimV1::Returned), &bytes).expect("retain");
    assert_eq!(result.bytes.as_deref(), Some(bytes.as_slice()));
    assert!(result.complete_retention_verified() && result.profile_shape_matches());
    assert!(!result.native_validated() && !result.execution_authorized() && !result.redispatch_allowed());
    assert_eq!(control.get("full").expect("owner").state, RequestState::Assigned);
    let before = fs::read(&path).expect("journal before duplicate");
    assert!(before.len() < 65_536, "full raw is outside the small control journal");
    assert_eq!(control.begin_f32_raw_v1(121, binding.clone()), Err(Error::Conflict));
    assert!(matches!(control.retain_f32_raw_v1(121, &binding,
        observation(F32RawProducerClaimV1::Returned), &bytes), Err(Error::Conflict)));
    assert_eq!(fs::read(&path).expect("journal after duplicate"), before);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, 128).expect("cold reopen");
    let after = reopened.inspect_f32_raw_original_v1(&binding).expect("cold original read");
    assert_eq!(after, result);
    emit(&root, "full_profile_roundtrip_and_duplicate_fence", facts(&after));
}

#[test]
fn wrong_shape_and_nonfinite_words_are_retained_without_native_claim() {
    let root = case_root("raw-negative");
    let (mut control, first) = open_assigned(&root, "shape");
    control.begin_f32_raw_v1(110, first.clone()).expect("shape intent");
    let short = [0_u8, 0, 0xc0, 0x7f, 1, 2, 3];
    let result = control.retain_f32_raw_v1(120, &first,
        observation(F32RawProducerClaimV1::Failed), &short).expect("short preserved");
    assert_eq!(result.bytes.as_deref(), Some(short.as_slice()));
    assert!(result.complete_retention_verified());
    assert!(!result.profile_shape_matches() && !result.native_validated());
    let second = binding("nonfinite");
    assign(&mut control, &second);
    control.begin_f32_raw_v1(130, second.clone()).expect("nonfinite intent");
    let mut words = vec![0_u8; F32_LOGITS_BYTES_V1];
    for word in words.chunks_exact_mut(4) {
        word.copy_from_slice(&[0, 0, 0xc0, 0x7f]);
    }
    let full = control.retain_f32_raw_v1(140, &second,
        observation(F32RawProducerClaimV1::Returned), &words).expect("all raw words preserved");
    assert_eq!(full.bytes.as_deref(), Some(words.as_slice()));
    assert!(full.profile_shape_matches());
    assert!(!full.native_validated());
    emit(&root, "wrong_shape_and_nonfinite_words_are_retained_without_native_claim",
        serde_json::json!({"short": facts(&result), "full_raw": facts(&full),
            "finite_scan_performed": false}));
}

#[test]
fn late_and_indeterminate_claims_do_not_settle_owner() {
    let root = case_root("late-unknown");
    let (mut control, late) = open_assigned(&root, "late");
    control.begin_f32_raw_v1(110, late.clone()).expect("intent");
    control.cancel("late", 3).expect("real cancellation");
    let kept = control.retain_f32_raw_v1(1_001, &late,
        observation(F32RawProducerClaimV1::Returned), &[1, 2, 3]).expect("late bytes");
    assert!(kept.record.write.as_ref().expect("plan").late_or_owner_no_longer_assigned);
    assert_eq!(control.get("late").expect("owner").state, RequestState::Cancelling);
    let unknown = binding("unknown");
    assign(&mut control, &unknown);
    control.begin_f32_raw_v1(110, unknown.clone()).expect("unknown intent");
    let mut unknown_observation = observation(F32RawProducerClaimV1::Indeterminate);
    unknown_observation.selected_head_digest = None;
    unknown_observation.hidden_digest = None;
    let pending = control.retain_f32_raw_v1(120, &unknown,
        unknown_observation, &[4, 5]).expect("unknown bytes");
    assert_eq!(pending.record.write.as_ref().expect("plan").observation.cpu_us, None);
    assert_eq!(control.get("unknown").expect("owner").state, RequestState::Assigned);
    assert!(!pending.native_validated() && !pending.redispatch_allowed());
    let before = fs::read(root.join("control.journal")).expect("before");
    assert!(control.begin_f32_raw_v1(121, unknown).is_err());
    assert_eq!(fs::read(root.join("control.journal")).expect("after"), before);
    emit(&root, "late_and_indeterminate_claims_do_not_settle_owner",
        serde_json::json!({"late": facts(&kept), "indeterminate": facts(&pending)}));
}

#[test]
fn admission_and_input_caps_reject_before_sidecar_io() {
    let root = case_root("admission-caps");
    let (mut control, valid) = open_assigned(&root, "caps");
    let path = root.join("control.journal");
    let before = fs::read(&path).expect("before");
    let mut zero_generation = valid.clone();
    zero_generation.field_generation = 0;
    assert!(control.begin_f32_raw_v1(110, zero_generation).is_err());
    let mut other_head = valid.clone();
    other_head.parent_head_digest = "1".repeat(64);
    assert_eq!(control.begin_f32_raw_v1(110, other_head), Err(Error::Conflict));
    assert_eq!(control.begin_f32_raw_v1(900, valid.clone()), Err(Error::InvalidTransition));
    assert_eq!(fs::read(&path).expect("unchanged"), before);
    control.begin_f32_raw_v1(110, valid.clone()).expect("valid intent");
    let after_intent = fs::read(&path).expect("intent bytes");
    assert!(matches!(control.retain_f32_raw_v1(120, &valid,
        observation(F32RawProducerClaimV1::Returned), &vec![0; MAX_F32_RAW_BYTES_V1 + 1]),
        Err(Error::CapacityExceeded)));
    let mut wrong_selected = observation(F32RawProducerClaimV1::Returned);
    wrong_selected.selected_head_digest = Some("1".repeat(64));
    assert!(matches!(control.retain_f32_raw_v1(120, &valid, wrong_selected, &[0]),
        Err(Error::Conflict)));
    assert_eq!(fs::read(&path).expect("no write plan"), after_intent);
    let readback = control.inspect_f32_raw_original_v1(&valid).expect("metadata original");
    assert_eq!(readback.record.phase, F32RawPhaseV1::Admitted);
    assert_eq!(readback.file_status, F32RawFileStatusV1::Missing);
    assert!(!readback.redispatch_allowed());
    emit(&root, "admission_and_input_caps_reject_before_sidecar_io", facts(&readback));
}

#[test]
fn existing_raw_is_not_overwritten_or_reexecuted() {
    let root = case_root("existing-raw");
    let path = root.join("control.journal");
    let (mut control, binding) = open_assigned(&root, "existing");
    let intent = control.begin_f32_raw_v1(110, binding.clone()).expect("intent");
    let raw_path = sidecar::sidecar_path(&path, &intent.binding_digest).expect("fixed path");
    let mut builder = fs::DirBuilder::new();
    #[cfg(unix)]
    builder.mode(0o700);
    builder.create(raw_path.parent().expect("root")).expect("fixture directory");
    create_file(&raw_path, &[9, 8, 7]);
    let original = fs::read(&raw_path).expect("original");
    assert!(matches!(control.retain_f32_raw_v1(120, &binding,
        observation(F32RawProducerClaimV1::Returned), &raw()), Err(Error::Io(_))));
    assert!(control.poisoned);
    assert!(matches!(control.inspect_f32_raw_original_v1(&binding), Err(Error::WriterUnavailable)));
    assert_eq!(fs::read(&raw_path).expect("untouched"), original);
    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, 128).expect("read original after reopen");
    let kept = reopened.inspect_f32_raw_original_v1(&binding).expect("partial original");
    assert_eq!(kept.record.phase, F32RawPhaseV1::Writing);
    assert_eq!(kept.file_status, F32RawFileStatusV1::Partial);
    assert_eq!(kept.bytes.as_deref(), Some(original.as_slice()));
    assert!(reopened.begin_f32_raw_v1(121, binding.clone()).is_err());
    assert!(reopened.retain_f32_raw_v1(121, &binding,
        observation(F32RawProducerClaimV1::Returned), &raw()).is_err());
    emit(&root, "existing_raw_is_not_overwritten_or_reexecuted", facts(&kept));
}

#[cfg(unix)]
#[test]
fn tamper_symlink_and_hardlink_do_not_verify() {
    let root = case_root("readback-paths");
    let (mut control, first) = open_assigned(&root, "tamper");
    control.begin_f32_raw_v1(110, first.clone()).expect("intent");
    let original = control.retain_f32_raw_v1(120, &first,
        observation(F32RawProducerClaimV1::Returned), &[1, 2, 3, 4]).expect("retained");
    let path = sidecar::sidecar_path(&root.join("control.journal"),
        &original.record.binding_digest).expect("path");
    let mut changed = OpenOptions::new().write(true).open(&path).expect("fixture mutation");
    changed.write_all(&[8]).expect("replace first byte");
    changed.sync_all().expect("sync mutation");
    let mismatch = control.inspect_f32_raw_original_v1(&first).expect("mismatch returned");
    assert_eq!(mismatch.file_status, F32RawFileStatusV1::DigestMismatch);
    assert_eq!(mismatch.bytes.as_deref(), Some([8, 2, 3, 4].as_slice()));
    assert!(!mismatch.complete_retention_verified());
    let mut invalid_paths = Vec::new();
    for (id, hard) in [("symlink", false), ("hardlink", true)] {
        let bound = binding(id);
        assign(&mut control, &bound);
        control.begin_f32_raw_v1(130, bound.clone()).expect("path intent");
        let retained = control.retain_f32_raw_v1(140, &bound,
            observation(F32RawProducerClaimV1::Returned), &[4, 3, 2, 1]).expect("path retained");
        let path = sidecar::sidecar_path(&root.join("control.journal"),
            &retained.record.binding_digest).expect("path");
        let backup = root.join(format!("{id}.preserved.raw"));
        if hard {
            fs::hard_link(&path, &backup).expect("owned fixture link");
        } else {
            fs::rename(&path, &backup).expect("preserve original fixture");
            std::os::unix::fs::symlink(&backup, &path).expect("owned fixture symlink");
        }
        assert!(matches!(control.inspect_f32_raw_original_v1(&bound),
            Err(Error::InvalidIdentity(_))));
        assert_eq!(fs::read(&backup).expect("original bytes preserved"), [4, 3, 2, 1]);
        invalid_paths.push(id);
    }
    emit(&root, "tamper_symlink_and_hardlink_do_not_verify",
        serde_json::json!({"tamper": facts(&mismatch), "rejected_path_cases": invalid_paths,
            "hostile_same_uid_race_tested": false}));
}

#[test]
fn reserved_metadata_blocks_other_append_without_payload_in_journal() {
    let root = case_root("budget");
    let path = root.join("control.journal");
    let (mut control, binding) = open_assigned(&root, "budget");
    control.begin_f32_raw_v1(110, binding).expect("intent");
    assert_eq!(control.f32_raw.pending_record_bytes(), 2 * MAX_EVENT_BYTES as u64);
    let before = fs::read(&path).expect("original journal");
    let actual_count = control.journal_bytes;
    // Explicit accounting fault injection, not a disk-full or fsync experiment.
    control.journal_bytes = super::super::MAX_JOURNAL_BYTES - 2 * MAX_EVENT_BYTES as u64;
    assert_eq!(control.append("\n"), Err(Error::CapacityExceeded));
    assert_eq!(fs::read(&path).expect("no append"), before);
    assert!(!control.poisoned);
    control.journal_bytes = actual_count;
    emit(&root, "reserved_metadata_blocks_other_append_without_payload_in_journal",
        serde_json::json!({"pending_reserved_bytes": control.f32_raw.pending_record_bytes(),
            "journal_actual_bytes": before.len(), "synthetic_counter_boundary": true,
            "disk_full_injected": false, "q24_event_cap_unchanged": 65536}));
}

#[test]
fn partial_journal_is_preserved_and_cold_open_refuses() {
    let root = case_root("partial-journal");
    let path = root.join("control.journal");
    let (mut control, binding) = open_assigned(&root, "partial");
    control.begin_f32_raw_v1(110, binding.clone()).expect("intent");
    let retained = control.retain_f32_raw_v1(120, &binding,
        observation(F32RawProducerClaimV1::Returned), &raw()).expect("retained");
    let raw_path = sidecar::sidecar_path(&path, &retained.record.binding_digest).expect("raw path");
    let raw_before = fs::read(&raw_path).expect("raw before");
    drop(control);
    let mut journal = OpenOptions::new().append(true).open(&path).expect("fixture append");
    journal.write_all(b"f32-raw-logits-v1|{\"kind\":\"retained\"").expect("partial bytes");
    journal.sync_all().expect("sync partial fixture");
    drop(journal);
    let before = fs::read(&path).expect("damaged original");
    assert!(matches!(DurableInferenceControl::open(&path, 128),
        Err(Error::CorruptJournal("incomplete line"))));
    assert_eq!(fs::read(&path).expect("no repair"), before);
    assert_eq!(fs::read(&raw_path).expect("raw untouched"), raw_before);
    emit(&root, "partial_journal_is_preserved_and_cold_open_refuses",
        serde_json::json!({"journal_bytes": before.len(),
            "raw_bytes": raw_before.len(), "raw_digest": Digest32::of_bytes(&raw_before).to_string(),
            "automatic_repair": false, "automatic_retry": false}));
}

pub(super) fn pause_at(stage: &str) {
    if std::env::var("PFT_F32_RAW_CRASH_CHILD").as_deref() != Ok("1") {
        return;
    }
    let Ok(selected) = std::env::var("PFT_F32_RAW_CRASH_STAGE") else {
        return;
    };
    if selected != stage {
        return;
    }
    assert!(matches!(stage, "after_intent" | "after_raw_chunk" | "after_raw_sync" | "after_commit"));
    let root = PathBuf::from(std::env::var_os("PFT_F32_RAW_CRASH_ROOT").expect("crash root"));
    create_file(&root.join("READY"), stage.as_bytes());
    // Only the explicitly selected ignored child test can enter here.
    // Its owning parent sends SIGKILL and waits; there is no producer retry.
    loop {
        std::thread::park_timeout(Duration::from_secs(1));
    }
}

struct OwnedCrashChild {
    child: Option<Child>,
}

impl Drop for OwnedCrashChild {
    fn drop(&mut self) {
        if let Some(child) = &mut self.child {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

#[cfg(unix)]
fn crash_case(stage: &str, phase: F32RawPhaseV1, expected_bytes: Option<usize>, complete: bool) {
    use std::os::unix::process::ExitStatusExt;
    let root = case_root(stage);
    let stdout = OpenOptions::new().write(true).create_new(true).mode(0o600)
        .open(root.join("child.stdout")).expect("stdout create-only");
    let stderr = OpenOptions::new().write(true).create_new(true).mode(0o600)
        .open(root.join("child.stderr")).expect("stderr create-only");
    let started = Instant::now();
    let child = Command::new(std::env::current_exe().expect("current fixed test executable"))
        .args(["--exact", "durable_control::f32_raw::tests::crash_child",
            "--ignored", "--nocapture", "--test-threads=1"])
        .env("PFT_F32_RAW_CRASH_CHILD", "1")
        .env("PFT_F32_RAW_CRASH_STAGE", stage)
        .env("PFT_F32_RAW_CRASH_ROOT", &root)
        .stdin(Stdio::null())
        .stdout(Stdio::from(stdout))
        .stderr(Stdio::from(stderr))
        .spawn().expect("single spawn: any error stops without retry");
    let mut owned = OwnedCrashChild { child: Some(child) };
    let deadline = Instant::now() + Duration::from_secs(3);
    loop {
        if root.join("READY").exists() {
            assert_eq!(fs::read(root.join("READY")).expect("ready original"), stage.as_bytes());
            break;
        }
        let status = owned.child.as_mut().expect("owned").try_wait().expect("observe");
        assert!(status.is_none(), "child ended before its fixed interruption point");
        assert!(Instant::now() < deadline, "interruption point deadline");
        std::thread::sleep(Duration::from_millis(5));
    }
    let child = owned.child.as_mut().expect("owned child");
    let child_id = child.id();
    child.kill().expect("one SIGKILL");
    let status = child.wait().expect("observed original terminal");
    owned.child = None;
    assert_eq!(status.signal(), Some(9));
    let elapsed_us = started.elapsed().as_micros();
    for name in ["child.stdout", "child.stderr"] {
        assert!(fs::metadata(root.join(name)).expect("closed child log").len() <= 65_536);
    }
    let path = root.join("control.journal");
    let mut control = DurableInferenceControl::open(&path, 128).expect("real cold replay");
    let binding = binding("crash");
    let readback = control.inspect_f32_raw_original_v1(&binding).expect("original bytes only");
    assert_eq!(readback.record.phase, phase);
    assert_eq!(readback.bytes.as_ref().map(Vec::len), expected_bytes);
    assert_eq!(readback.complete_retention_verified(), complete);
    assert!(!readback.redispatch_allowed() && !readback.native_validated());
    if let Some(bytes) = &readback.bytes {
        assert_eq!(bytes.as_slice(), &raw()[..bytes.len()]);
    }
    if phase == F32RawPhaseV1::Writing {
        assert_eq!(readback.file_status,
            if expected_bytes == Some(F32_LOGITS_BYTES_V1) {
                F32RawFileStatusV1::Exact
            } else {
                F32RawFileStatusV1::Partial
            });
    }
    let before = fs::read(&path).expect("before repeated intent");
    assert!(control.begin_f32_raw_v1(130, binding.clone()).is_err());
    if phase != F32RawPhaseV1::Admitted {
        assert!(control.retain_f32_raw_v1(130, &binding,
            observation(F32RawProducerClaimV1::Returned), &raw()).is_err());
    }
    assert_eq!(fs::read(&path).expect("no recovery append"), before);
    emit(&root, stage, serde_json::json!({
        "readback": facts(&readback),
        "owned_child_pid": child_id,
        "wait_status": status.to_string(),
        "signal": status.signal(),
        "signals_sent": 1,
        "child_elapsed_us_observed": elapsed_us.to_string(),
        "child_cpu_us": null,
        "child_peak_rss_bytes": null,
        "power_loss_test": false,
        "producer_callbacks": 0,
        "automatic_replay": false
    }));
}

#[cfg(unix)]
#[test]
fn crash_after_intent() {
    crash_case("after_intent", F32RawPhaseV1::Admitted, None, false);
}

#[cfg(unix)]
#[test]
fn crash_after_first_payload_chunk() {
    crash_case("after_raw_chunk", F32RawPhaseV1::Writing, Some(65_536), false);
}

#[cfg(unix)]
#[test]
fn crash_after_payload_sync_is_not_silently_finalized() {
    crash_case("after_raw_sync", F32RawPhaseV1::Writing, Some(F32_LOGITS_BYTES_V1), false);
}

#[cfg(unix)]
#[test]
fn crash_after_receipt_commit_recovers_complete_original() {
    crash_case("after_commit", F32RawPhaseV1::Retained, Some(F32_LOGITS_BYTES_V1), true);
}

#[test]
#[ignore = "only the four owning new controls launch this exact child"]
fn crash_child() {
    assert_eq!(std::env::var("PFT_F32_RAW_CRASH_CHILD").as_deref(), Ok("1"));
    let selected = std::env::var("PFT_F32_RAW_CRASH_STAGE").expect("explicit child stage");
    assert!(matches!(selected.as_str(),
        "after_intent" | "after_raw_chunk" | "after_raw_sync" | "after_commit"));
    let root = PathBuf::from(std::env::var_os("PFT_F32_RAW_CRASH_ROOT").expect("explicit child root"));
    create_file(&root.join("CHILD_INTENT.json"), serde_json::to_string(
        &serde_json::json!({"stage": selected, "producer_callbacks": 0,
            "source": "durable_control::f32_raw::tests::crash_child"}))
        .expect("child intent JSON").as_bytes());
    let (mut control, binding) = open_assigned(&root, "crash");
    control.begin_f32_raw_v1(110, binding.clone()).expect("persist intent");
    control.retain_f32_raw_v1(120, &binding,
        observation(F32RawProducerClaimV1::Returned), &raw()).expect("retain");
    panic!("the selected test pause must be reached before ordinary return");
}
