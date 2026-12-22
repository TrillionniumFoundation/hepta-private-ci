use super::*;
use pretty_assertions::assert_eq;

fn compile_fixture_context(
    pipeline: &AgentdPromptPipelineOwner,
    portfolio: &SelectedPromptPortfolioV1,
    exercise: &PromptExerciseRequestV1,
    request: codex_hepta_intelligence::PromptRegistryCompilationRequestV2,
) -> PromptRegistryCompiledContextV2 {
    let registry = pipeline
        .registry
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    compile_prompt_registry_v2(&registry, portfolio, exercise, request, &ByteTokenizer)
        .expect("the original signed registry fixture compiles")
}

fn runtime_snapshot(
    owner: &AgentdPromptRuntimeOwner,
    directory: &Path,
) -> (PromptRuntimeState, Vec<u8>, u64, SystemTime) {
    let state = owner
        .state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .clone();
    let path = directory.join(STATE_FILE);
    let metadata = std::fs::metadata(&path).expect("actual durable runtime state");
    (
        state,
        std::fs::read(path).expect("read durable runtime state"),
        metadata.len(),
        metadata.modified().expect("state modification time"),
    )
}

#[test]
fn compiled_context_rejects_relabelled_provider_model_without_owner_writes() {
    with_prompt_pipeline_fixture(
        |pipeline, portfolio, exercise, request, now, payload, runtime_directory| {
            let compiled = compile_fixture_context(pipeline, portfolio, exercise, request);
            compiled
                .validate()
                .expect("complete original compiled source");
            assert_eq!(
                compiled.model_profile.provider_model_digest,
                Digest32::of_bytes(b"gpt-test")
            );
            let owner = pipeline.runtime_owner();
            assert_eq!(
                owner.stage_compiled_prompt_context(
                    "thread:model",
                    "turn:accepted",
                    "gpt-test",
                    now + 60_000,
                    &compiled,
                ),
                Ok(PromptRuntimeStageDisposition::Inserted)
            );
            let before = runtime_snapshot(&owner, runtime_directory);
            assert_eq!(
                owner.stage_compiled_prompt_context(
                    "thread:model",
                    "turn:relabelled",
                    "another-provider-model",
                    now + 60_000,
                    &compiled,
                ),
                Err(AgentdPromptRuntimeError::SourceValidationFailed)
            );
            assert_eq!(runtime_snapshot(&owner, runtime_directory), before);
            assert!(
                owner
                    .prepare(PromptRuntimePrepareRequest {
                        thread_id: "thread:model".to_owned(),
                        turn_id: "turn:relabelled".to_owned(),
                        model_context_window: Some(4096),
                    })
                    .expect("original host preparation")
                    .is_none()
            );
            let attachment = owner
                .prepare(PromptRuntimePrepareRequest {
                    thread_id: "thread:model".to_owned(),
                    turn_id: "turn:accepted".to_owned(),
                    model_context_window: Some(4096),
                })
                .expect("original host preparation")
                .expect("the correctly bound source remains available");
            assert_eq!(attachment.model, "gpt-test");
            assert_eq!(attachment.developer_fragments[0].text.as_bytes(), payload);
            assert_eq!(
                owner.stage_compiled_prompt_context(
                    "thread:model",
                    "turn:accepted",
                    "gpt-test",
                    now + 60_000,
                    &compiled,
                ),
                Ok(PromptRuntimeStageDisposition::Unchanged)
            );
            assert_eq!(runtime_snapshot(&owner, runtime_directory), before);
        },
    );
}

#[test]
fn compiled_context_model_guard_retains_original_error_precedence() {
    with_prompt_pipeline_fixture(
        |pipeline, portfolio, exercise, request, now, _, runtime_directory| {
            let compiled = compile_fixture_context(pipeline, portfolio, exercise, request);
            let owner = pipeline.runtime_owner();
            assert_eq!(
                owner.stage_compiled_prompt_context(
                    "thread:precedence",
                    "turn:retained",
                    "gpt-test",
                    now + 60_000,
                    &compiled,
                ),
                Ok(PromptRuntimeStageDisposition::Inserted)
            );
            let before = runtime_snapshot(&owner, runtime_directory);
            for (thread, turn, model, deadline, expected) in [
                (
                    "",
                    "turn:rejected",
                    "another-provider-model",
                    now + 60_000,
                    AgentdPromptRuntimeError::InvalidTurnId,
                ),
                (
                    "thread:precedence",
                    "",
                    "another-provider-model",
                    now + 60_000,
                    AgentdPromptRuntimeError::InvalidTurnId,
                ),
                (
                    "thread:precedence",
                    "turn:rejected",
                    "",
                    now + 60_000,
                    AgentdPromptRuntimeError::InvalidModel,
                ),
                (
                    "thread:precedence",
                    "turn:rejected",
                    "another-provider-model",
                    0,
                    AgentdPromptRuntimeError::InvalidDeadline,
                ),
            ] {
                assert_eq!(
                    owner.stage_compiled_prompt_context(thread, turn, model, deadline, &compiled),
                    Err(expected)
                );
                assert_eq!(runtime_snapshot(&owner, runtime_directory), before);
            }
        },
    );
}
