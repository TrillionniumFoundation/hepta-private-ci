use std::future::Future;
use std::path::Path;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;
use codex_extension_api::ObjectiveMemoryInputHostV1;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum Fault {
    None,
    Inactive,
    Abstain,
    WrongSource,
    NoGuard,
    NoObserver,
    DuringContribution,
    DuringGuard,
    DuringBody,
}

pub(super) struct Probe {
    pub(super) fault: Fault,
    pub(super) owner: Weak<ObjectiveMemoryInputOwnerV1>,
    pub(super) contributions: AtomicUsize,
    pub(super) guards: AtomicUsize,
    pub(super) bodies: Mutex<Vec<Vec<u8>>>,
    pub(super) terminals: Mutex<Vec<EncodedRequestTerminal>>,
    pub(super) bindings: Mutex<Vec<EphemeralModelInputFinalUseBinding>>,
}

impl std::fmt::Debug for Probe {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.debug_struct("Probe").finish_non_exhaustive()
    }
}

impl Probe {
    fn withdraw(&self) {
        self.owner
            .upgrade()
            .expect("original route owner")
            .withdraw("thread", "turn")
            .expect("withdraw exact fixture scope");
    }
}

pub(super) struct Source(pub(super) Arc<Probe>);

impl EphemeralModelInputContributor for Source {
    fn is_active(&self, _thread: &ExtensionData, _turn: &ExtensionData) -> bool {
        self.0.fault != Fault::Inactive
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            self.0.contributions.fetch_add(1, Ordering::SeqCst);
            tokio::task::yield_now().await;
            if self.0.fault == Fault::DuringContribution {
                self.0.withdraw();
            }
            if self.0.fault == Fault::Abstain {
                return Ok(None);
            }
            let source = if self.0.fault == Fault::WrongSource {
                "different_source"
            } else {
                EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE
            };
            let mut proposal = EphemeralModelInputProposal::new(
                EphemeralModelInputSource::parse(source)?,
                input.attempt_id,
                input.base_logical_request_sha256.clone(),
                input.thread_id,
                input.turn_id,
                digest(),
                digest(),
                "fixture quoted reference",
                24,
            )?;
            if self.0.fault != Fault::NoGuard {
                proposal = proposal.with_final_use_guard(Box::new(Guard(self.0.clone())));
            }
            if self.0.fault != Fault::NoObserver {
                proposal = proposal.with_encoded_body_observer(self.0.clone());
            }
            Ok(Some(proposal))
        })
    }
}

struct Guard(Arc<Probe>);

impl EphemeralModelInputFinalUseGuard for Guard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.0.guards.fetch_add(1, Ordering::SeqCst);
            tokio::task::yield_now().await;
            if self.0.fault == Fault::DuringGuard {
                self.0.withdraw();
            }
            Ok(())
        })
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        self.0
            .bindings
            .lock()
            .expect("final bindings")
            .push(binding);
        self.revalidate()
    }
}

impl EncodedRequestBodyObserver for Probe {
    fn observe_encoded_body<'a>(
        &'a self,
        body: &'a [u8],
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        Box::pin(async move {
            self.bodies
                .lock()
                .expect("actual bodies")
                .push(body.to_vec());
            tokio::task::yield_now().await;
            if self.fault == Fault::DuringBody {
                self.withdraw();
            }
            Ok(())
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        self.terminals
            .lock()
            .expect("same attempt terminal")
            .push(terminal);
        Box::pin(std::future::ready(Ok(())))
    }
}

pub(super) struct Fixture {
    pub(super) owner: Option<Arc<ObjectiveMemoryInputOwnerV1>>,
    pub(super) host: ObjectiveMemoryInputHostV1,
    pub(super) source: Arc<Source>,
    pub(super) probe: Arc<Probe>,
    pub(super) session: ExtensionData,
    pub(super) thread: ExtensionData,
    pub(super) turn: ExtensionData,
    digest: ModelProviderSha256Digest,
}

impl Fixture {
    pub(super) fn new(fault: Fault, capacity: usize) -> Self {
        let owner = Arc::new(ObjectiveMemoryInputOwnerV1::new(capacity).expect("bounded owner"));
        let host = owner.host();
        let probe = Arc::new(Probe {
            fault,
            owner: Arc::downgrade(&owner),
            contributions: AtomicUsize::new(0),
            guards: AtomicUsize::new(0),
            bodies: Mutex::new(Vec::new()),
            terminals: Mutex::new(Vec::new()),
            bindings: Mutex::new(Vec::new()),
        });
        let source = Arc::new(Source(probe.clone()));
        owner
            .stage("thread", "turn", source.clone())
            .expect("stage before actual turn");
        Self {
            owner: Some(owner),
            host,
            source,
            probe,
            session: ExtensionData::new("session"),
            thread: ExtensionData::new("thread"),
            turn: ExtensionData::new("turn"),
            digest: digest(),
        }
    }

    pub(super) fn owner(&self) -> &ObjectiveMemoryInputOwnerV1 {
        self.owner.as_deref().expect("owner still live")
    }

    pub(super) fn input(&self) -> EphemeralModelInputContext<'_> {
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

    pub(super) fn binding(&self) -> EphemeralModelInputFinalUseBinding {
        EphemeralModelInputFinalUseBinding {
            attempt_id: "attempt".to_owned(),
            request_binding_id: "binding".to_owned(),
            thread_id: "thread".to_owned(),
            turn_id: "turn".to_owned(),
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "qualification".to_owned(),
            provider_config_sha256: digest(),
            model: "qualification-model".to_owned(),
            transport: ModelProviderTransport::Http,
            logical_request_sha256: digest(),
            wire_semantic_sha256: digest(),
            ephemeral_input_sha256: Some(digest()),
            ephemeral_input_witness_sha256: Some(digest()),
            previous_response_id_sha256: None,
            generate: true,
        }
    }
}

fn digest() -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse("a".repeat(/*n*/ 64)).expect("fixture digest")
}
