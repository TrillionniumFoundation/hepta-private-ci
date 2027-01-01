//! Real-file lifecycle checks for the original owner's borrowed terminal view.
use super::super::super::tests::journal_bytes;
use super::*;

fn start_from(
    owner: &mut DurableInferenceControl,
    template: &NativeRunRecord,
    id: &str,
) -> TestResult {
    let mut native_request = template.request.clone();
    native_request.request_id = id.to_string();
    owner.reserve_native(native_request, 1)?;
    let mut dispatch = template.dispatch.clone().ok_or("template dispatch")?;
    dispatch.codex_source_admission_digest = Some(digest("source").to_string());
    dispatch.codex_home_digest = Some(digest("home").to_string());
    dispatch.codex_connection_id = Some(1);
    dispatch.codex_session_id = Some("fixture-session".to_string());
    dispatch.codex_deadline_ms = Some(1000);
    dispatch.codex_authority_epoch = Some(1);
    dispatch.codex_revocation_revision = Some(1);
    dispatch.codex_revocation_head_sha256 = Some(digest("revocation").to_string());
    dispatch.codex_authority_witness_sha256 = Some(digest("witness").to_string());
    owner.dispatch_native(id, dispatch)?;
    owner.native_started(id, template.turn_id.clone().ok_or("template turn")?)?;
    Ok(())
}

#[test]
fn terminal_read_borrows_exact_original_without_capture_or_writes() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
    let native = physical(&mut owner, "one")?;
    let bytes = journal_bytes(&owner.file)?;
    let read = owner.native_terminal_read("one")?;
    assert_eq!(read.record(), &native);
    assert_eq!(Some(read.dispatch()), native.dispatch.as_ref());
    assert_eq!(Some(read.output()), native.observation.as_ref());
    assert_eq!(read.capture(), None);
    assert!(std::ptr::eq(
        read.record(),
        owner
            .native_record("one")
            .ok_or("original physical record")?
    ));
    assert_eq!(read.output().observed_output_tokens, None);
    // The old fixture has no claim-time frontier. Reading its actual terminal
    // preserves quarantine and cannot upgrade it to an authorized success.
    assert_eq!(
        read.output().boundary_status,
        NativeBoundaryStatus::Quarantined
    );
    assert!(!read.output().succeeded());
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    Ok(())
}

#[test]
fn terminal_read_preserves_pending_and_response_across_original_file_reopen() -> TestResult {
    let directory = Directory::new()?;
    let native;
    let pending;
    {
        let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
        native = physical(&mut owner, "one")?;
        pending = owner.begin_native_capture(request(&native)?)?;
        let bytes = journal_bytes(&owner.file)?;
        assert_eq!(owner.native_terminal_read("one")?.capture(), Some(&pending));
        assert_eq!(journal_bytes(&owner.file)?, bytes);
    }
    let response;
    {
        let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
        let bytes = journal_bytes(&owner.file)?;
        let read = owner.native_terminal_read("one")?;
        assert_eq!(read.record(), &native);
        assert_eq!(read.capture(), Some(&pending));
        assert_eq!(journal_bytes(&owner.file)?, bytes);
        response = owner.record_native_capture_response(
            "one",
            &pending.request.attempt_id,
            &pending.request.request_digest,
            r#"{"claim":"original-untrusted-response"}"#.to_string(),
        )?;
    }
    let owner = DurableInferenceControl::open(directory.path(), 2)?;
    let bytes = journal_bytes(&owner.file)?;
    let read = owner.native_terminal_read("one")?;
    assert_eq!(read.record(), &native);
    assert_eq!(read.capture(), Some(&response));
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    Ok(())
}

#[test]
fn terminal_read_refuses_missing_reserved_stopped_and_unknown_without_freeing_slot() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 8)?;
    let template = physical(&mut owner, "template")?;
    let mut pending = template.request.clone();
    pending.request_id = "pending".to_string();
    owner.reserve_native(pending, 1)?;
    let bytes = journal_bytes(&owner.file)?;
    assert_eq!(
        owner.native_terminal_read("missing"),
        Err(Error::RequestNotFound)
    );
    assert_eq!(
        owner.native_terminal_read("pending"),
        Err(Error::TerminalObservationMissing)
    );
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    owner.stop_native_before_dispatch("pending", "fixture stop".to_string())?;
    let bytes = journal_bytes(&owner.file)?;
    assert_eq!(
        owner.native_terminal_read("pending"),
        Err(Error::TerminalObservationMissing)
    );
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    start_from(&mut owner, &template, "unknown")?;
    let mut output = template.observation.clone().ok_or("template observation")?;
    output.terminal_observed = false;
    output.status = NativeRunStatus::Indeterminate;
    output.boundary_status = NativeBoundaryStatus::Indeterminate;
    output.stop_reason = None;
    output.codex_terminal_correlation_digest = None;
    let unknown = owner.settle_native("unknown", output)?;
    let bytes = journal_bytes(&owner.file)?;
    assert_eq!(
        owner.native_terminal_read("unknown"),
        Err(Error::TerminalObservationMissing)
    );
    assert_eq!(owner.native_record("unknown"), Some(&unknown));
    let mut next = template.request.clone();
    next.request_id = "next".to_string();
    assert_eq!(owner.reserve_native(next, 1), Err(Error::CapacityExceeded));
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    Ok(())
}

#[test]
fn terminal_read_keeps_failed_cancelled_and_lost_authority_facts() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 8)?;
    let template = physical(&mut owner, "template")?;
    for (id, status, authority, cancel) in [
        (
            "failed",
            NativeRunStatus::Failed,
            NativeOwnerAuthority::ObservedReady,
            false,
        ),
        (
            "interrupted",
            NativeRunStatus::Interrupted,
            NativeOwnerAuthority::ObservedReady,
            false,
        ),
        (
            "cancelled",
            NativeRunStatus::Completed,
            NativeOwnerAuthority::ObservedReady,
            true,
        ),
        (
            "lost",
            NativeRunStatus::Completed,
            NativeOwnerAuthority::Lost {
                reason: "owner changed".to_string(),
            },
            false,
        ),
        (
            "unverified",
            NativeRunStatus::Completed,
            NativeOwnerAuthority::Unverified,
            false,
        ),
    ] {
        start_from(&mut owner, &template, id)?;
        if cancel {
            owner.cancel_native(id)?;
        }
        let mut output = template.observation.clone().ok_or("template observation")?;
        output.status = status;
        output.owner_authority = authority;
        output.stop_reason = None;
        output.boundary_status = match status {
            NativeRunStatus::Failed => NativeBoundaryStatus::Failed,
            NativeRunStatus::Interrupted => NativeBoundaryStatus::Interrupted,
            NativeRunStatus::Completed => NativeBoundaryStatus::Succeeded,
            NativeRunStatus::Indeterminate => return Err("unexpected fixture status".into()),
        };
        let terminal = owner.settle_native(id, output)?;
        let bytes = journal_bytes(&owner.file)?;
        let read = owner.native_terminal_read(id)?;
        assert_eq!(read.record(), &terminal);
        assert_eq!(Some(read.output()), terminal.observation.as_ref());
        assert_eq!(read.capture(), None);
        assert!(!read.output().succeeded());
        if cancel {
            assert_eq!(
                read.output().boundary_status,
                NativeBoundaryStatus::Cancelled
            );
        }
        assert_eq!(journal_bytes(&owner.file)?, bytes);
    }
    Ok(())
}

#[test]
fn terminal_read_rejects_old_capture_after_real_usage_revision_without_repair() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
    let native = physical(&mut owner, "one")?;
    let original = owner.begin_native_capture(request(&native)?)?;
    let mut refined = native.observation.clone().ok_or("fixture observation")?;
    refined.observed_output_tokens = Some(7);
    let updated = owner.settle_native("one", refined)?;
    assert_ne!(updated.revision, native.revision);
    let bytes = journal_bytes(&owner.file)?;
    assert_eq!(owner.native_terminal_read("one"), Err(Error::Conflict));
    assert_eq!(owner.native_record("one"), Some(&updated));
    assert_eq!(owner.capture.records.get("one"), Some(&original));
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    Ok(())
}

#[test]
fn terminal_read_poison_fences_existing_and_missing_until_explicit_reopen() -> TestResult {
    let directory = Directory::new()?;
    let native;
    let pending;
    {
        let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
        native = physical(&mut owner, "one")?;
        pending = owner.begin_native_capture(request(&native)?)?;
        let failed_path = directory.0.join("terminal-read-only-sink");
        let created = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&failed_path)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            created.set_permissions(fs::Permissions::from_mode(0o600))?;
        }
        drop(created);
        let read_only = OpenOptions::new().read(true).open(failed_path)?;
        let locked = std::mem::replace(&mut owner.file, read_only);
        assert!(
            owner
                .record_native_capture_response(
                    "one",
                    &pending.request.attempt_id,
                    &pending.request.request_digest,
                    "{}".to_string()
                )
                .is_err()
        );
        let bytes = journal_bytes(&locked)?;
        // The old diagnostic Option is not a source-bound view after an
        // uncertain persistence failure.
        assert_eq!(owner.native_record("one"), Some(&native));
        assert_eq!(
            owner.native_terminal_read("one"),
            Err(Error::WriterUnavailable)
        );
        assert_eq!(
            owner.native_terminal_read("missing"),
            Err(Error::WriterUnavailable)
        );
        assert_eq!(journal_bytes(&locked)?, bytes);
        drop(owner);
        drop(locked);
    }
    let owner = DurableInferenceControl::open(directory.path(), 2)?;
    let bytes = journal_bytes(&owner.file)?;
    let read = owner.native_terminal_read("one")?;
    assert_eq!(read.record(), &native);
    assert_eq!(read.capture(), Some(&pending));
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    Ok(())
}

#[test]
fn terminal_read_preserves_exact_request_capture_after_later_independent_terminal() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 4)?;
    let first = physical(&mut owner, "first")?;
    let first_capture = owner.begin_native_capture(request(&first)?)?;
    let second = physical(&mut owner, "second")?;
    let second_capture = owner.begin_native_capture(request(&second)?)?;
    assert_ne!(
        first_capture.request.attempt_id,
        second_capture.request.attempt_id
    );
    let bytes = journal_bytes(&owner.file)?;
    for (id, native, capture) in [
        ("first", &first, &first_capture),
        ("second", &second, &second_capture),
    ] {
        let read = owner.native_terminal_read(id)?;
        assert_eq!(read.record(), native);
        assert_eq!(read.capture(), Some(capture));
    }
    assert_eq!(journal_bytes(&owner.file)?, bytes);
    Ok(())
}
