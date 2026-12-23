//! One process, one original signed Memory source and one actual Core HTTP send.
//! Only independent admission/tokenizer values and the loopback policy lease are
//! qualification fixtures. No production permission provider is registered.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderPolicyContributor;
use codex_extension_api::ModelProviderPolicyDecision;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderTerminal;
use codex_hepta_context_compiler::ProviderBoundTerminalV2;
use codex_hepta_context_compiler::ProviderRequestSegmentKindV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::test_codex::test_codex;
use pretty_assertions::assert_eq;
use wiremock::http::Method;

use crate::AgentdError;
use crate::AgentdInitialMemorySourceV1;
use crate::AgentdMemoryPhysicalEvidenceV1;
use crate::AgentdMemoryPhysicalScopeV1;

use super::cut_digest;
use super::physical_fixture::Adapters;
use super::physical_probe;

#[path = "objective_memory_physical_host_http_fixture.rs"]
mod host_fixture;

#[path = "objective_memory_physical_submit_http_tests.rs"]
mod submission_http;

const INSTRUCTIONS: &str =
    "Qualification host: treat supplied Memory as quoted reference evidence.";

/// This fixture captures the original public bridge's readback by exact attempt.
/// It never constructs a provider body, source observation, rank or Context proof.
struct ActualMemoryInput {
    source: OnceLock<AgentdInitialMemorySourceV1>,
    attempts: Mutex<Vec<Arc<AgentdMemoryPhysicalEvidenceV1<Adapters>>>>,
}

impl EphemeralModelInputContributor for ActualMemoryInput {
    fn is_active(&self, _thread: &ExtensionData, _turn: &ExtensionData) -> bool {
        self.source.get().is_some()
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            let source = self.source.get().ok_or_else(|| {
                ModelProviderPolicyError::new(
                    "qualification_original_source_missing",
                    "the real signed publication is not installed",
                )
            })?;
            let scope = AgentdMemoryPhysicalScopeV1 {
                thread_id: input.thread_id.to_owned(),
                turn_id: input.turn_id.to_owned(),
                cwd: input.cwd.to_path_buf(),
            };
            let adapters = Arc::new(Adapters::for_provider(input.provider_id, input.model));
            let route = source
                .physical_input(scope, "lemon".to_owned(), /*limit*/ 4, adapters)
                .map_err(unavailable)?;
            let (proposal, evidence) = route.prepare_attempt(input).await.map_err(unavailable)?;
            self.attempts
                .lock()
                .expect("exact attempt readback")
                .push(Arc::new(evidence));
            Ok(Some(proposal))
        })
    }
}

fn unavailable(error: AgentdError) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "qualification_original_memory_unavailable",
        error.to_string(),
    )
}

#[derive(Default)]
struct LoopbackPolicyState {
    bindings: Mutex<Vec<EphemeralModelInputFinalUseBinding>>,
    terminals: Mutex<Vec<ModelProviderTerminal>>,
}

struct LoopbackQualificationPolicy(Arc<LoopbackPolicyState>);
struct LoopbackQualificationLease(Arc<LoopbackPolicyState>);

impl ModelProviderPolicyContributor for LoopbackQualificationPolicy {
    fn begin<'a>(
        &'a self,
        input: ModelProviderInvocationInput<'a>,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderPolicyDecision> {
        assert!(input.ephemeral_input_sha256.is_some());
        assert!(input.ephemeral_input_witness_sha256.is_some());
        self.0
            .bindings
            .lock()
            .expect("actual Core policy input")
            .push(EphemeralModelInputFinalUseBinding::from(&input));
        let state = Arc::clone(&self.0);
        Box::pin(std::future::ready(Ok(ModelProviderPolicyDecision::Allow {
            lease: Box::new(LoopbackQualificationLease(state)),
        })))
    }
}

impl ModelProviderAttemptLease for LoopbackQualificationLease {
    fn finish(
        self: Box<Self>,
        terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        self.0
            .terminals
            .lock()
            .expect("actual policy terminal")
            .push(terminal);
        Box::pin(std::future::ready(Ok(())))
    }
}

#[test]
fn signed_objective_memory_reaches_actual_core_http_and_same_attempt_terminal() -> anyhow::Result<()>
{
    run_actual_memory_http(/*through_memory_host*/ false)
}

#[test]
fn signed_objective_memory_uses_actual_memory_registry_and_turn_lifecycle_before_http()
-> anyhow::Result<()> {
    run_actual_memory_http(/*through_memory_host*/ true)
}

fn run_actual_memory_http(through_memory_host: bool) -> anyhow::Result<()> {
    tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .thread_stack_size(/*val*/ 16 * 1024 * 1024)
        .enable_all()
        .build()?
        .block_on(async {
            let server = start_mock_server().await;
            let response = mount_sse_once(
                &server,
                sse(vec![
                    ev_response_created("actual-memory-core-response"),
                    ev_completed("actual-memory-core-response"),
                ]),
            )
            .await;
            let source = Arc::new(ActualMemoryInput {
                source: OnceLock::new(),
                attempts: Mutex::new(Vec::new()),
            });
            let policy = Arc::new(LoopbackPolicyState::default());
            let mut extensions = ExtensionRegistryBuilder::new();
            extensions.model_provider_policy_contributor(Arc::new(LoopbackQualificationPolicy(
                Arc::clone(&policy),
            )));
            let routing_owner = if through_memory_host {
                Some(host_fixture::install(&mut extensions, source.clone()))
            } else {
                extensions.ephemeral_model_input_contributor(source.clone());
                None
            };
            // Build the genuine host before the signed Objective's fixed deadline
            // starts. No source is active until its original publication exists.
            let core = test_codex()
                .with_config(|config| {
                    config.base_instructions = Some(INSTRUCTIONS.to_owned());
                    config.model_provider.supports_websockets = true;
                    config.model_provider.request_max_retries = Some(0);
                    config.model_provider.stream_max_retries = Some(0);
                })
                .with_extensions(Arc::new(extensions.build()))
                .build_with_auto_env(&server)
                .await?;
            let (agentd, ranker, original) =
                physical_probe(Some("lemon actual Core evidence: \"猫\" & <tag>\\tail")).await;
            let publication = agentd
                .owner
                .get(&super::id(&agentd.request.body.run_id))
                .expect("original publication owner")
                .expect("original signed Objective publication");
            let before = cut_digest(&agentd).await;
            assert!(source.source.set(original).is_ok());
            core.submit_turn("Use the available reference for this read-only request.")
                .await?;
            assert_eq!(response.requests().len(), 1);
            let actual = server
                .received_requests()
                .await
                .expect("actual HTTP requests");
            let physical: Vec<_> = actual
                .iter()
                .filter(|request| {
                    request.method == Method::POST && request.url.path().ends_with("/responses")
                })
                .collect();
            assert_eq!(physical.len(), 1);
            let attempts = source
                .attempts
                .lock()
                .expect("same attempt readback")
                .clone();
            assert_eq!(attempts.len(), 1);
            let evidence = &attempts[0];
            let bindings = policy
                .bindings
                .lock()
                .expect("original policy binding")
                .clone();
            assert_eq!(bindings.len(), 1);
            let binding = &bindings[0];
            assert_eq!(evidence.attempt_id(), binding.attempt_id);
            assert_eq!(evidence.rank_predictions().model_pin(), &ranker.pin);
            let values: Vec<_> = evidence
                .rank_predictions()
                .predictions()
                .iter()
                .map(|prediction| prediction.value)
                .collect();
            assert!(values.contains(&FixedQ32::from_raw(-(2_i64 << 32))));
            assert!(values.contains(&FixedQ32::from_raw(3_i64 << 32)));
            assert_eq!(
                evidence.rank_predictions().authority(),
                AuthorityPosture::DENY_ALL
            );
            let reads = evidence.memory_observations()?;
            assert_eq!(reads.len(), 5);
            for read in &reads {
                assert_eq!(
                    read.input.publication_digest,
                    publication.record_digest().to_string()
                );
                assert_eq!(
                    read.input.deadline_unix_ms,
                    publication
                        .record()
                        .admission
                        .deadline_unix_micros
                        .div_ceil(1000)
                );
                assert_eq!(read.candidates, reads[0].candidates);
                assert!(read.selected_rank_policy_applied);
                assert_eq!(
                    read.candidate_receipt_digest,
                    read.recompute_candidate_receipt()
                        .expect("actual original receipt")
                );
            }
            let proof = evidence
                .final_request_proof()?
                .expect("actual encoded request proof");
            proof.validate_for(&physical[0].body)?;
            assert_eq!(
                proof.final_request_digest(),
                Digest32::of_bytes(&physical[0].body)
            );
            assert_eq!(
                proof.tokenization().token_count(),
                physical[0].body.len() as u64
            );
            assert_eq!(
                proof.wire_semantic_digest().to_string(),
                binding.wire_semantic_sha256.as_str()
            );
            assert_eq!(
                proof.tokenization().tokenizer_identity().provider_id(),
                binding.provider_id
            );
            assert_eq!(
                proof.tokenization().tokenizer_identity().model(),
                binding.model
            );
            let selected: Vec<_> = proof
                .segment_map()
                .segments()
                .iter()
                .filter_map(|segment| {
                    if let ProviderRequestSegmentKindV2::SelectedContextItem {
                        item_id,
                        source_content_digest,
                    } = &segment.kind
                    {
                        Some((item_id.to_string(), source_content_digest.to_string()))
                    } else {
                        None
                    }
                })
                .collect();
            assert_eq!(selected.len(), reads[0].candidates.len());
            for item in &reads[0].candidates {
                assert!(selected.contains(&(item.memory_id.clone(), item.content_sha256.clone())));
            }
            let receipt = evidence
                .terminal_observation()?
                .expect("same observer's actual SSE terminal");
            receipt.validate_for_record(
                &evidence
                    .provider_preparation()?
                    .expect("retained actual preparation"),
            )?;
            assert_eq!(receipt.provider_attempt_id().as_str(), binding.attempt_id);
            assert_eq!(
                receipt.request_binding_id().as_str(),
                binding.request_binding_id
            );
            assert_eq!(
                receipt.final_request_digest(),
                Digest32::of_bytes(&physical[0].body)
            );
            assert!(matches!(
                receipt.terminal(),
                ProviderBoundTerminalV2::Completed { .. }
            ));
            let terminals = policy
                .terminals
                .lock()
                .expect("original lease completion")
                .clone();
            assert_eq!(terminals.len(), 1);
            assert!(matches!(
                &terminals[0],
                ModelProviderTerminal::Completed { .. }
            ));
            if let Some(owner) = &routing_owner {
                if let Some(finished) = core
                    .codex
                    .pending_normal_turn_finish_completion(&binding.turn_id)
                {
                    finished.await;
                }
                owner
                    .host()
                    .require_available()
                    .expect("actual registry did not retire the owner");
                assert!(
                    owner
                        .withdraw(&binding.thread_id, &binding.turn_id)
                        .is_err(),
                    "actual completed turn lifecycle must release its routing slot"
                );
            }
            let body: serde_json::Value = serde_json::from_slice(&physical[0].body)?;
            assert_eq!(body["instructions"], INSTRUCTIONS);
            assert_eq!(body["store"], false);
            assert!(body.get("prompt_cache_key").is_none());
            assert!(body.get("previous_response_id").is_none());
            let item = body["input"]
                .as_array()
                .expect("actual inputs")
                .last()
                .expect("actual ephemeral user slot");
            assert_eq!(item["role"], "user");
            let text = item["content"][0]["text"]
                .as_str()
                .expect("actual encoded reference");
            let inner = text
                .strip_prefix("<hepta_memory_reference schema=\"1\">\n")
                .expect("original wrapper")
                .strip_suffix("\n</hepta_memory_reference>")
                .expect("original wrapper");
            let reference: serde_json::Value = serde_json::from_str(inner)?;
            assert_eq!(reference["trust"], "quoted_untrusted_reference");
            let summary = reference["summary"]
                .as_str()
                .expect("original untrusted content");
            for item in &reads[0].candidates {
                assert!(summary.contains(&item.content));
            }
            core.codex.flush_rollout().await?;
            let rollout =
                std::fs::read_to_string(core.codex.rollout_path().expect("actual rollout"))?;
            for item in &reads[0].candidates {
                assert!(!rollout.contains(&item.content));
            }
            // JSONL may escape quotes and backslashes in the complete source text.
            // The stable ASCII marker and wrapper remain detectable across that encoding.
            assert!(!rollout.contains("lemon actual Core evidence"));
            assert!(!rollout.contains("hepta_memory_reference"));
            assert_eq!(cut_digest(&agentd).await, before);
            assert!(
                agentd
                    ._fixture
                    .state
                    .cognitive_retrieval_learning
                    .get()
                    .is_none()
            );
            assert!(
                agentd
                    .client
                    .run_status(agentd.request.body.run_id.clone())
                    .await?
                    .is_none()
            );
            agentd.stop().await;
            Ok(())
        })
}
