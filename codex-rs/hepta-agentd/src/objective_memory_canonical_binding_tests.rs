//! Original pre-admission plan and final actual transport refusal regressions.
//! These retain the same explicit qualification profiles as the complete case.

use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

/// Exercise the same production layout matcher against the actual HTTP input
/// and two independently registered original deliveries. The mutated copies
/// are grammar regressions only; they are never sent and grant no authority.
pub(super) fn assert_two_original_fragments(
    prompt: &crate::prompt_runtime::PromptContextObservation,
    input: &[serde_json::Value],
) -> Result<()> {
    let selected = prompt
        .compiled()
        .selected_deliveries
        .iter()
        .map(|delivery| {
            let text = std::str::from_utf8(&delivery.payload)?;
            Ok(serde_json::json!({"type": "input_text", "text": text}))
        })
        .collect::<Result<Vec<_>>>()?;
    assert_eq!(selected.len(), 2);
    assert_ne!(selected[0], selected[1]);
    prompt.require_selected_developer_content(input)?;
    let (message, offset) = input
        .iter()
        .enumerate()
        .find_map(|(index, item)| {
            if item["type"] != "message" || item["role"] != "developer" {
                return None;
            }
            item["content"]
                .as_array()?
                .windows(selected.len())
                .position(|window| window == selected.as_slice())
                .map(|offset| (index, offset))
        })
        .expect("actual Core preserved both selected ContentItems in order");

    let mut partial_duplicate = input.to_vec();
    partial_duplicate[message]["content"]
        .as_array_mut()
        .expect("actual developer content")
        .insert(offset + 2, selected[0].clone());
    assert!(
        prompt
            .require_selected_developer_content(&partial_duplicate)
            .is_err(),
        "[A,B,A] must not pass merely because [A,B] occurs once"
    );

    let mut other_message_duplicate = input.to_vec();
    other_message_duplicate.push(serde_json::json!({
        "type": "message", "role": "developer", "content": [selected[0].clone()],
    }));
    assert!(
        prompt
            .require_selected_developer_content(&other_message_duplicate)
            .is_err()
    );

    let mut missing = input.to_vec();
    missing[message]["content"]
        .as_array_mut()
        .expect("actual developer content")
        .remove(offset + 1);
    assert!(prompt.require_selected_developer_content(&missing).is_err());

    let mut reordered = input.to_vec();
    reordered[message]["content"]
        .as_array_mut()
        .expect("actual developer content")
        .swap(offset, offset + 1);
    assert!(
        prompt
            .require_selected_developer_content(&reordered)
            .is_err()
    );

    let mut changed = input.to_vec();
    changed[message]["content"][offset + 1]["text"] =
        serde_json::json!("A replacement instruction.");
    assert!(prompt.require_selected_developer_content(&changed).is_err());

    let mut wrong_role = input.to_vec();
    drop(
        wrong_role[message]["content"]
            .as_array_mut()
            .expect("actual developer content")
            .drain(offset..offset + 2),
    );
    wrong_role.push(serde_json::json!({"type": "message", "role": "user", "content": selected}));
    assert!(
        prompt
            .require_selected_developer_content(&wrong_role)
            .is_err()
    );

    let mut unrelated_host = input.to_vec();
    unrelated_host[message]["content"].as_array_mut().expect("actual developer content")
        .push(serde_json::json!({"type": "input_text", "text": "Distinct host-owned qualification section."}));
    prompt.require_selected_developer_content(&unrelated_host)?;
    Ok(())
}

#[test]
fn changed_post_admission_text_is_rejected_before_a_new_core_turn() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let test = FullFixture::start(&server).await?;
        test.observed.change_plan_text.store(true, Ordering::SeqCst);
        let error = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await
            .expect_err("the post-admission callback cannot replace original user text");
        assert!(
            error
                .to_string()
                .contains("post-admission text, retrieval query, limit or thread differs")
        );
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("actual admitted run");
        assert_eq!(current.phase, AgentRunPhase::ContextAttached);
        assert_eq!(
            test.agentd
                ._fixture
                .state
                .prompt_pipeline_owner()
                .runtime_owner()
                .staged_count()?,
            0
        );
        assert!(actual_posts(&server).await.is_empty());
        test.observed
            .change_plan_text
            .store(false, Ordering::SeqCst);
        test.replay_refused().await?;
        assert!(actual_posts(&server).await.is_empty());
        test.stop().await;
        Ok(())
    })
}

#[test]
fn legacy_preparation_without_original_prompt_plan_cannot_create_a_canonical_turn() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let test = FullFixture::start(&server).await?;
        test.observed
            .omit_original_plan
            .store(true, Ordering::SeqCst);
        let error = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await
            .expect_err(
                "a legacy receipt cannot acquire an unrelated physical request after preparation",
            );
        assert!(
            error
                .to_string()
                .contains("requires its original current Prompt/Context source")
        );
        assert!(
            test.agentd
                .client
                .run_status(test.agentd.request.body.run_id.clone())
                .await?
                .is_none()
        );
        assert!(
            test.agentd
                .owner
                .get(&id(&test.agentd.request.body.run_id))?
                .is_some()
        );
        assert_eq!(test.observed.build_calls.load(Ordering::SeqCst), 1);
        assert_eq!(test.observed.plan_calls.load(Ordering::SeqCst), 0);
        assert!(actual_posts(&server).await.is_empty());
        let replay = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(matches!(replay, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_replay_refused" && receipt.idempotent));
        assert_eq!(test.observed.build_calls.load(Ordering::SeqCst), 1);
        test.stop().await;
        Ok(())
    })
}

#[test]
fn actual_core_model_must_equal_the_prepared_original_prompt_model() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let mut test = FullFixture::start(&server).await?;
        *test
            .observed
            .planned_model
            .lock()
            .expect("explicit planner selection") =
            Some("qualification.other-intended-model".to_owned());
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted")
        );
        let turn = test.app.completed(test.thread).await?;
        assert!(actual_posts(&server).await.is_empty());
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("actual admitted run");
        assert_eq!(current.phase, AgentRunPhase::ContextAttached);
        let evidence = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn, 4)
            .await?;
        assert!(
            evidence.attempts.is_empty(),
            "source model mismatch precedes finalized provider policy admission"
        );
        test.replay_refused().await?;
        test.stop().await;
        Ok(())
    })
}

#[test]
fn actual_memory_material_cannot_substitute_another_prepared_context_profile() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let mut test = FullFixture::start(&server).await?;
        test.adapters
            .wrong_canonical_profile
            .store(true, Ordering::SeqCst);
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted")
        );
        let turn = test.app.completed(test.thread).await?;
        assert!(actual_posts(&server).await.is_empty());
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("actual admitted run");
        assert_eq!(current.phase, AgentRunPhase::ContextAttached);
        let evidence = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn, 4)
            .await?;
        assert!(
            evidence.attempts.is_empty(),
            "profile mismatch fails before a finalized provider lease"
        );
        test.replay_refused().await?;
        test.stop().await;
        Ok(())
    })
}

#[test]
fn original_prompt_revision_change_during_actual_full_body_proof_prevents_http() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let mut test = FullFixture::start(&server).await?;
        let prompt = test.agentd._fixture.state.prompt_pipeline_owner();
        let changed = Arc::new(AtomicBool::new(false));
        let observed = changed.clone();
        *test
            .adapters
            .after_provider_tokenization
            .lock()
            .expect("actual full encoded-body boundary") = Some(Box::new(move || {
            crate::prompt_runtime::advance_canonical_prompt_fixture(&prompt);
            observed.store(true, Ordering::SeqCst);
        }));
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted")
        );
        let turn = test.app.completed(test.thread).await?;
        assert!(
            changed.load(Ordering::SeqCst),
            "the actual complete-byte tokenizer boundary ran"
        );
        assert!(actual_posts(&server).await.is_empty());
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("actual original run");
        assert_eq!(current.phase, AgentRunPhase::ContextAttached);
        let evidence = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn, 4)
            .await?;
        assert_eq!(evidence.attempts.len(), 1);
        let terminal = &evidence.attempts[0]
            .receipt
            .as_ref()
            .expect("original provider lease terminal")
            .receipt;
        let intent = &evidence.attempts[0].intent.intent;
        assert_eq!(&terminal.intent, intent);
        let prompt_runtime = test
            .agentd
            ._fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner();
        let prompt_history = prompt_runtime.canonical_dispatched_runs()?;
        assert_eq!(prompt_history.len(), 1);
        assert_eq!(
            prompt_history[0].run_id()?.as_str(),
            test.agentd.request.body.run_id
        );
        assert_eq!(prompt_history[0].dispatches().len(), 1);
        let host_dispatch = &prompt_history[0].dispatches()[0];
        // Prompt retains Core host IDs; EvidenceStore derives its own attempt ID.
        assert_eq!(
            codex_hepta_contracts::ProviderInvocationIntent::for_host_attempt_id(
                &host_dispatch.attempt_id,
                intent.binding.clone(),
            ),
            *intent
        );
        assert_eq!(
            codex_hepta_contracts::Sha256Digest::for_bytes(
                host_dispatch.request_binding_id.as_bytes()
            ),
            intent.binding.host_request_binding_id_sha256
        );
        assert_eq!(intent.binding.thread_id, host_dispatch.thread_id);
        assert_eq!(intent.binding.turn_id, host_dispatch.turn_id);
        let prompt_terminal = prompt_runtime
            .terminal_record(host_dispatch.attempt_id.as_str())?
            .expect("original Prompt owner observes the same pre-send failure");
        assert_eq!(
            prompt_terminal.outcome,
            codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1::NotDispatched
        );
        test.replay_refused().await?;
        test.stop().await;
        Ok(())
    })
}

#[test]
fn actual_complete_request_cannot_widen_the_original_prompt_token_budget() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let mut test = FullFixture::start(&server).await?;
        *test
            .observed
            .prompt_token_budget
            .lock()
            .expect("original request budget") = Some(512);
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted")
        );
        let turn = test.app.completed(test.thread).await?;
        let prepared = test
            .observed
            .prepared
            .lock()
            .expect("original canonical preparation")
            .clone()
            .expect("the original Prompt frame fits its smaller budget");
        let original = prepared.original_prompt_observation()?;
        assert_eq!(
            original.compiled().compiled.receipt().token_upper_bound(),
            512
        );
        assert!(original.compiled().serialization.serialized_token_count() <= 512);
        let actual_tokens = test.adapters.final_request_bytes.load(Ordering::SeqCst);
        let complete_request_limit =
            usize::try_from(test.adapters.qualification_profile().maximum_context_tokens)?;
        assert!(
            actual_tokens > 512 && actual_tokens < complete_request_limit,
            "the explicit fixture tokenizer measures the entire body, which fits the independent complete-request cap only"
        );
        assert!(actual_posts(&server).await.is_empty());
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("actual original run");
        assert_eq!(current.phase, AgentRunPhase::ContextAttached);
        let evidence = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn, 4)
            .await?;
        assert_eq!(evidence.attempts.len(), 1);
        assert!(
            evidence.attempts[0].receipt.is_some(),
            "the actual provider owner records this pre-send terminal"
        );
        test.replay_refused().await?;
        test.stop().await;
        Ok(())
    })
}
