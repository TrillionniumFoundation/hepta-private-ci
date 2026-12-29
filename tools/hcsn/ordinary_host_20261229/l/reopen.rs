
/// Child process for the exact temporary fixture only. No runtime handle,
/// provider credentials, observer client or side-effect API is supplied.
#[test]
#[ignore = "invoked only on the closed temporary journal from the paired test"]
fn int02_child_journal() -> TestResult<()> {
    use codex_hepta_types::Digest32;
    let home = std::env::temp_dir().canonicalize()?;
    let journal = std::path::PathBuf::from(std::env::var_os("INT02_JOURNAL").ok_or("fixture missing")?)
        .canonicalize()?;
    if !journal.starts_with(&home) || journal.file_name() != Some(std::ffi::OsStr::new("paired.journal")) {
        return Err("not a private fixture journal".into());
    }
    if journal.metadata()?.len() > 64 * 1024 * 1024 { return Err("journal size bound".into()); }
    let id = std::env::var("INT02_REQUEST_ID")?;
    let control = DurableInferenceControl::open(&journal, 8)?;
    let record = control.native_capture_record(&id)?.ok_or("capture absent in second process")?;
    let response = record.response.as_ref().ok_or("response absent in second process")?;
    assert_eq!(record.request.attempt_id, std::env::var("INT02_ATTEMPT")?);
    assert_eq!(record.request.request_digest, std::env::var("INT02_REQUEST_DIGEST")?);
    assert_eq!(response.response_digest, std::env::var("INT02_RESPONSE_DIGEST")?);
    assert_eq!(Digest32::of_bytes(record.request.request_json.as_bytes()).to_string(), record.request.request_digest);
    assert_eq!(Digest32::of_bytes(response.response_json.as_bytes()).to_string(), response.response_digest);
    let payload: NativeObserverPayloadV1 = serde_json::from_str(&record.request.request_json)?;
    payload.binding()?;
    assert!(control.native_record(&id).is_some());
    Ok(())
}

fn child_read(
    journal: &std::path::Path,
    id: &str,
    record: &codex_hepta_infer_core::durable_control::capture::NativeCaptureRecordV1,
) -> TestResult<()> {
    use codex_hepta_types::Digest32;
    if journal.metadata()?.len() > 64 * 1024 * 1024 { return Err("journal size bound".into()); }
    let before = Digest32::of_bytes(&std::fs::read(journal)?);
    let output = std::process::Command::new(std::env::current_exe()?)
        .args(["--ignored", "--exact", "--test-threads=1", "int02_child_journal"])
        .env_clear()
        .env("HOME", std::env::temp_dir())
        .env("TMPDIR", std::env::temp_dir())
        .env("INT02_JOURNAL", journal)
        .env("INT02_REQUEST_ID", id)
        .env("INT02_ATTEMPT", &record.request.attempt_id)
        .env("INT02_REQUEST_DIGEST", &record.request.request_digest)
        .env("INT02_RESPONSE_DIGEST", &record.response.as_ref().ok_or("missing response")?.response_digest)
        .output()?;
    if !output.status.success() || !String::from_utf8_lossy(&output.stdout).contains("1 passed; 0 failed;") {
        return Err("second process did not verify exact record".into());
    }
    assert_eq!(before, Digest32::of_bytes(&std::fs::read(journal)?));
    Ok(())
}
