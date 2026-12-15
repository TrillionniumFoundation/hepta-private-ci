//! Composition uses the same real native/Generation WAL and its actual locks.
use super::*;
use crate::durable_control::generation::GenerationBindingV1;

#[test]
fn capture_and_unresolved_generation_survive_the_same_checkpoint_and_cold_reopen() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 3)?;
    let first_native = physical(&mut owner, "one")?;
    let second_native = physical(&mut owner, "two")?;
    let first = request(&first_native)?;
    let second = request(&second_native)?;
    let first_capture = owner.begin_native_capture(first.clone())?;
    owner.begin_native_capture(second.clone())?;
    let second_capture = owner.record_native_capture_response(
        "two",
        &second.attempt_id,
        &second.request_digest,
        r#"{"retained":"untrusted response"}"#.to_string(),
    )?;
    let payload = b"actual generation input";
    let binding = GenerationBindingV1 {
        request_id: "generation".into(),
        principal_id: "fixture-user".into(),
        worker_generation: 1,
        manifest_digest: [1; 32],
        request_digest: [2; 32],
        predecessor_digest: [3; 32],
        payload_digest: digest("actual generation input").into_array(),
        payload_bytes: payload.len() as u32,
        result_limit_bytes: 64,
        deadline_micros: 10_000,
    };
    let (generation, token) = owner.admit_generation(10, binding.clone(), payload)?;
    assert!(token.is_some());
    drop(token);
    let before = owner.journal_capacity_status();
    let receipt = owner.compact_journal()?;
    assert_eq!(receipt.native_records, 2);
    assert_eq!(receipt.generation_records, 1);
    assert_eq!(
        receipt.reserved_headroom_bytes,
        before.reserved_headroom_bytes
    );
    assert_eq!(owner.native_capture_record("one")?, Some(&first_capture));
    assert_eq!(owner.native_capture_record("two")?, Some(&second_capture));
    drop(owner);

    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 3)?;
    assert_eq!(owner.native_record("one"), Some(&first_native));
    assert_eq!(owner.native_record("two"), Some(&second_native));
    assert_eq!(owner.native_capture_record("one")?, Some(&first_capture));
    assert_eq!(owner.native_capture_record("two")?, Some(&second_capture));
    assert_eq!(owner.generation_record(&binding)?, Some(&generation));
    assert!(owner.generation_has_unresolved()?);
    let (retried, token) = owner.admit_generation(10, binding, payload)?;
    assert_eq!(retried, generation);
    assert!(
        token.is_none(),
        "cold replay cannot recreate a dispatch token"
    );
    let held = owner.file.metadata()?.len();
    assert_eq!(owner.begin_native_capture(first.clone())?, first_capture);
    assert_eq!(owner.file.metadata()?.len(), held);

    let reserved_before = owner.journal_capacity_status().reserved_headroom_bytes;
    owner.record_native_capture_response(
        "one",
        &first.attempt_id,
        &first.request_digest,
        "{}".into(),
    )?;
    assert_eq!(
        reserved_before - owner.journal_capacity_status().reserved_headroom_bytes,
        RESPONSE_RESERVE_BYTES
    );
    assert_eq!(owner.native_record("one"), Some(&first_native));
    owner.compact_journal()?;
    drop(owner);
    let owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 3)?;
    assert!(
        owner
            .native_capture_record("one")?
            .unwrap()
            .response
            .is_some()
    );
    assert_eq!(owner.native_capture_record("two")?, Some(&second_capture));
    Ok(())
}

#[test]
fn captured_physical_cut_remains_fenced_after_usage_refinement_and_compaction() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
    let original_native = physical(&mut owner, "one")?;
    let original = request(&original_native)?;
    owner.begin_native_capture(original.clone())?;
    let retained = owner.record_native_capture_response(
        "one",
        &original.attempt_id,
        &original.request_digest,
        "{}".into(),
    )?;
    let mut output = original_native
        .observation
        .clone()
        .ok_or("terminal output missing")?;
    output.observed_output_tokens = Some(7);
    let advanced = owner.settle_native("one", output)?;
    assert!(advanced.revision > original_native.revision);
    assert_eq!(owner.native_capture_record("one"), Err(Error::Conflict));
    assert_eq!(
        owner.begin_native_capture(request(&advanced)?),
        Err(Error::Conflict)
    );
    owner.compact_journal()?;
    assert_eq!(owner.capture.records.get("one"), Some(&retained));
    drop(owner);

    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
    assert_eq!(owner.native_record("one"), Some(&advanced));
    assert_eq!(owner.native_capture_record("one"), Err(Error::Conflict));
    assert_eq!(owner.capture.records.get("one"), Some(&retained));
    assert_eq!(owner.begin_native_capture(original), Err(Error::Conflict));
    assert_eq!(
        owner.begin_native_capture(request(&advanced)?),
        Err(Error::Conflict)
    );
    let before = owner.file.metadata()?.len();
    assert_eq!(
        owner.record_native_capture_response(
            "one",
            &retained.request.attempt_id,
            &retained.request.request_digest,
            "{}".into(),
        ),
        Err(Error::Conflict)
    );
    assert_eq!(owner.file.metadata()?.len(), before);
    owner.compact_journal()?;
    drop(owner);
    let owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
    assert_eq!(owner.native_record("one"), Some(&advanced));
    assert_eq!(owner.native_capture_record("one"), Err(Error::Conflict));
    assert_eq!(owner.capture.records.get("one"), Some(&retained));
    Ok(())
}

#[test]
fn complete_checkpoint_counts_reject_missing_capture_end_or_changed_physical_cut() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
    let native = physical(&mut owner, "one")?;
    let capture = owner.begin_native_capture(request(&native)?)?;
    owner.compact_journal()?;
    let original = crate::durable_control::tests::held_journal_bytes(&owner.file)?;
    drop(owner);
    let text = String::from_utf8(original.clone())?;
    let lines: Vec<&str> = text.lines().collect();
    assert!(lines[0].starts_with(crate::durable_control::checkpoint_frame::HEADER_WITH_CAPTURE));

    let missing_capture = lines
        .iter()
        .filter(|line| !line.starts_with(CHECKPOINT_PREFIX))
        .copied()
        .collect::<Vec<_>>()
        .join("\n")
        + "\n";
    let missing_end = lines[..lines.len() - 1].join("\n") + "\n";
    let mut uncounted = lines.clone();
    uncounted[0] = "checkpoint-set-v1|1";
    let uncounted = uncounted.join("\n") + "\n";
    let mut changed = lines
        .iter()
        .map(|line| (*line).to_string())
        .collect::<Vec<_>>();
    let index = changed
        .iter()
        .position(|line| line.starts_with(CHECKPOINT_PREFIX))
        .ok_or("capture checkpoint missing")?;
    let mut value: serde_json::Value =
        serde_json::from_str(changed[index].strip_prefix(CHECKPOINT_PREFIX).unwrap())?;
    value["physical"]["request"]["model"] = serde_json::Value::String("another-model".into());
    changed[index] = format!("{CHECKPOINT_PREFIX}{}", serde_json::to_string(&value)?);
    let changed = changed.join("\n") + "\n";
    for invalid in [missing_capture, missing_end, uncounted, changed] {
        fs::write(directory.path(), invalid)?;
        assert!(DurableInferenceControl::open(directory.path(), /*capacity*/ 1).is_err());
    }
    fs::write(directory.path(), &original)?;
    let owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
    assert_eq!(owner.native_record("one"), Some(&native));
    assert_eq!(owner.native_capture_record("one")?, Some(&capture));
    Ok(())
}
