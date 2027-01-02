//! Actual signed Objective control, original publication/run/Memory owners,
//! the embedded App Server and one original enforced provider-policy attempt.
//! The model endpoint and the explicitly named canonical/admission/tokenizer
//! materials remain qualification fixtures. No permission contributor is added.

use std::future::Future;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;

use anyhow::Result;
use codex_app_server::AppServerObjectiveTurnOwnerV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_protocol::ThreadId;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use wiremock::MockServer;
use wiremock::http::Method;

use crate::AgentCancellationDisposition;
use crate::AgentRunCancellation;
use crate::AgentRunPhase;
use crate::AgentRunReceipt;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceInvocationV2;
use crate::AgentdObjectiveMemoryTurnInputV1;
use crate::AgentdObjectiveMemoryTurnRouteV1;
use crate::AgentdPublishedObjectiveInputV1;
use crate::ObjectiveMemoryCandidatesV1;
use crate::PreparedAgentdIntelligenceRunV1;
use crate::state::AgentdState;

use super::*;

#[path = "objective_memory_canonical_runtime.rs"]
mod runtime;
use runtime::MODEL;
use runtime::PROVIDER;
use runtime::Runtime;

#[derive(Default)]
struct Observed {
    owner: OnceLock<Weak<AgentdState>>,
    thread: OnceLock<ThreadId>,
    model: Mutex<Option<RankFixture>>,
    candidates: Mutex<Option<ObjectiveMemoryCandidatesV1>>,
    prepared_run: Mutex<Option<AgentRunReceipt>>,
    prepared: Mutex<Option<PreparedAgentdIntelligenceRunV1>>,
    build_calls: AtomicUsize,
    plan_calls: AtomicUsize,
    fail_plan: AtomicBool,
    change_plan_text: AtomicBool,
    omit_original_plan: AtomicBool,
    planned_model: Mutex<Option<String>>,
    prompt_token_budget: Mutex<Option<u64>>,
    plan: OnceLock<AgentdObjectiveMemoryTurnInputV1>,
    adapters: OnceLock<Arc<Adapters>>,
    neuron: Mutex<Option<Box<dyn Send>>>,
}

struct Provider {
    inner: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    observed: Arc<Observed>,
}

impl AgentdIntelligenceInvocationProviderV1 for Provider {
    fn build(
        &self,
        _published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the actual signed caller must pass the original publication");
    }

    fn build_from_published_objective(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        assert_eq!(self.observed.build_calls.fetch_add(1, Ordering::SeqCst), 0);
        let source = objective.initial_memory_source()?;
        // This callback runs in the original bounded owner worker. Both reads
        // cross the actual SQLite/source path, with the actual signed source.
        let handle = tokio::runtime::Handle::current();
        let baseline = handle.block_on(source.read_candidates("lemon", /*limit*/ 4))?;
        assert_eq!(baseline.observation().candidates.len(), 2);
        let model = RankFixture::new(
            identity.agent_id.clone(),
            &items(baseline.observation()),
            &[-(2_i64 << 32), 3_i64 << 32],
        );
        let owner = self
            .observed
            .owner
            .get()
            .expect("original fixture owner")
            .upgrade()
            .expect("actual Agentd remains alive");
        assert!(owner.cognitive_ranker.set(model.ranker.clone()).is_ok());
        let ranked = handle.block_on(source.read_candidates("lemon", /*limit*/ 4))?;
        assert!(ranked.observation().selected_rank_policy_applied);
        *self.observed.candidates.lock().expect("real ranked rows") =
            Some(ranked.observation().clone());
        *self
            .observed
            .model
            .lock()
            .expect("retain actual artifact CURRENT") = Some(model);
        let published = objective.run_start_view(identity)?;
        let mut invocation = self.inner.build(&published)?;
        invocation.inputs.objective_envelope = objective.source().clone();
        invocation.inputs.objective_profile = objective.profile().clone();
        invocation.inputs.objective_context = objective.context().clone();
        Ok(invocation)
    }

    fn memory_turn_input_from_admitted(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
        prepared: &PreparedAgentdIntelligenceRunV1,
    ) -> Result<AgentdObjectiveMemoryTurnInputV1, AgentdError> {
        assert_eq!(self.observed.plan_calls.fetch_add(1, Ordering::SeqCst), 0);
        let client = AgentdClient::new(
            identity.control_socket.clone(),
            identity.agent_id.clone(),
            1,
        )?;
        let actual = tokio::runtime::Handle::current()
            .block_on(client.run_status(prepared.run_snapshot().run_id))?
            .expect("the original canonical owner attached Context before this callback");
        assert_eq!(actual.phase, AgentRunPhase::ContextAttached);
        assert!(!actual.idempotent);
        assert_eq!(
            actual.context_digest.as_deref(),
            Some(prepared.context_attachment().context_digest.as_str())
        );
        *self
            .observed
            .prepared_run
            .lock()
            .expect("actual final admission observation") = Some(actual);
        *self
            .observed
            .prepared
            .lock()
            .expect("retained exact original preparation") = Some(prepared.clone());
        if self.observed.fail_plan.load(Ordering::SeqCst) {
            return Err(AgentdError::Protocol(
                "qualification request translator unavailable".to_owned(),
            ));
        }
        assert_eq!(
            objective.record().snapshot.run_id.as_str(),
            prepared.run_snapshot().run_id
        );
        let mut input = self
            .observed
            .plan
            .get()
            .expect("original pre-admission request plan")
            .clone();
        if self.observed.change_plan_text.load(Ordering::SeqCst) {
            input
                .user_text
                .push_str(" A different post-admission instruction.");
        }
        Ok(input)
    }

    fn build_with_owner_sources(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV2, AgentdError> {
        let invocation = self.build_from_published_objective(identity, objective)?;
        if self.observed.omit_original_plan.load(Ordering::SeqCst) {
            return Ok(invocation.into());
        }
        let owner = self
            .observed
            .owner
            .get()
            .expect("actual Agentd owner")
            .upgrade()
            .expect("live original owner");
        let adapters = self
            .observed
            .adapters
            .get()
            .expect("shared qualification tokenizer");
        let mut profile = adapters.qualification_profile();
        let planned_model = self
            .observed
            .planned_model
            .lock()
            .expect("explicit qualification plan model")
            .clone()
            .unwrap_or_else(|| MODEL.to_owned());
        profile.provider_model_digest =
            codex_hepta_types::Digest32::of_bytes(planned_model.as_bytes());
        let token_budget = self
            .observed
            .prompt_token_budget
            .lock()
            .expect("original fixture request budget")
            .unwrap_or(profile.maximum_context_tokens);
        let prompt = crate::prompt_runtime::canonical_memory_prompt_fixture(
            &owner.prompt_pipeline_owner(),
            objective,
            &invocation.request,
            profile.clone(),
            token_budget,
            adapters.as_ref(),
        );
        assert!(
            adapters
                .canonical_prompt
                .set((profile, prompt.compilation().portfolio_receipt_digest))
                .is_ok()
        );
        let input = AgentdObjectiveMemoryTurnInputV1 {
            thread_id: *self.observed.thread.get().expect("actual embedded thread"),
            user_text: format!(
                "Read the reference for signed request {}.",
                objective.source().request_id
            ),
            memory_query: "lemon".to_owned(),
            memory_limit: 4,
        };
        assert!(self.observed.plan.set(input.clone()).is_ok());
        let prompt = objective
            .bind_memory_turn_to_current_prompt(prompt, input, PROVIDER.to_owned(), planned_model)
            .map_err(|error| {
                AgentdError::Protocol(format!("actual fixture canonical binding: {error}"))
            })?;
        let (invocation, neuron) =
            crate::intelligence_product::current_memory_prompt_invocation_fixture(
                invocation, prompt,
            );
        *self
            .observed
            .neuron
            .lock()
            .expect("retain the original MemoryCell owner") = Some(neuron);
        Ok(invocation)
    }
}

struct FullFixture {
    agentd: InputFixture,
    app: Runtime,
    observed: Arc<Observed>,
    adapters: Arc<Adapters>,
    thread: ThreadId,
    _memory: Arc<ObjectiveMemoryInputOwnerV1>,
    _host: Arc<AppServerObjectiveTurnOwnerV1>,
}

impl FullFixture {
    async fn start(server: &MockServer) -> Result<Self> {
        let observed = Arc::new(Observed::default());
        let captured = observed.clone();
        Self::start_original(
            server,
            observed,
            move |inner| {
                Arc::new(Provider {
                    inner,
                    observed: captured,
                })
            },
            None,
        )
        .await
    }

    async fn start_original(
        server: &MockServer,
        observed: Arc<Observed>,
        wrap: impl FnOnce(
            Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        generation_model: Option<(&str, &str)>,
    ) -> Result<Self> {
        Self::start_original_with_setup(
            server,
            observed,
            wrap,
            generation_model,
            crate::intuition_policy_serving::ServingProfile::Development,
            |_, _, _| {},
        )
        .await
    }

    async fn start_original_with_setup(
        server: &MockServer,
        observed: Arc<Observed>,
        wrap: impl FnOnce(
            Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        generation_model: Option<(&str, &str)>,
        profile: crate::intuition_policy_serving::ServingProfile,
        setup: impl FnOnce(
            &Arc<AgentdState>,
            &mut Option<Arc<std::sync::Mutex<crate::AgentdConfig>>>,
            &crate::AuthBusObjectiveIngress,
        ),
    ) -> Result<Self> {
        let agentd = InputFixture::start_with_profile_setup_and_sequence(
            wrap,
            generation_model.is_some(),
            profile,
            if generation_model.is_some() { 2 } else { 1 },
            setup,
        )
        .await;
        assert!(
            observed
                .owner
                .set(Arc::downgrade(&agentd._fixture.state))
                .is_ok()
        );
        seed_memory_value(
            &agentd,
            "canonical-first-lemon",
            "lemon canonical first source",
        )
        .await;
        seed_memory_value(
            &agentd,
            "canonical-second-lemon",
            "lemon canonical actual body: \"猫\"\\reference",
        )
        .await;
        let memory = Arc::new(policy(ObjectiveMemoryInputOwnerV1::new(2))?);
        let host = Arc::new(policy(AppServerObjectiveTurnOwnerV1::new(memory.host()))?);
        assert!(
            agentd
                ._fixture
                .state
                .objective_memory_input_host
                .set(memory.host())
                .is_ok()
        );
        assert!(
            agentd
                ._fixture
                .state
                .objective_turn_owner
                .set(host.clone())
                .is_ok()
        );
        // Production binding happens inside the actual embedded processor. No
        // test-only constructor supplies a manager, runtime or private lease.
        let prompt = agentd
            ._fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner()
            .host()?;
        let app = match generation_model {
            None => {
                Runtime::start(
                    agentd._fixture.state.identity(),
                    server,
                    host.host(),
                    prompt,
                )
                .await?
            }
            Some((provider, model)) => {
                Runtime::start_for_model(
                    agentd._fixture.state.identity(),
                    server,
                    host.host(),
                    prompt,
                    provider,
                    model,
                )
                .await?
            }
        };
        let thread = app.create_thread(agentd._fixture.state.identity()).await?;
        assert!(observed.thread.set(thread).is_ok());
        let adapters = Arc::new(Adapters::for_provider(PROVIDER, MODEL));
        assert!(observed.adapters.set(adapters.clone()).is_ok());
        if generation_model.is_none() {
            let route = AgentdObjectiveMemoryTurnRouteV1::new(&memory, &host, adapters.clone())?;
            assert!(
                agentd
                    ._fixture
                    .state
                    .objective_memory_turn_route
                    .set(Arc::new(route))
                    .is_ok()
            );
        }
        Ok(Self {
            agentd,
            app,
            observed,
            adapters,
            thread,
            _memory: memory,
            _host: host,
        })
    }

    async fn replay_refused(&self) -> Result<()> {
        let before = self
            .observed
            .model
            .lock()
            .expect("actual selected model")
            .as_ref()
            .expect("real Bellman artifact")
            .ranker
            .metrics()
            .rankings_applied;
        let outcome = self
            .agentd
            .client
            .objective_start(self.agentd.request.clone())
            .await?;
        let ObjectiveStartOutcome::Admitted { receipt } = outcome else {
            anyhow::bail!("replay must retain its actual immutable publication");
        };
        assert_eq!(receipt.disposition, "canonical_memory_replay_refused");
        assert!(receipt.idempotent);
        let publication = self
            .agentd
            .owner
            .get(&id(&self.agentd.request.body.run_id))?
            .expect("same original durable publication");
        assert_eq!(
            receipt.publication_digest,
            publication.record_digest().to_string()
        );
        assert_eq!(receipt.chain_digest, publication.chain_digest().to_string());
        assert_eq!(self.observed.build_calls.load(Ordering::SeqCst), 1);
        assert_eq!(self.observed.plan_calls.load(Ordering::SeqCst), 1);
        assert_eq!(
            self.observed
                .model
                .lock()
                .expect("original model")
                .as_ref()
                .expect("model")
                .ranker
                .metrics()
                .rankings_applied,
            before
        );
        Ok(())
    }

    async fn stop(self) {
        self.app
            .client
            .shutdown()
            .await
            .expect("actual embedded runtime shutdown");
        self.agentd.stop().await;
    }
}

fn policy<T>(result: Result<T, ModelProviderPolicyError>) -> Result<T> {
    result.map_err(|error| anyhow::anyhow!("{}: {}", error.reason_code(), error.detail()))
}

fn run(test: impl Future<Output = Result<()>>) -> Result<()> {
    tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .thread_stack_size(/*val*/ 16 * 1024 * 1024)
        .enable_all()
        .build()?
        .block_on(test)
}

async fn actual_posts(server: &MockServer) -> Vec<wiremock::Request> {
    server
        .received_requests()
        .await
        .expect("actual HTTP observations")
        .into_iter()
        .filter(|request| {
            request.method == Method::POST && request.url.path().ends_with("/responses")
        })
        .collect()
}

#[test]
fn first_signed_canonical_admission_reaches_actual_appserver_http_and_replay_cannot_send_twice()
-> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let _response = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created("actual-canonical-memory"),
                ev_completed("actual-canonical-memory"),
            ]),
        )
        .await;
        let mut test = FullFixture::start(&server).await?;
        let before = cut_digest(&test.agentd).await;
        let outcome = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await?;
        let ObjectiveStartOutcome::Admitted { receipt } = outcome else {
            anyhow::bail!("actual canonical admission did not retain its publication");
        };
        assert_eq!(receipt.disposition, "canonical_memory_turn_admitted");
        assert!(!receipt.idempotent);
        let turn_id = test.app.completed(test.thread).await?;
        assert_ne!(turn_id, test.agentd.request.body.run_id);
        let posts = actual_posts(&server).await;
        assert_eq!(posts.len(), 1);
        let body: serde_json::Value = serde_json::from_slice(&posts[0].body)?;
        assert_eq!(body["instructions"], runtime::INSTRUCTIONS);
        assert_eq!(body["store"], false);
        assert!(body.get("prompt_cache_key").is_none());
        assert!(body.get("previous_response_id").is_none());
        let original_input = test.observed.plan.get().expect("pre-admission plan");
        let input = body["input"]
            .as_array()
            .expect("actual Core complete input");
        let users: Vec<_> = input.iter().filter(|item| item["role"] == "user").collect();
        assert!(users.len() >= 2);
        assert_eq!(
            users[users.len() - 2]["content"][0]["text"],
            original_input.user_text
        );
        let prompt_parts: Vec<_> = input
            .iter()
            .filter(|item| item["role"] == "developer")
            .flat_map(|item| {
                item["content"]
                    .as_array()
                    .expect("actual developer content items")
            })
            .filter(|item| item["text"] == crate::prompt_runtime::CANONICAL_PROMPT_TEXT)
            .collect();
        assert_eq!(
            prompt_parts.len(),
            1,
            "the original selected Prompt bytes retain their developer role"
        );
        let item = body["input"]
            .as_array()
            .expect("actual Core input")
            .last()
            .expect("actual Memory item");
        assert_eq!(item["role"], "user");
        let text = item["content"][0]["text"]
            .as_str()
            .expect("actual untrusted Memory wrapper");
        let inner = text
            .strip_prefix("<hepta_memory_reference schema=\"1\">\n")
            .expect("original wrapper")
            .strip_suffix("\n</hepta_memory_reference>")
            .expect("original wrapper");
        let memory: serde_json::Value = serde_json::from_str(inner)?;
        assert_eq!(memory["trust"], "quoted_untrusted_reference");
        let summary = memory["summary"].as_str().expect("actual Memory summary");
        let candidates = test
            .observed
            .candidates
            .lock()
            .expect("actual ranked rows")
            .clone()
            .expect("original read");
        assert_eq!(candidates.candidates.len(), 2);
        for candidate in &candidates.candidates {
            assert!(summary.contains(&candidate.content));
        }
        assert!(
            summary.find(&candidates.candidates[0].content)
                < summary.find(&candidates.candidates[1].content)
        );
        let snapshot = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn_id, 4)
            .await?;
        assert_eq!(snapshot.attempts.len(), 1);
        assert!(
            snapshot.attempts[0].receipt.is_some(),
            "original enforced policy persists the same actual attempt terminal"
        );
        let terminal = snapshot.attempts[0]
            .receipt
            .as_ref()
            .expect("actual original terminal");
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
        assert_eq!(intent.binding.provider_id, runtime::PROVIDER);
        assert_eq!(intent.binding.model, runtime::MODEL);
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
        let attempt_id = host_dispatch.attempt_id.as_str();
        let dispatched = prompt_runtime
            .dispatch_record(attempt_id)?
            .expect("same actual original Prompt dispatch");
        let prompt_terminal = prompt_runtime
            .terminal_record(attempt_id)?
            .expect("same actual original Prompt terminal");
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
        assert_eq!(dispatched.attempt_id, attempt_id);
        assert_eq!(prompt_terminal.attempt_id, attempt_id);
        assert_eq!(
            prompt_terminal.outcome,
            codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1::Delivered
        );
        assert_eq!(dispatched.thread_id, test.thread.to_string());
        assert_eq!(dispatched.turn_id, turn_id);
        let prepared = test
            .observed
            .prepared
            .lock()
            .expect("retained canonical preparation")
            .clone()
            .expect("original prepared");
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
            "a completed model response is not Objective task success"
        );
        let attached = test
            .observed
            .prepared_run
            .lock()
            .expect("final admitted run")
            .clone()
            .expect("ContextAttached observation");
        assert_eq!(attached.phase, AgentRunPhase::ContextAttached);
        assert!(current.revision > attached.revision);
        assert_eq!(current.context_digest, attached.context_digest);
        assert_eq!(
            current.compilation_receipt_digest,
            attached.compilation_receipt_digest
        );
        let published = test
            .agentd
            .owner
            .get(&id(&test.agentd.request.body.run_id))?
            .expect("the same original immutable Objective publication");
        let mut history = prompt_runtime.canonical_dispatched_runs()?;
        assert_eq!(
            history.len(),
            1,
            "the production mint joined this actual physical attempt"
        );
        let publication = codex_hepta_learning_ledger::RunStartAppendReceipt {
            disposition: codex_hepta_learning_ledger::RunStartAppendDisposition::IdempotentReplay,
            sequence: published.publication_sequence(),
            record_digest: published.record_digest(),
            chain_digest: published.chain_digest(),
        };
        let evidence = crate::authbus_ingress::attached(&test.agentd._fixture.state)?;
        let checkpoint = history
            .remove(0)
            .bind_publication(published.record(), &publication)?
            .verify_provider_evidence(&evidence.evidence)
            .await?;
        assert_eq!(checkpoint.snapshot.run_id, prepared.run_snapshot().run_id);
        assert_eq!(
            checkpoint.snapshot.request_digest,
            prepared.run_snapshot().request_digest
        );
        assert_eq!(
            checkpoint.snapshot.body_digest,
            prepared.run_snapshot().body_digest
        );
        assert_eq!(
            checkpoint.snapshot.artifact_set_digest,
            prepared.run_snapshot().artifact_set_digest
        );
        assert_eq!(checkpoint.revision, attached.revision);
        assert_eq!(Some(checkpoint.context_digest), attached.context_digest);
        assert_eq!(
            Some(checkpoint.compilation_receipt_digest),
            attached.compilation_receipt_digest
        );
        // The real original runtime rereads its locked durable journal here.
        // Reconciliation must preserve the live run and perform no new send.
        test.agentd
            ._fixture
            .state
            .objective_runtime
            .get()
            .expect("original Objective runtime")
            .reconcile(
                &test.agentd._fixture.state,
                current.generation,
                crate::authbus_ingress::now_ms()?,
            )
            .await?;
        let observed = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("the same still-live canonical run");
        assert_eq!(observed.phase, current.phase);
        assert_eq!(observed.revision, current.revision);
        assert!(!observed.terminal_observed);
        assert_eq!(actual_posts(&server).await.len(), 1);
        let cancelled = test
            .agentd
            .client
            .run_cancel(
                current.run_id,
                current.revision,
                "actual post-dispatch cancellation".to_owned(),
            )
            .await?;
        assert_eq!(
            cancelled.disposition,
            AgentCancellationDisposition::CancellingAfterDispatch
        );
        test.replay_refused().await?;
        assert_eq!(actual_posts(&server).await.len(), 1);
        assert_eq!(cut_digest(&test.agentd).await, before);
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
fn actual_incomplete_provider_stream_leaves_canonical_run_indeterminate_and_refuses_replay()
-> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let _response = mount_sse_once(
            &server,
            sse(vec![ev_response_created("actual-incomplete-canonical")]),
        )
        .await;
        let mut test = FullFixture::start(&server).await?;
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
        assert_eq!(actual_posts(&server).await.len(), 1);
        let snapshot = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn_id, 4)
            .await?;
        assert_eq!(snapshot.attempts.len(), 1);
        assert!(snapshot.attempts[0].receipt.is_some());
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("original run");
        assert_eq!(current.phase, AgentRunPhase::Indeterminate);
        assert!(!current.terminal_observed);
        test.replay_refused().await?;
        assert_eq!(actual_posts(&server).await.len(), 1);
        test.stop().await;
        Ok(())
    })
}

#[test]
fn actual_run_cancel_during_final_memory_proof_prevents_dispatch_transition_and_http() -> Result<()>
{
    run(async {
        let server = start_mock_server().await;
        let mut test = FullFixture::start(&server).await?;
        let observed = Arc::new(Mutex::new(None::<AgentRunCancellation>));
        let cancelled = observed.clone();
        let identity = test.agentd._fixture.state.identity();
        let client = AgentdClient::new(
            identity.control_socket.clone(),
            identity.agent_id.clone(),
            1,
        )?;
        let run_id = test.agentd.request.body.run_id.clone();
        let handle = tokio::runtime::Handle::current();
        *test
            .adapters
            .after_provider_tokenization
            .lock()
            .expect("final full-byte tokenization callback") = Some(Box::new(move || {
            // The exact synchronous tokenizer boundary pauses while another
            // client mutates the original run through its real control API.
            // No test code acquires or edits the private run coordinator.
            let actual = std::thread::spawn(move || {
                handle.block_on(async move {
                    let current = client
                        .run_status(run_id.clone())
                        .await
                        .expect("actual independent control read")
                        .expect("actual canonical run");
                    assert_eq!(current.phase, AgentRunPhase::ContextAttached);
                    client
                        .run_cancel(
                            run_id,
                            current.revision,
                            "cancel during final Memory proof".to_owned(),
                        )
                        .await
                        .expect("actual original cancellation owner")
                })
            })
            .join()
            .expect("independent control thread");
            *cancelled.lock().expect("actual cancellation receipt") = Some(actual);
        }));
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
        assert!(actual_posts(&server).await.is_empty());
        let cancellation = observed
            .lock()
            .expect("actual cancellation observation")
            .clone()
            .expect("callback ran");
        assert_eq!(
            cancellation.disposition,
            AgentCancellationDisposition::CancelledBeforeDispatch
        );
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("original run");
        assert_eq!(current.phase, AgentRunPhase::Cancelled);
        assert_eq!(current.revision, cancellation.receipt.revision);
        let snapshot = test
            .app
            .evidence
            .read_provider_turn_snapshot(&test.thread.to_string(), &turn_id, 4)
            .await?;
        assert_eq!(
            snapshot.attempts.len(),
            1,
            "the original provider lease preceded the final Memory gate"
        );
        assert!(
            snapshot.attempts[0].receipt.is_some(),
            "the original policy closes its own rejected send"
        );
        test.replay_refused().await?;
        assert!(actual_posts(&server).await.is_empty());
        test.stop().await;
        Ok(())
    })
}

#[test]
fn failed_host_request_translation_keeps_publication_and_replay_does_not_restart_core() -> Result<()>
{
    run(async {
        let server = start_mock_server().await;
        let test = FullFixture::start(&server).await?;
        test.observed.fail_plan.store(true, Ordering::SeqCst);
        let failure = test
            .agentd
            .client
            .objective_start(test.agentd.request.clone())
            .await
            .expect_err("explicit host translator is unavailable after final canonical admission");
        assert!(
            failure
                .to_string()
                .contains("qualification request translator unavailable")
        );
        let publication = test
            .agentd
            .owner
            .get(&id(&test.agentd.request.body.run_id))?
            .expect("original immutable publication survives failed translation");
        assert_eq!(
            publication.record().snapshot.run_id.as_str(),
            test.agentd.request.body.run_id
        );
        let current = test
            .agentd
            .client
            .run_status(test.agentd.request.body.run_id.clone())
            .await?
            .expect("original run");
        assert_eq!(current.phase, AgentRunPhase::ContextAttached);
        test.observed.fail_plan.store(false, Ordering::SeqCst);
        // Restoring a producer does not mint a second first publication. Actual
        // durable recovery/operations takeover remains a separate requirement.
        test.replay_refused().await?;
        assert!(actual_posts(&server).await.is_empty());
        test.stop().await;
        Ok(())
    })
}

#[path = "objective_memory_canonical_binding_tests.rs"]
mod original_binding;

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
#[path = "objective_memory_canonical_generation_tests.rs"]
mod actual_generation;
