//! Real signed run -> App Server -> actual ModelClient -> fixed HF tokenizer.
//! The tiny model and utility/content labels are explicit qualification data.
//! No external-model deployment or real-world usefulness is inferred.

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::sync::Arc;
use std::sync::atomic::Ordering;

use super::*;

#[path = "objective_memory_canonical_calibration_fixture.rs"]
mod calibration_fixture;
#[path = "objective_memory_canonical_generation_authority.rs"]
mod generation_authority;
#[path = "objective_memory_canonical_generation_fixture.rs"]
mod generation_fixture;
#[path = "objective_memory_canonical_generation_provider.rs"]
mod generation_provider;

use generation_fixture::GenerationFixture;
use generation_provider::GenerationProvider;
use generation_provider::GenerationState;

async fn start(server: &MockServer, secret: bool) -> Result<(FullFixture, Arc<GenerationState>)> {
    start_with_memory_reservation(server, secret, 16_384, String::new()).await
}

async fn start_with_memory_reservation(
    server: &MockServer,
    secret: bool,
    memory_token_budget: u64,
    user_text_suffix: String,
) -> Result<(FullFixture, Arc<GenerationState>)> {
    let resource = Arc::new(GenerationFixture::load()?);
    let mut generation = GenerationState::new(Arc::clone(&resource), secret);
    generation.memory_token_budget = memory_token_budget;
    generation.user_text_suffix = user_text_suffix;
    let generation = Arc::new(generation);
    let captured_generation = Arc::clone(&generation);
    let observed = Arc::new(Observed::default());
    let captured = Arc::clone(&observed);
    let test = FullFixture::start_original(
        server,
        observed,
        move |inner| {
            Arc::new(GenerationProvider {
                inner,
                observed: captured,
                generation: captured_generation,
            })
        },
        Some((&resource.selection.provider_id, &resource.selection.model)),
    )
    .await?;
    generation.bind_actual_host(&test).await?;
    Ok((test, generation))
}

fn ranking_count(generation: &GenerationState) -> u64 {
    generation
        .calibration
        .lock()
        .expect("actual calibration owners")
        .as_ref()
        .expect("publicly selected raw and Parameters artifacts")
        .ranker
        .metrics()
        .rankings_applied
}

async fn replay_is_readonly(test: &FullFixture, generation: &GenerationState) -> Result<()> {
    let ranking = ranking_count(generation);
    let authority = generation
        .classification
        .lock()
        .expect("original classification owner")
        .as_ref()
        .expect("actual labels")
        .registry
        .frontier()?;
    let outcome = test
        .agentd
        .client
        .objective_start(test.agentd.request.clone())
        .await?;
    let ObjectiveStartOutcome::Admitted { receipt } = outcome else {
        anyhow::bail!("replay lost the original immutable signed publication");
    };
    assert_eq!(receipt.disposition, "canonical_memory_replay_refused");
    assert!(receipt.idempotent);
    assert_eq!(test.observed.build_calls.load(Ordering::SeqCst), 1);
    assert_eq!(test.observed.plan_calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        ranking_count(generation),
        ranking,
        "no repeated physical Memory/rank read"
    );
    assert_eq!(
        generation
            .classification
            .lock()
            .expect("original classification owner")
            .as_ref()
            .expect("actual labels")
            .registry
            .frontier()?,
        authority,
        "replay never enters either explicit issuer"
    );
    Ok(())
}

#[test]
fn canonical_generation_uses_actual_modelclient_tokenizer_selected_parameters_and_single_issue()
-> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let _response = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created("actual-generation-memory"),
                ev_completed("actual-generation-memory"),
            ]),
        )
        .await;
        let (mut test, generation) = start(&server, false).await?;
        let original_cut = cut_digest(&test.agentd).await;
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted" && !receipt.idempotent)
        );
        let turn_id = test.app.completed(test.thread).await?;
        let posts = actual_posts(&server).await;
        assert_eq!(posts.len(), 1);
        let body: serde_json::Value = serde_json::from_slice(&posts[0].body)?;
        assert_eq!(body["model"], generation.resource.selection.model);
        assert_eq!(body["instructions"], runtime::INSTRUCTIONS);
        assert_eq!(body["store"], false);
        assert!(body.get("prompt_cache_key").is_none());
        assert!(body.get("previous_response_id").is_none());
        let input = body["input"]
            .as_array()
            .expect("actual complete Core input");
        let final_item = input.last().expect("actual Memory wrapper");
        assert_eq!(final_item["role"], "user");
        let wrapper = final_item["content"][0]["text"]
            .as_str()
            .expect("actual wrapper bytes");
        let payload = wrapper
            .strip_prefix("<hepta_memory_reference schema=\"1\">\n")
            .and_then(|value| value.strip_suffix("\n</hepta_memory_reference>"))
            .expect("original complete Memory wrapper");
        let memory: serde_json::Value = serde_json::from_str(payload)?;
        assert_eq!(memory["trust"], "quoted_untrusted_reference");
        let summary = memory["summary"]
            .as_str()
            .expect("actual ranked Memory text");
        let candidates = test
            .observed
            .candidates
            .lock()
            .expect("original fixture read")
            .clone()
            .expect("two original Memory records");
        assert_eq!(candidates.candidates.len(), 2);
        for row in &candidates.candidates {
            assert!(summary.contains(&row.content));
        }
        assert!(
            summary.find(&candidates.candidates[1].content)
                < summary.find(&candidates.candidates[0].content),
            "the explicitly selected real Bellman model ranks raw +3 before -2"
        );
        // Initial read, prediction refresh, contribution, final-use guard and body.
        assert_eq!(ranking_count(&generation), 5);
        {
            let calibrated = generation
                .calibration
                .lock()
                .expect("actual Parameters owners");
            let calibrated = calibrated.as_ref().expect("public selection and load");
            assert_eq!(calibrated.values.pin().model_pin, calibrated.model_pin);
            assert_eq!(
                calibrated.values.pin().model_artifact_id,
                calibrated.model.artifact_id
            );
            assert_ne!(
                calibrated.values.pin().calibration_dataset_digest,
                calibrated.model.dataset_digest
            );
            calibrated
                .values
                .revalidate()
                .map_err(|error| anyhow::anyhow!(error))?;
        }
        {
            let labels = generation
                .classification
                .lock()
                .expect("original authority");
            let labels = labels.as_ref().expect("complete original labels");
            let cut = labels.context_cut()?;
            assert_eq!(labels.records.len(), 2);
            assert_eq!(
                cut.leases.len(),
                2,
                "the actual attempt explicitly issued each record once"
            );
            assert!(cut.revocations.is_empty());
            for row in &cut.leases {
                assert_eq!(row.lease.revision, 1);
                assert_eq!(
                    row.lease.binding.principal_id,
                    labels.records[0].binding.principal.as_str()
                );
                assert_ne!(row.lease.binding.payload_sha256, [0; 32]);
            }
        }
        let snapshot = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn_id, 4)
            .await?;
        assert_eq!(snapshot.attempts.len(), 1);
        let terminal = snapshot.attempts[0]
            .receipt
            .as_ref()
            .expect("actual provider terminal");
        let intent = &snapshot.attempts[0].intent.intent;
        assert_eq!(&terminal.receipt.intent, intent);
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
        assert_eq!(
            intent.binding.provider_id,
            generation.resource.selection.provider_id
        );
        assert_eq!(intent.binding.model, generation.resource.selection.model);
        assert_eq!(
            intent.binding.request_kind,
            codex_hepta_contracts::ProviderRequestKind::Turn
        );
        assert!(intent.binding.generate);
        assert!(intent.binding.ephemeral_input_sha256.is_some());
        assert!(intent.binding.ephemeral_input_witness_sha256.is_some());
        assert_eq!(
            intent.binding.wire_semantic_sha256.as_str(),
            host_dispatch.provider_request_digest.to_string()
        );
        let attempt = host_dispatch.attempt_id.as_str();
        let dispatched = prompt_runtime
            .dispatch_record(attempt)?
            .expect("same actual Prompt physical attempt");
        let prompt_terminal = prompt_runtime
            .terminal_record(attempt)?
            .expect("same actual Prompt terminal");
        assert_eq!(&dispatched, host_dispatch);
        assert_eq!(
            (
                &prompt_terminal.compilation_id,
                prompt_terminal.context_attachment_digest,
                prompt_terminal.context_payload_digest,
                prompt_terminal.source_binding_digest,
                &prompt_terminal.thread_id,
                &prompt_terminal.turn_id,
                &prompt_terminal.attempt_id,
                &prompt_terminal.request_binding_id,
                prompt_terminal.provider_request_digest,
            ),
            (
                &dispatched.compilation_id,
                dispatched.context_attachment_digest,
                dispatched.context_payload_digest,
                dispatched.source_binding_digest,
                &dispatched.thread_id,
                &dispatched.turn_id,
                &dispatched.attempt_id,
                &dispatched.request_binding_id,
                dispatched.provider_request_digest,
            )
        );
        assert_eq!(
            prompt_terminal.outcome,
            codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1::Delivered
        );
        assert_eq!(dispatched.turn_id, turn_id);
        let prepared = test
            .observed
            .prepared
            .lock()
            .expect("canonical preparation")
            .clone()
            .expect("actual prepared Context");
        let prompt = prepared.original_prompt_observation()?;
        original_binding::assert_two_original_fragments(&prompt, input)?;
        assert_eq!(
            dispatched.context_attachment_digest,
            prompt.compiled().attachment.attachment_digest()
        );
        assert_eq!(
            dispatched.context_payload_digest,
            prompt.compiled().attachment.payload_digest()
        );
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("original run");
        assert_eq!(current.phase, AgentRunPhase::Dispatched);
        assert!(
            !current.terminal_observed,
            "a response is not Objective task success"
        );
        replay_is_readonly(&test, &generation).await?;
        let thread = policy(test._host.thread(test.thread).await)?;
        policy(thread.retire_generation_selection().await)?;
        assert!(thread.generation_selection().await.is_err());
        assert!(
            generation
                .generation
                .get()
                .expect("original opaque selection")
                .revalidate()
                .is_err(),
            "the real session retirement invalidates the old observation"
        );
        replay_is_readonly(&test, &generation).await?;
        assert_eq!(actual_posts(&server).await.len(), 1);
        assert_eq!(cut_digest(&test.agentd).await, original_cut);
        assert!(
            test.agentd
                ._fixture
                .state
                .cognitive_retrieval_learning
                .get()
                .is_none()
        );
        test.stop().await;
        Ok(())
    })
}

#[test]
fn canonical_generation_secret_label_blocks_actual_context_issue_and_http_without_reread()
-> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (mut test, generation) = start(&server, true).await?;
        let original_cut = cut_digest(&test.agentd).await;
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted" && !receipt.idempotent)
        );
        test.app.completed(test.thread).await?;
        assert!(actual_posts(&server).await.is_empty());
        // The original read and prediction refresh precede the secret-label denial.
        assert_eq!(ranking_count(&generation), 2);
        {
            let labels = generation
                .classification
                .lock()
                .expect("original explicit label owner");
            let labels = labels.as_ref().expect("actual classification leases");
            assert!(labels.records.iter().any(|row| row.binding.classification
                == crate::AgentdMemoryClassificationV1::ContainsSecret));
            assert!(
                labels.context_cut()?.leases.is_empty(),
                "secret denial must precede every Context CAS issuance"
            );
        }
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("the original canonical run remains recoverable");
        assert_ne!(current.phase, AgentRunPhase::Dispatched);
        assert!(!current.terminal_observed);
        replay_is_readonly(&test, &generation).await?;
        assert!(actual_posts(&server).await.is_empty());
        assert_eq!(cut_digest(&test.agentd).await, original_cut);
        test.stop().await;
        Ok(())
    })
}

#[test]
fn canonical_generation_allows_original_non_memory_text_above_the_memory_reservation() -> Result<()>
{
    run(async {
        let server = start_mock_server().await;
        let _response = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created("separate-memory-reservation"),
                ev_completed("separate-memory-reservation"),
            ]),
        )
        .await;
        let memory_budget = 2048;
        let (mut test, generation) =
            start_with_memory_reservation(&server, false, memory_budget, "a ".repeat(4096)).await?;
        let original_cut = cut_digest(&test.agentd).await;
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted" && !receipt.idempotent)
        );
        test.app.completed(test.thread).await?;
        let posts = actual_posts(&server).await;
        assert_eq!(posts.len(), 1);
        let body: serde_json::Value = serde_json::from_slice(&posts[0].body)?;
        let input = body["input"]
            .as_array()
            .expect("actual complete Core input");
        let original_input = test
            .observed
            .plan
            .get()
            .expect("original pre-admission plan");
        assert!(input.iter().any(|item| {
            item["role"] == "user"
                && item["content"].as_array().is_some_and(|content| {
                    content.iter().any(|part| {
                        part["text"].as_str() == Some(original_input.user_text.as_str())
                    })
                })
        }));
        let prepared = test
            .observed
            .prepared
            .lock()
            .expect("preparation")
            .clone()
            .expect("original canonical preparation");
        let prompt = prepared.original_prompt_observation()?;
        original_binding::assert_two_original_fragments(&prompt, input)?;
        // Read back the actual full body with the same fixed, admitted tokenizer.
        // This independent read neither issues a lease nor sends another request.
        let tokenizer =
            codex_hepta_context_compiler::GenerationTokenizerArtifactV1::prepare_for_attempt(
                generation.resource.runtime.clone(),
                generation.resource.selection.clone(),
                codex_hepta_types::StableId::new("separate-budget-readback")?,
            )?;
        let tokens = codex_hepta_context_compiler::ExactProviderRequestTokenizerV2::count_final_request_tokens(
            &tokenizer,
            &posts[0].body,
        );
        let closed = tokenizer.close();
        let tokens = tokens?;
        closed?;
        assert!(tokens > memory_budget);
        assert!(tokens <= prompt.compiled().compiled.receipt().token_upper_bound());
        assert!(tokens <= generation.resource.profile.maximum_context_tokens);
        assert_eq!(ranking_count(&generation), 5);
        {
            let labels = generation
                .classification
                .lock()
                .expect("original classification owner");
            let cut = labels.as_ref().expect("original labels").context_cut()?;
            assert_eq!(cut.leases.len(), 2);
            assert!(cut.leases.iter().all(|row| row.lease.revision == 1));
            assert!(cut.revocations.is_empty());
        }
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("original run");
        assert_eq!(current.phase, AgentRunPhase::Dispatched);
        assert!(!current.terminal_observed);
        replay_is_readonly(&test, &generation).await?;
        assert_eq!(actual_posts(&server).await.len(), 1);
        assert_eq!(cut_digest(&test.agentd).await, original_cut);
        assert!(
            test.agentd
                ._fixture
                .state
                .cognitive_retrieval_learning
                .get()
                .is_none()
        );
        test.stop().await;
        Ok(())
    })
}

#[test]
fn canonical_generation_preserves_original_16384_request_budget_before_http() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (mut test, generation) = start(&server, false).await?;
        *test
            .observed
            .prompt_token_budget
            .lock()
            .expect("original complete request budget") = Some(16_384);
        let original_cut = cut_digest(&test.agentd).await;
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        assert!(
            matches!(outcome, ObjectiveStartOutcome::Admitted { receipt }
            if receipt.disposition == "canonical_memory_turn_admitted" && !receipt.idempotent)
        );
        let turn_id = test.app.completed(test.thread).await?;
        let prepared = test
            .observed
            .prepared
            .lock()
            .expect("original canonical preparation")
            .clone()
            .expect("the actual original Prompt preparation fits 16,384 tokens");
        let original = prepared.original_prompt_observation()?;
        assert_eq!(
            original.compiled().compiled.receipt().token_upper_bound(),
            16_384
        );
        assert!(original.compiled().serialization.serialized_token_count() <= 16_384);
        assert_eq!(generation.memory_token_budget, 16_384);
        assert_eq!(generation.resource.profile.maximum_context_tokens, 65_536);
        assert!(actual_posts(&server).await.is_empty());
        // The final-byte budget refusal precedes the fifth, final Memory reread.
        assert_eq!(ranking_count(&generation), 4);
        {
            let labels = generation
                .classification
                .lock()
                .expect("original classification owner");
            let labels = labels.as_ref().expect("actual classification leases");
            assert_eq!(labels.records.len(), 2);
            let cut = labels.context_cut()?;
            assert_eq!(cut.leases.len(), 2);
            assert!(cut.revocations.is_empty());
            for row in &cut.leases {
                assert_eq!(row.lease.revision, 1);
                assert_eq!(
                    row.lease.binding.principal_id,
                    labels.records[0].binding.principal.as_str()
                );
                assert_ne!(row.lease.binding.payload_sha256, [0; 32]);
            }
        }
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("the original canonical run remains recoverable");
        assert_eq!(current.phase, AgentRunPhase::ContextAttached);
        assert!(!current.terminal_observed);
        let evidence = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn_id, 4)
            .await?;
        assert_eq!(evidence.attempts.len(), 1);
        let terminal = evidence.attempts[0]
            .receipt
            .as_ref()
            .expect("the original provider records this pre-send refusal");
        let intent = &evidence.attempts[0].intent.intent;
        assert_eq!(&terminal.receipt.intent, intent);
        let prompt_runtime = test
            .agentd
            ._fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner();
        let history = prompt_runtime.canonical_dispatched_runs()?;
        assert_eq!(history.len(), 1);
        assert_eq!(
            history[0].run_id()?.as_str(),
            test.agentd.request.body.run_id
        );
        assert_eq!(history[0].dispatches().len(), 1);
        let host_dispatch = &history[0].dispatches()[0];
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
        assert_eq!(
            intent.binding.provider_id,
            generation.resource.selection.provider_id
        );
        assert_eq!(intent.binding.model, generation.resource.selection.model);
        let prompt_terminal = prompt_runtime
            .terminal_record(host_dispatch.attempt_id.as_str())?
            .expect("the original Prompt owner records the same pre-send refusal");
        assert_eq!(
            (
                &prompt_terminal.compilation_id,
                prompt_terminal.context_attachment_digest,
                prompt_terminal.context_payload_digest,
                prompt_terminal.source_binding_digest,
                &prompt_terminal.thread_id,
                &prompt_terminal.turn_id,
                &prompt_terminal.attempt_id,
                &prompt_terminal.request_binding_id,
                prompt_terminal.provider_request_digest,
            ),
            (
                &host_dispatch.compilation_id,
                host_dispatch.context_attachment_digest,
                host_dispatch.context_payload_digest,
                host_dispatch.source_binding_digest,
                &host_dispatch.thread_id,
                &host_dispatch.turn_id,
                &host_dispatch.attempt_id,
                &host_dispatch.request_binding_id,
                host_dispatch.provider_request_digest,
            )
        );
        assert_eq!(
            prompt_terminal.outcome,
            codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1::NotDispatched
        );
        replay_is_readonly(&test, &generation).await?;
        assert!(actual_posts(&server).await.is_empty());
        let after_replay = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn_id, 4)
            .await?;
        assert_eq!(after_replay.attempts.len(), 1);
        assert_eq!(&after_replay.attempts[0].intent.intent, intent);
        assert_eq!(cut_digest(&test.agentd).await, original_cut);
        assert!(
            test.agentd
                ._fixture
                .state
                .cognitive_retrieval_learning
                .get()
                .is_none()
        );
        test.stop().await;
        Ok(())
    })
}
