use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use anyhow::Context;
use anyhow::Result;
use codex_core::config::Config;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderSha256Digest;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::test_codex::test_codex;
use pretty_assertions::assert_eq;
use sha2::Digest as _;
use sha2::Sha256;

use super::model_provider_policy::ProviderPolicyState;
use super::model_provider_policy::TestDecision;
use super::model_provider_policy::test_provider_policy;
use super::model_provider_policy_http_ephemeral::run_http_policy_test;

const DEVELOPER_TEXT: &str = "bounded context policy: é";

struct AcceptingFinalUseGuard {
    calls: Arc<AtomicUsize>,
}

impl EphemeralModelInputFinalUseGuard for AcceptingFinalUseGuard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Box::pin(std::future::ready(Ok(())))
    }
}

struct DeveloperInput {
    guard_calls: Arc<AtomicUsize>,
}

impl EphemeralModelInputContributor for DeveloperInput {
    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        let proposal = (|| {
            let proposal = EphemeralModelInputProposal::new_developer_policy(
                EphemeralModelInputSource::parse("hepta_context_compiler_v2")?,
                input.attempt_id,
                input.base_logical_request_sha256.clone(),
                input.thread_id,
                input.turn_id,
                digest(b"bounded developer fixture binding"),
                digest(DEVELOPER_TEXT.as_bytes()),
                DEVELOPER_TEXT,
                8,
            )?;
            Ok(Some(proposal.with_final_use_guard(Box::new(
                AcceptingFinalUseGuard {
                    calls: Arc::clone(&self.guard_calls),
                },
            ))))
        })();
        Box::pin(std::future::ready(proposal))
    }
}

fn digest(bytes: &[u8]) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(format!("{:x}", Sha256::digest(bytes))).expect("test digest")
}

#[test]
fn developer_fragment_uses_provider_metadata_rules_before_http_serialization() -> Result<()> {
    run_http_policy_test(async {
        let server = start_mock_server().await;
        let response = mount_sse_once(
            &server,
            sse(vec![ev_response_created("resp-1"), ev_completed("resp-1")]),
        )
        .await;
        let policy = ProviderPolicyState::new(true, TestDecision::Allow);
        policy.terminal_release.add_permits(1);
        let guard_calls = Arc::new(AtomicUsize::new(0));
        let mut extensions = ExtensionRegistryBuilder::<Config>::new();
        extensions.model_provider_policy_contributor(test_provider_policy(Arc::clone(&policy)));
        extensions.ephemeral_model_input_contributor(Arc::new(DeveloperInput {
            guard_calls: Arc::clone(&guard_calls),
        }));
        let test = test_codex()
            .with_config(|config| {
                config.model_provider.mock_internal_chat_metadata = None;
            })
            .with_extensions(Arc::new(extensions.build()))
            .build(&server)
            .await?;
        assert!(
            !test
                .config
                .model_provider
                .accepts_internal_chat_message_metadata_for_request(&server.uri())
        );

        test.submit_turn("preserve the normal durable conversation")
            .await?;
        let request = response.single_request();
        let body = request.body_json();
        let item = body["input"]
            .as_array()
            .and_then(|items| items.last())
            .context("physical request must contain the appended developer item")?;
        assert_eq!(
            item,
            &serde_json::json!({
                "type": "message",
                "role": "developer",
                "content": [{"type": "input_text", "text": DEVELOPER_TEXT}],
            })
        );
        let text = item["content"][0]["text"]
            .as_str()
            .context("rendered developer text")?;
        assert_eq!(digest(text.as_bytes()), digest(DEVELOPER_TEXT.as_bytes()));
        assert!(body.get("prompt_cache_key").is_none());
        assert_eq!(body["store"], false);
        assert_eq!(guard_calls.load(Ordering::SeqCst), 1);
        assert_eq!(policy.begin_count.load(Ordering::SeqCst), 1);
        assert_eq!(policy.terminal_count.load(Ordering::SeqCst), 1);
        assert_eq!(policy.completed_count.load(Ordering::SeqCst), 1);

        test.codex.flush_rollout().await?;
        let rollout = std::fs::read_to_string(test.codex.rollout_path().expect("rollout path"))?;
        assert!(!rollout.contains(DEVELOPER_TEXT));
        Ok(())
    })
}
