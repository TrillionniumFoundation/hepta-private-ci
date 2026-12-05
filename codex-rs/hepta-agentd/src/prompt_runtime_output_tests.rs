//! The output boundary must bind every field of its durable dispatch record.
use super::*;

#[test]
fn output_requires_the_exact_recorded_dispatch_without_altering_owner_state() -> anyhow::Result<()>
{
    let owner = AgentdPromptRuntimeOwner::new();
    let value = attachment();
    stage_raw(&owner, "thread:one", "turn:one", value.clone());
    let record = dispatch(
        &value,
        "thread:one",
        "turn:one",
        "attempt:output",
        "request:output",
        digest("provider-output"),
    );
    owner
        .record_dispatch(record.clone())
        .unwrap_or_else(|error| panic!("dispatch: {error}"));
    assert_eq!(owner.prepare_output(record.clone())?, Some(value.clone()));
    for field in [
        "compilation",
        "attachment",
        "payload",
        "source",
        "thread",
        "turn",
        "attempt",
        "request",
        "provider",
        "time",
    ] {
        let mut changed = record.clone();
        match field {
            "compilation" => changed.compilation_id = id("compilation:other"),
            "attachment" => changed.context_attachment_digest = digest("other-attachment"),
            "payload" => changed.context_payload_digest = digest("other-payload"),
            "source" => changed.source_binding_digest = digest("other-source"),
            "thread" => changed.thread_id = "thread:other".to_owned(),
            "turn" => changed.turn_id = "turn:other".to_owned(),
            "attempt" => changed.attempt_id = "attempt:other".to_owned(),
            "request" => changed.request_binding_id = "request:other".to_owned(),
            "provider" => changed.provider_request_digest = digest("other-provider"),
            "time" => changed.dispatched_unix_ms += 1,
            _ => unreachable!("closed field set"),
        }
        let error = owner
            .prepare_output(changed)
            .err()
            .unwrap_or_else(|| panic!("altered {field} must be refused"));
        assert_eq!(
            error.reason_code(),
            "agentd_prompt_runtime_output_binding_mismatch"
        );
    }
    assert_eq!(owner.prepare_output(record.clone())?, Some(value));
    assert_eq!(owner.dispatch_record(&record.attempt_id)?, Some(record));
    assert_eq!(owner.staged_count()?, 1);
    Ok(())
}

#[test]
fn output_refuses_a_poisoned_owner_after_uncertain_terminal_persistence() -> anyhow::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("prompt-runtime");
    let owner = AgentdPromptRuntimeOwner::open_state_dir(&root)?;
    let value = attachment();
    stage_raw(&owner, "thread:one", "turn:one", value.clone());
    let record = dispatch(
        &value,
        "thread:one",
        "turn:one",
        "attempt:output-ack-loss",
        "request:output-ack-loss",
        digest("provider-output-ack-loss"),
    );
    owner.record_dispatch(record.clone())?;
    assert_eq!(owner.prepare_output(record.clone())?, Some(value.clone()));
    owner.fail_directory_sync_after_rename_once();
    assert!(
        owner
            .record(delivered_terminal(
                &value,
                &record.attempt_id,
                &record.request_binding_id,
                record.provider_request_digest,
                /*observed_unix_ms*/ 10,
            ))
            .is_err()
    );
    assert!(owner.requires_reopen());
    let error = owner
        .prepare_output(record.clone())
        .err()
        .unwrap_or_else(|| panic!("uncertain sync must refuse output"));
    assert_eq!(error.reason_code(), "agentd_prompt_runtime_error");
    drop(owner);
    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root)?;
    let error = reopened
        .prepare_output(record)
        .err()
        .unwrap_or_else(|| panic!("already terminal on disk must refuse output"));
    assert_eq!(error.reason_code(), "agentd_prompt_runtime_output_terminal");
    assert_eq!(reopened.staged_count()?, 0);
    Ok(())
}
