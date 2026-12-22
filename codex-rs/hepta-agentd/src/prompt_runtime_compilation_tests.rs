use pretty_assertions::assert_eq;

use super::*;

#[test]
fn current_compilation_preserves_exact_v2_result_without_staging() {
    with_prompt_pipeline_fixture(
        |pipeline, portfolio, exercise, request, wall_now, payload, _| {
            let before = pipeline.current_registry().expect("original registry");
            let expected = {
                let registry = pipeline.registry.lock().expect("registry owner");
                compile_prompt_registry_v2(
                    &registry,
                    portfolio,
                    exercise,
                    request.clone(),
                    &ByteTokenizer,
                )
                .expect("original exact compiler")
            };
            let current = pipeline
                .compile_current_context(portfolio, exercise, request, &ByteTokenizer)
                .expect("current exact compilation");
            assert_eq!(current.compilation(), &expected);
            assert_eq!(
                current.compilation().selected_deliveries[0]
                    .payload
                    .as_slice(),
                payload
            );
            assert_eq!(
                pipeline.current_registry().expect("unchanged registry"),
                before
            );
            assert_eq!(
                pipeline.runtime_owner().staged_count().expect("no staging"),
                0
            );
            current
                .require_current(pipeline, exercise)
                .expect("same current owner");

            let busy = pipeline.registry.lock().expect("occupied registry");
            assert!(current.require_current(pipeline, exercise).is_err());
            drop(busy);
            current
                .require_current(pipeline, exercise)
                .expect("fresh registry read");
            assert_eq!(
                pipeline
                    .stage_current_context(
                        "thread:current",
                        "turn:current",
                        "gpt-test",
                        wall_now + 60_000,
                        &current,
                        exercise,
                    )
                    .expect("original runtime staging"),
                PromptRuntimeStageDisposition::Inserted,
            );
            assert_eq!(
                pipeline
                    .stage_current_context(
                        "thread:current",
                        "turn:current",
                        "gpt-test",
                        wall_now + 60_000,
                        &current,
                        exercise,
                    )
                    .expect("idempotent same staging"),
                PromptRuntimeStageDisposition::Unchanged,
            );
            let mut expired = exercise.clone();
            expired.now_unix_ms = portfolio.receipt.valid_until_unix_ms + 1;
            assert!(current.require_current(pipeline, &expired).is_err());
            assert!(
                pipeline
                    .stage_current_context(
                        "thread:current",
                        "turn:expired",
                        "gpt-test",
                        wall_now + 60_000,
                        &current,
                        &expired,
                    )
                    .is_err()
            );
            let mut old_clock = exercise.clone();
            old_clock.now_unix_ms = exercise.now_unix_ms.saturating_sub(1);
            assert!(current.require_current(pipeline, &old_clock).is_err());
            assert_eq!(
                pipeline.runtime_owner().staged_count().expect("one stage"),
                1
            );
        },
    );
}

#[test]
fn registry_change_rejects_old_compilation_before_runtime_write() {
    with_prompt_pipeline_fixture(|pipeline, portfolio, exercise, request, wall_now, _, _| {
        let current = pipeline
            .compile_current_context(portfolio, exercise, request, &ByteTokenizer)
            .expect("actual compilation before mutation");
        pipeline
            .registry
            .lock()
            .expect("existing registry writer")
            .register_factor(PromptFactor {
                factor_id: id("factor:later"),
                proposer_id: id("proposer:agentd-product"),
                semantic_version: id("v1"),
                semantic_purpose: "subsequent registry state".to_owned(),
                authority_class: "registered_prompt_factor".to_owned(),
                eligible_objective_dimensions: vec![id("dimension:truth")],
                content_digest: digest("factor:later"),
                source: FactorSource::GovernedInternal,
                lifecycle: Lifecycle::Draft,
            })
            .expect("actual original registry mutation");
        assert!(current.require_current(pipeline, exercise).is_err());
        assert!(
            pipeline
                .stage_current_context(
                    "thread:stale",
                    "turn:stale",
                    "gpt-test",
                    wall_now + 60_000,
                    &current,
                    exercise,
                )
                .is_err()
        );
        assert_eq!(
            pipeline
                .runtime_owner()
                .staged_count()
                .expect("no stale write"),
            0
        );
    });
}

#[test]
fn retired_compilation_does_not_retain_writer_or_revive_on_reopen() {
    let ((retired, portfolio, exercise, request, wall_now, runtime_root, before), _directory) =
        with_retained_prompt_pipeline_fixture(
            |pipeline, portfolio, exercise, request, wall_now, _, runtime_root| {
                let current = pipeline
                    .compile_current_context(portfolio, exercise, request.clone(), &ByteTokenizer)
                    .expect("original compilation");
                (
                    current,
                    portfolio.clone(),
                    exercise.clone(),
                    request,
                    wall_now,
                    runtime_root.to_path_buf(),
                    pipeline.current_registry().expect("original registry"),
                )
            },
        );
    let registry_root = runtime_root
        .parent()
        .expect("fixture parent")
        .join("prompt-registry");
    let successor = AgentdPromptPipelineOwner::open_state_dirs(
        &registry_root,
        &runtime_root,
        /*maximum_registry_records*/ 64,
    )
    .expect("old compilation retained no writer lock");
    assert_eq!(
        successor.current_registry().expect("same durable registry"),
        before
    );
    assert!(retired.require_current(&successor, &exercise).is_err());
    assert!(
        successor
            .stage_current_context(
                "thread:retired",
                "turn:retired",
                "gpt-test",
                wall_now + 60_000,
                &retired,
                &exercise,
            )
            .is_err()
    );
    assert_eq!(
        successor
            .runtime_owner()
            .staged_count()
            .expect("no retired write"),
        0
    );
    let current = successor
        .compile_current_context(&portfolio, &exercise, request, &ByteTokenizer)
        .expect("new actual compilation by successor");
    assert_eq!(current.compilation(), retired.compilation());
    current
        .require_current(&successor, &exercise)
        .expect("successor result current");
    assert!(retired.require_current(&successor, &exercise).is_err());
    assert_eq!(
        successor
            .stage_current_context(
                "thread:successor",
                "turn:successor",
                "gpt-test",
                wall_now + 60_000,
                &current,
                &exercise,
            )
            .expect("new owner may stage its own result"),
        PromptRuntimeStageDisposition::Inserted
    );
    drop(successor);
}
