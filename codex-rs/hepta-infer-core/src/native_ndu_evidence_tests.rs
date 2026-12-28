//! Real journal-file regression cases. Synthetic numbers are test data only.

use super::super::NativeDispatch;
use super::super::NativeRequest;
use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use serde_json::json;
use std::fs;

struct TestDirectory(std::path::PathBuf);
impl TestDirectory {
    fn new() -> std::io::Result<Self> {
        static SERIAL: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
        let serial = SERIAL.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        let nanos = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_err(std::io::Error::other)?
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "hepta-native-ndu-evidence-{}-{nanos}-{serial}",
            std::process::id()
        ));
        let mut builder = std::fs::DirBuilder::new();
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(&path)?;
        Ok(Self(path))
    }
    fn path(&self) -> &std::path::Path {
        &self.0
    }
}
impl Drop for TestDirectory {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn dispatch() -> NativeDispatch {
    let d = Digest32::of_bytes(b"fixed dispatch").to_string();
    NativeDispatch {
        thread_id: "thread".into(),
        model_provider: "provider".into(),
        context_digest: d.clone(),
        owner_context_digest: None,
        codex_payload_digest: Some(d.clone()),
        codex_request_digest: Some(d.clone()),
        app_server_version: Some("test-version".into()),
        protocol_id: Some("codex.app-server.v2".into()),
        codex_source_admission_digest: Some(d.clone()),
        codex_home_digest: Some(d.clone()),
        codex_connection_id: Some(1),
        codex_session_id: Some("session".into()),
        codex_deadline_ms: Some(100_000),
        codex_authority_epoch: Some(1),
        codex_revocation_revision: Some(1),
        codex_revocation_head_sha256: Some(d.clone()),
        codex_authority_witness_sha256: Some(d),
    }
}
fn owner(path: &std::path::Path) -> Result<DurableInferenceControl, Error> {
    let mut control = DurableInferenceControl::open(path, 4)?;
    control.reserve_native(
        NativeRequest {
            request_id: "step".into(),
            principal_id: "principal".into(),
            worker_generation: 1,
            model: "fixed-test-model".into(),
            payload_digest: Digest32::of_bytes(b"input").to_string(),
        },
        1,
    )?;
    Ok(control)
}
fn body(record: &NativeRunRecord, raw: &str) -> Result<String, Error> {
    Ok(json!({
        "schema":"hepta.native-generation.ndu-final-use.v1",
        "native_request_id":record.request.request_id,
        "owner_record_digest":native_ndu_record_digest_v1(record)?.to_string(),
        "numeric_test_value_q32":raw
    })
    .to_string())
}

fn journal_bytes(control: &mut DurableInferenceControl) -> Result<Vec<u8>, Error> {
    super::super::read_native_private_handle(
        &mut control.file,
        crate::durable_control::MAX_JOURNAL_BYTES,
    )
}

#[test]
fn native_ndu_evidence_preserves_dispatch_revision_abort_and_cold_readback()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    let (before, abort) = control.dispatch_native_with_pre_effect_abort("step", dispatch())?;
    let raw = body(&before, "-9007199254740993")?;
    let evidence = control.record_native_ndu_final_use("step", raw.clone())?;
    assert_eq!(control.native_record("step"), Some(&before));
    let bytes = journal_bytes(&mut control)?;
    assert_eq!(control.record_native_ndu_final_use("step", raw)?, evidence);
    assert_eq!(journal_bytes(&mut control)?, bytes);
    // The original one-shot token still matches the unchanged dispatch revision.
    let stopped = control.abort_native_before_effect(abort, "no external send".into())?;
    assert_eq!(stopped.state, NativeReservationState::Released);
    assert!(stopped.observation.is_none());
    drop(control);
    let reopened = DurableInferenceControl::open(&path, 4)?;
    assert_eq!(reopened.native_ndu_final_use("step")?, Some(&evidence));
    assert_eq!(reopened.native_record("step"), Some(&stopped));
    Ok(())
}

#[test]
fn native_ndu_evidence_rejects_wrong_stage_binding_and_replacement()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    let reserved = control.native_record("step").unwrap().clone();
    let before = journal_bytes(&mut control)?;
    assert!(
        control
            .record_native_ndu_final_use("step", body(&reserved, "1")?)
            .is_err()
    );
    assert_eq!(journal_bytes(&mut control)?, before);
    let live = control.dispatch_native("step", dispatch())?;
    let before = journal_bytes(&mut control)?;
    assert!(
        control
            .record_native_ndu_final_use("step", body(&reserved, "1")?)
            .is_err()
    );
    let wrong = body(&live, "1")?.replace("\"step\"", "\"other-step\"");
    assert!(control.record_native_ndu_final_use("step", wrong).is_err());
    assert_eq!(journal_bytes(&mut control)?, before);
    control.record_native_ndu_final_use("step", body(&live, "1")?)?;
    let saved = journal_bytes(&mut control)?;
    assert!(
        control
            .record_native_ndu_final_use("step", body(&live, "2")?)
            .is_err()
    );
    assert_eq!(journal_bytes(&mut control)?, saved);
    Ok(())
}

#[test]
fn native_ndu_evidence_bounds_json_and_rejects_cold_field_tampering()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    let live = control.dispatch_native("step", dispatch())?;
    let before = journal_bytes(&mut control)?;
    for bad in [
        "NaN".into(),
        "{\"x\":Infinity}".into(),
        "x".repeat(MAX_NATIVE_NDU_EVIDENCE_BYTES_V1 + 1),
    ] {
        assert!(control.record_native_ndu_final_use("step", bad).is_err());
        assert_eq!(journal_bytes(&mut control)?, before);
    }
    control.record_native_ndu_final_use("step", body(&live, "314159")?)?;
    drop(control);
    let original = fs::read_to_string(&path)?;
    let altered = original.replace("314159", "314160");
    assert_ne!(original, altered);
    fs::write(&path, altered)?;
    assert!(DurableInferenceControl::open(&path, 4).is_err());
    Ok(())
}

#[test]
fn native_ndu_evidence_write_failure_poisoning_never_creates_completion()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    let live = control.dispatch_native("step", dispatch())?;
    let before = journal_bytes(&mut control)?;
    // Controlled real-file fault at the existing append operation, not a mock
    // persistence return. This test owns the complete temporary directory.
    control.file = fs::File::open(&path)?;
    assert!(
        control
            .record_native_ndu_final_use("step", body(&live, "1")?)
            .is_err()
    );
    assert!(matches!(
        control.native_ndu_final_use("step"),
        Err(Error::WriterUnavailable)
    ));
    assert_eq!(control.native_record("step"), Some(&live));
    assert_eq!(journal_bytes(&mut control)?, before);
    Ok(())
}

#[path = "native_ndu_checkpoint_tests.rs"]
mod checkpoint;
