use std::sync::Arc;
use std::sync::Mutex;

use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::ExtensionFuture;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;
use codex_extension_api::TurnLifecycleContributor;
use codex_extension_api::TurnStartInput;
use codex_protocol::turn_input::TurnInput;
use codex_protocol::turn_input::TurnInputRequest;
use codex_protocol::user_input::UserInput;
use core_test_support::test_codex::TestCodex;
use tokio::sync::Semaphore;
use wiremock::MockServer;

use super::super::Config;
use super::super::ExtensionRegistryBuilder;
use super::super::ObservedInput;
use super::super::ProviderPolicyState;
use super::super::TestDecision;
use super::super::start_mock_server;
use super::super::test_codex;
use super::super::test_provider_policy;

pub(super) struct Factory {
    source: Arc<ObservedInput>,
    pub(super) scopes: Mutex<Vec<(String, String)>>,
}

impl ObjectiveMemoryInputSourceFactoryV1 for Factory {
    fn source_for_turn(
        &self,
        thread: &str,
        turn: &str,
    ) -> Result<Arc<dyn EphemeralModelInputContributor>, ModelProviderPolicyError> {
        self.scopes
            .lock()
            .expect("Core-allocated scopes")
            .push((thread.to_owned(), turn.to_owned()));
        Ok(self.source.clone())
    }
}

pub(super) struct StartGate {
    pub(super) entered: Semaphore,
    pub(super) release: Semaphore,
}

impl StartGate {
    pub(super) fn new() -> Arc<Self> {
        Arc::new(Self {
            entered: Semaphore::new(0),
            release: Semaphore::new(0),
        })
    }
}

impl TurnLifecycleContributor for StartGate {
    fn on_turn_start<'a>(&'a self, _input: TurnStartInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            self.entered.add_permits(1);
            self.release
                .acquire()
                .await
                .expect("qualification lifecycle release")
                .forget();
        })
    }
}

pub(super) struct Harness {
    pub(super) server: MockServer,
    pub(super) test: TestCodex,
    pub(super) policy: Arc<ProviderPolicyState>,
    pub(super) source: Arc<ObservedInput>,
    pub(super) owner: Arc<ObjectiveMemoryInputOwnerV1>,
    pub(super) factory: Arc<Factory>,
}

impl Harness {
    pub(super) async fn new(gate: Option<Arc<StartGate>>, capacity: usize) -> anyhow::Result<Self> {
        let server = start_mock_server().await;
        let policy = ProviderPolicyState::new(/*active*/ true, TestDecision::Allow);
        let source = ObservedInput::new(policy.clone(), /*reject_body*/ false);
        let owner =
            Arc::new(ObjectiveMemoryInputOwnerV1::new(capacity).expect("bounded original owner"));
        let factory = Arc::new(Factory {
            source: source.clone(),
            scopes: Mutex::new(Vec::new()),
        });
        let mut registry = ExtensionRegistryBuilder::<Config>::new();
        registry.model_provider_policy_contributor(test_provider_policy(policy.clone()));
        registry.ephemeral_model_input_contributor(Arc::new(owner.host()));
        registry.turn_lifecycle_contributor(Arc::new(owner.host()));
        if let Some(gate) = gate {
            registry.turn_lifecycle_contributor(gate);
        }
        let test = test_codex()
            .with_config(|config| {
                config.model_provider.supports_websockets = true;
                config.model_provider.request_max_retries = Some(0);
                config.model_provider.stream_max_retries = Some(0);
            })
            .with_extensions(Arc::new(registry.build()))
            .build_with_auto_env(&server)
            .await?;
        Ok(Self {
            server,
            test,
            policy,
            source,
            owner,
            factory,
        })
    }
}

pub(super) fn request(client_id: &str, text: &str) -> TurnInputRequest {
    TurnInputRequest::new(TurnInput::UserInput {
        content: vec![UserInput::Text {
            text: text.to_owned(),
            text_elements: Vec::new(),
        }],
        client_id: Some(client_id.to_owned()),
    })
}
