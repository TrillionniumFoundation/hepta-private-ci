//! The production weak-source factory and real Core-allocated submission seam.
//! Tokenizer/admission and the loopback provider lease remain qualification
//! fixtures. The original signed probe still does not start downstream agentd
//! Objective orchestration; this test does not claim that separate front door.

use std::time::Duration;

use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_hepta_memory::CognitiveRuntime;
use codex_hepta_memory_extension::HeptaMemoryThreadConfig;
use codex_protocol::error::CodexErr;
use codex_protocol::protocol::EventMsg;
use codex_protocol::turn_input::StartIfIdleSubmission;
use codex_protocol::turn_input::TurnInput;
use codex_protocol::turn_input::TurnInputRequest;
use codex_protocol::user_input::UserInput;
use core_test_support::wait_for_event;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::*;

#[test]
fn signed_objective_source_factory_uses_core_allocated_scope_and_actual_memory_registry_http() -> anyhow::Result<()> {
    tokio::runtime::Builder::new_multi_thread().worker_threads(2)
        .thread_stack_size(/*val*/ 16 * 1024 * 1024).enable_all().build()?.block_on(async {
        let server = start_mock_server().await;
        let response = mount_sse_once(&server, sse(vec![
            ev_response_created("allocated-memory-response"), ev_completed("allocated-memory-response"),
        ])).await;
        let policy = Arc::new(LoopbackPolicyState::default());
        let owner = ObjectiveMemoryInputOwnerV1::new(2).expect("bounded actual routing owner");
        let mut registry = ExtensionRegistryBuilder::new();
        registry.model_provider_policy_contributor(Arc::new(LoopbackQualificationPolicy(policy.clone())));
        codex_hepta_memory_extension::install_with_objective_memory_input(
            &mut registry, None, CognitiveRuntime::Absent, None, false, None, false, None,
            Some(owner.host()), |_| Some(HeptaMemoryThreadConfig::conservative_read_only_proposal()),
        );
        let core = test_codex().with_config(|config| {
            config.base_instructions = Some(INSTRUCTIONS.to_owned());
            config.model_provider.supports_websockets = true;
            config.model_provider.request_max_retries = Some(0);
            config.model_provider.stream_max_retries = Some(0);
        }).with_extensions(Arc::new(registry.build())).build_with_auto_env(&server).await?;
        let (agentd, model, original) = physical_probe(Some("lemon allocated Core source: \"猫\"\\actual")).await;
        let initial = original.read_candidates("lemon", /*limit*/ 4).await?;
        assert!(initial.observation().selected_rank_policy_applied);
        let before = cut_digest(&agentd).await;
        let adapters = Arc::new(Adapters::for_provider(
            &core.config.model_provider.name, &core.session_configured.model,
        ));
        let source = original.physical_source_factory(
            core.config.cwd.to_path_buf(), "lemon".to_owned(), /*limit*/ 4, adapters,
        )?;
        let request = TurnInputRequest::new(TurnInput::UserInput {
            content: vec![UserInput::Text { text: "Use the independently sourced quoted Memory.".to_owned(), text_elements: Vec::new() }],
            client_id: Some("allocated-memory-original-client".to_owned()),
        });
        // No caller-provided thread/turn ID and no lifecycle staging fixture.
        let submission = core.codex.start_objective_memory_turn_if_idle(request, &owner, source)
            .await.map_err(CodexErr::from)?;
        let StartIfIdleSubmission::Started { turn_id } = submission else { panic!("actual idle Core did not admit source"); };
        assert_ne!(turn_id, agentd.request.body.run_id);
        tokio::time::timeout(Duration::from_secs(10), wait_for_event(&core.codex,
            |event| matches!(event, EventMsg::TurnComplete(complete) if complete.turn_id == turn_id))).await?;
        assert_eq!(response.requests().len(), 1);
        let bindings = policy.bindings.lock().expect("actual policy invocation").clone();
        assert_eq!(bindings.len(), 1);
        assert_eq!(bindings[0].turn_id, turn_id);
        assert!(bindings[0].ephemeral_input_sha256.is_some());
        assert!(bindings[0].ephemeral_input_witness_sha256.is_some());
        let body = response.single_request().body_json();
        assert_eq!(body["store"], false);
        assert!(body.get("prompt_cache_key").is_none());
        assert!(body.get("previous_response_id").is_none());
        assert_eq!(body["instructions"], INSTRUCTIONS);
        let item = body["input"].as_array().expect("actual inputs").last().expect("actual Memory item");
        assert_eq!(item["role"], "user");
        let text = item["content"][0]["text"].as_str().expect("actual untrusted wrapper");
        let inner = text.strip_prefix("<hepta_memory_reference schema=\"1\">\n").expect("wrapper")
            .strip_suffix("\n</hepta_memory_reference>").expect("wrapper");
        let reference: serde_json::Value = serde_json::from_str(inner)?;
        assert_eq!(reference["trust"], "quoted_untrusted_reference");
        let summary = reference["summary"].as_str().expect("original source content");
        for candidate in &initial.observation().candidates { assert!(summary.contains(&candidate.content)); }
        let terminals = policy.terminals.lock().expect("same attempt policy terminal").clone();
        assert_eq!(terminals.len(), 1);
        assert!(matches!(&terminals[0], ModelProviderTerminal::Completed { .. }));
        let current = model.ranker.current_policy_digest(
            &agentd._fixture.state.identity().agent_id, agentd._fixture.state.identity().spawn_generation,
        ).expect("original CURRENT remains live");
        assert_eq!(current, model.pin.payload_digest);
        if let Some(finished) = core.codex.pending_normal_turn_finish_completion(&turn_id) { finished.await; }
        assert!(owner.withdraw(&bindings[0].thread_id, &turn_id).is_err());
        core.codex.flush_rollout().await?;
        let rollout = std::fs::read_to_string(core.codex.rollout_path().expect("actual rollout"))?;
        assert!(!rollout.contains("lemon allocated Core source"));
        assert!(!rollout.contains("hepta_memory_reference"));
        assert_eq!(cut_digest(&agentd).await, before);
        assert!(agentd._fixture.state.cognitive_retrieval_learning.get().is_none());
        assert!(agentd.client.run_status(agentd.request.body.run_id.clone()).await?.is_none());
        agentd.stop().await;
        Ok(())
    })
}
