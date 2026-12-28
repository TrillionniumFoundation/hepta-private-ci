//! Original NDU evidence retained through the current maintenance formats.

use super::super::super as native;
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn native_checkpoint_retains_the_original_ndu_owner_after_abort_and_reopen()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    let (original, abort) = control.dispatch_native_with_pre_effect_abort("step", dispatch())?;
    let raw = body(&original, "17")?;
    let evidence = control.record_native_ndu_final_use("step", raw.clone())?;
    let stopped = control.abort_native_before_effect(abort, "no external send".into())?;
    control.compact_native_journal()?;
    assert_eq!(control.native_record("step"), Some(&stopped));
    assert_eq!(control.native_ndu_final_use("step")?, Some(&evidence));
    let before = native::read_native_private_handle(
        &mut control.file,
        crate::durable_control::MAX_JOURNAL_BYTES,
    )?;
    assert_eq!(control.record_native_ndu_final_use("step", raw)?, evidence);
    assert_eq!(
        native::read_native_private_handle(
            &mut control.file,
            crate::durable_control::MAX_JOURNAL_BYTES,
        )?,
        before
    );
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    assert_eq!(reopened.native_record("step"), Some(&stopped));
    assert_eq!(reopened.native_ndu_final_use("step")?, Some(&evidence));
    Ok(())
}

#[test]
fn mixed_prefix_retains_ndu_evidence_on_both_sides_of_the_dependency_cut()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    control.append(&"\n".repeat(/*n*/ 16 * 1024))?;
    let first = control.dispatch_native("step", dispatch())?;
    let first_evidence = control.record_native_ndu_final_use("step", body(&first, "19")?)?;
    control.native_started("step", "observed-turn".into())?;
    let settled = control.settle_native(
        "step",
        native::NativeRunOutput {
            thread_id: "thread".into(),
            turn_id: "observed-turn".into(),
            model: "fixed-test-model".into(),
            model_provider: "provider".into(),
            status: native::NativeRunStatus::Completed,
            boundary_status: native::NativeBoundaryStatus::Succeeded,
            output: "actual observed output".into(),
            observed_output_tokens: None,
            terminal_observed: true,
            stop_reason: None,
            owner_authority: native::NativeOwnerAuthority::ObservedReady,
            codex_terminal_correlation_digest: Some(Digest32::of_bytes(b"correlation").to_string()),
        },
    )?;
    let prefix = native::read_native_private_handle(
        &mut control.file,
        crate::durable_control::MAX_JOURNAL_BYTES,
    )?;
    let capture = crate::durable_control::capture::native_capture_request_v1(
        &settled,
        Digest32::of_bytes(b"capture-ledger"),
        Digest32::of_bytes(b"capture-observer"),
        Digest32::of_bytes(b"capture-predecessor"),
        "{}".into(),
    )?;
    control.begin_native_capture(capture.clone())?;
    let mut second_request = first.request.clone();
    second_request.request_id = "second-step".into();
    control.reserve_native(second_request, /*maximum_in_flight*/ 1)?;
    let (second, abort) =
        control.dispatch_native_with_pre_effect_abort("second-step", dispatch())?;
    let second_evidence =
        control.record_native_ndu_final_use("second-step", body(&second, "23")?)?;
    let before = native::read_native_private_handle(
        &mut control.file,
        crate::durable_control::MAX_JOURNAL_BYTES,
    )?;
    let capture_before = control.capture.records.clone();
    let reserved = control.journal_capacity_status().reserved_headroom_bytes;
    let receipt = control.compact_journal()?;
    assert!(receipt.after_bytes < receipt.before_bytes);
    assert_eq!(receipt.reserved_headroom_bytes, reserved);
    assert!(
        native::read_native_private_handle(
            &mut control.file,
            crate::durable_control::MAX_JOURNAL_BYTES,
        )?
        .ends_with(&before[prefix.len()..])
    );
    assert_eq!(control.native_record("step"), Some(&settled));
    assert_eq!(control.native_record("second-step"), Some(&second));
    assert_eq!(control.native_ndu_final_use("step")?, Some(&first_evidence));
    assert_eq!(
        control.native_ndu_final_use("second-step")?,
        Some(&second_evidence)
    );
    assert_eq!(control.capture.records, capture_before);
    let stopped = control.abort_native_before_effect(abort, "retained live abort proof".into())?;
    control.record_native_capture_response(
        &capture.native_request_id,
        &capture.attempt_id,
        &capture.request_digest,
        "{}".into(),
    )?;
    let capture_after = control.capture.records.clone();
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    assert_eq!(reopened.native_record("step"), Some(&settled));
    assert_eq!(reopened.native_record("second-step"), Some(&stopped));
    assert_eq!(
        reopened.native_ndu_final_use("step")?,
        Some(&first_evidence)
    );
    assert_eq!(
        reopened.native_ndu_final_use("second-step")?,
        Some(&second_evidence)
    );
    assert_eq!(reopened.capture.records, capture_after);
    Ok(())
}

#[test]
fn cold_checkpoint_rejects_evidence_from_a_different_retained_owner()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    let (original, abort) = control.dispatch_native_with_pre_effect_abort("step", dispatch())?;
    control.record_native_ndu_final_use("step", body(&original, "29")?)?;
    control.abort_native_before_effect(abort, "no external send".into())?;
    let maintenance = control.compact_native_journal()?;
    drop(control);
    let directory = native::sibling_directory(&path, "checkpoints");
    let original_path = directory.join(format!("{}.json", maintenance.checkpoint_digest));
    let mut checkpoint: native::NativeCheckpoint =
        serde_json::from_slice(&fs::read(&original_path)?)?;
    let record = checkpoint.records.get_mut("step").ok_or("missing owner")?;
    record.request.model.push_str("-different-owner");
    let bytes = serde_json::to_vec(&checkpoint)?;
    let digest = native::sha256_hex(b"hepta.inference-control.checkpoint.v1\0", &bytes);
    let changed_path = directory.join(format!("{digest}.json"));
    native::write_content_addressed(&changed_path, &bytes)?;
    let reference = native::Event::CheckpointReference {
        generation: maintenance.generation,
        checkpoint_path: changed_path.to_str().ok_or("checkpoint path")?.to_owned(),
        checkpoint_digest: digest,
        archive_segment_digest: maintenance.archive_segment_digest,
        archive_chain_digest: maintenance.archive_chain_digest,
    };
    let json = serde_json::to_string(&reference)?;
    let mut active = Vec::new();
    crate::durable_control::checkpoint_frame::append_native_reference(
        &mut active,
        format!("{}{json}\n", native::JOURNAL_PREFIX).as_bytes(),
    )?;
    fs::write(&path, active)?;
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 4),
        Err(Error::CorruptJournal("native NDU checkpoint owner binding"))
    ));
    Ok(())
}

#[test]
fn checkpoint_without_ndu_evidence_still_accepts_a_later_original_event()
-> Result<(), Box<dyn std::error::Error>> {
    let root = TestDirectory::new()?;
    let path = root.path().join("original-control");
    let mut control = owner(&path)?;
    let original = control.dispatch_native("step", dispatch())?;
    let maintenance = control.compact_native_journal()?;
    let checkpoint_path = native::sibling_directory(&path, "checkpoints")
        .join(format!("{}.json", maintenance.checkpoint_digest));
    let checkpoint: serde_json::Value = serde_json::from_slice(&fs::read(checkpoint_path)?)?;
    assert!(checkpoint.get("ndu_final_use").is_none());
    drop(control);
    let mut reopened = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    let evidence = reopened.record_native_ndu_final_use("step", body(&original, "31")?)?;
    assert_eq!(reopened.native_record("step"), Some(&original));
    drop(reopened);
    let final_owner = DurableInferenceControl::open(&path, /*capacity*/ 4)?;
    assert_eq!(final_owner.native_record("step"), Some(&original));
    assert_eq!(final_owner.native_ndu_final_use("step")?, Some(&evidence));
    Ok(())
}
