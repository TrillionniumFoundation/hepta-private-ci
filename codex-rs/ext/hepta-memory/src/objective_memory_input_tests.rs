use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_hepta_memory::CognitiveRuntime;
use pretty_assertions::assert_eq;

use super::ObjectiveMemoryInputRouter;
use crate::HeptaMemoryThreadConfig;
use crate::extension::HeptaMemoryThreadState;

struct CountedInput(AtomicUsize);

impl EphemeralModelInputContributor for CountedInput {
    fn contribute<'a>(
        &'a self,
        _input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Box::pin(std::future::ready(Ok(None)))
    }
}

struct Scope {
    session: ExtensionData,
    thread: ExtensionData,
    turn: ExtensionData,
    digest: ModelProviderSha256Digest,
}

impl Scope {
    fn new(features_enabled: bool) -> Self {
        let thread = ExtensionData::new("thread");
        thread.insert(HeptaMemoryThreadState::for_cognitive_test(features_enabled));
        Self {
            session: ExtensionData::new("session"),
            thread,
            turn: ExtensionData::new("turn"),
            digest: ModelProviderSha256Digest::parse("a".repeat(/*n*/ 64)).expect("fixture digest"),
        }
    }

    fn input(&self) -> EphemeralModelInputContext<'_> {
        EphemeralModelInputContext {
            schema_version: 1,
            session_store: &self.session,
            thread_store: &self.thread,
            turn_store: &self.turn,
            attempt_id: "attempt",
            base_logical_request_sha256: &self.digest,
            thread_id: "thread",
            turn_id: "turn",
            cwd: Path::new("/workspace/qualification"),
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "qualification",
            model: "qualification-model",
            transport: ModelProviderTransport::Http,
            generate: true,
            model_context_window: Some(8192),
            max_content_bytes: 999,
            max_content_tokens: 999,
        }
    }
}

#[tokio::test]
async fn ordinary_turn_keeps_its_original_route_and_cannot_be_upgraded_late() {
    let owner = ObjectiveMemoryInputOwnerV1::new(1).expect("owner");
    let automatic = Arc::new(CountedInput(AtomicUsize::new(0)));
    let router = ObjectiveMemoryInputRouter {
        objective: owner.host(),
        automatic: automatic.clone(),
    };
    let scope = Scope::new(true);
    assert!(
        router
            .contribute(scope.input())
            .await
            .expect("ordinary route")
            .is_none()
    );
    assert_eq!(automatic.0.load(Ordering::SeqCst), 1);
    assert!(owner.stage("thread", "turn", automatic.clone()).is_err());
}

#[tokio::test]
async fn required_objective_abstention_or_withdrawal_never_calls_automatic_recall() {
    for withdrawn in [false, true] {
        let owner = ObjectiveMemoryInputOwnerV1::new(1).expect("owner");
        let automatic = Arc::new(CountedInput(AtomicUsize::new(0)));
        let required = Arc::new(CountedInput(AtomicUsize::new(0)));
        owner
            .stage("thread", "turn", required.clone())
            .expect("stage required source");
        if withdrawn {
            owner.withdraw("thread", "turn").expect("withdraw");
        }
        let router = ObjectiveMemoryInputRouter {
            objective: owner.host(),
            automatic: automatic.clone(),
        };
        let scope = Scope::new(true);
        assert!(router.is_active(&scope.thread, &scope.turn));
        assert!(router.contribute(scope.input()).await.is_err());
        assert_eq!(automatic.0.load(Ordering::SeqCst), 0);
        assert_eq!(required.0.load(Ordering::SeqCst), usize::from(!withdrawn));
    }
}

#[tokio::test]
async fn objective_route_preserves_the_original_memory_feature_gate() {
    let owner = ObjectiveMemoryInputOwnerV1::new(1).expect("owner");
    let automatic = Arc::new(CountedInput(AtomicUsize::new(0)));
    let required = Arc::new(CountedInput(AtomicUsize::new(0)));
    owner
        .stage("thread", "turn", required.clone())
        .expect("stage required source");
    let router = ObjectiveMemoryInputRouter {
        objective: owner.host(),
        automatic: automatic.clone(),
    };
    let scope = Scope::new(false);
    let error = router
        .contribute(scope.input())
        .await
        .err()
        .expect("feature scope refusal");
    assert_eq!(
        error.reason_code(),
        "objective_memory_feature_scope_unavailable"
    );
    assert_eq!(automatic.0.load(Ordering::SeqCst), 0);
    assert_eq!(required.0.load(Ordering::SeqCst), 0);
}

#[test]
fn actual_memory_installer_registers_one_input_route_and_no_provider_permission() {
    let owner = ObjectiveMemoryInputOwnerV1::new(1).expect("owner");
    for enabled in [false, true] {
        let mut builder = ExtensionRegistryBuilder::<()>::new();
        crate::install_with_objective_memory_input(
            &mut builder,
            None,
            CognitiveRuntime::Absent,
            None,
            false,
            None,
            false,
            None,
            enabled.then(|| owner.host()),
            |_| Some(HeptaMemoryThreadConfig::conservative_read_only_proposal()),
        );
        let registry = builder.build();
        assert_eq!(registry.ephemeral_model_input_contributors().len(), 1);
        assert_eq!(
            registry.turn_lifecycle_contributors().len(),
            usize::from(enabled)
        );
        assert_eq!(registry.thread_lifecycle_contributors().len(), 1);
        assert_eq!(registry.turn_input_contributors().len(), 1);
        assert!(registry.model_provider_policy_contributors().is_empty());
    }
}
