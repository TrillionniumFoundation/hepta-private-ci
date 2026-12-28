//! Qualification-only Memory content and token claim. This is not a Context
//! admission/profile producer; actual provider governance is never replaced.

use std::sync::Arc;
use std::sync::Mutex;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_evidence::StoredProviderIntent;
use futures::future::BoxFuture;
use pretty_assertions::assert_eq;
use sha2::Digest as _;
use sha2::Sha256;
use tokio::sync::Semaphore;

pub(super) const MARKER: &str = "objective-app-server-evidence: \"猫\" & <untrusted>";

pub(super) struct Source {
    pub(super) evidence: Arc<HeptaEvidenceStore>,
    pub(super) scopes: Mutex<Vec<(String, String)>>,
    pub(super) binding: Mutex<Option<EphemeralModelInputFinalUseBinding>>,
    pub(super) body: Mutex<Option<Vec<u8>>>,
    pub(super) terminal: Mutex<Option<EncodedRequestTerminal>>,
    pub(super) guard_entered: Semaphore,
    pub(super) guard_release: Semaphore,
    pub(super) body_entered: Semaphore,
    pub(super) body_release: Semaphore,
}

impl std::fmt::Debug for Source {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("QualificationObjectiveSource")
            .finish_non_exhaustive()
    }
}

impl Source {
    pub(super) fn new(evidence: Arc<HeptaEvidenceStore>, pause_guard: bool) -> Arc<Self> {
        Arc::new(Self {
            evidence,
            scopes: Mutex::new(Vec::new()),
            binding: Mutex::new(None),
            body: Mutex::new(None),
            terminal: Mutex::new(None),
            guard_entered: Semaphore::new(0),
            guard_release: Semaphore::new(usize::from(!pause_guard)),
            body_entered: Semaphore::new(0),
            body_release: Semaphore::new(1),
        })
    }
}

pub(super) struct Factory(pub(super) Arc<Source>);

impl ObjectiveMemoryInputSourceFactoryV1 for Factory {
    fn source_for_turn(
        &self,
        thread: &str,
        turn: &str,
    ) -> Result<Arc<dyn EphemeralModelInputContributor>, ModelProviderPolicyError> {
        self.0
            .scopes
            .lock()
            .expect("real Core scopes")
            .push((thread.to_owned(), turn.to_owned()));
        Ok(Arc::new(Input {
            source: self.0.clone(),
            thread: thread.to_owned(),
            turn: turn.to_owned(),
        }))
    }
}

struct Input {
    source: Arc<Source>,
    thread: String,
    turn: String,
}

impl EphemeralModelInputContributor for Input {
    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        let result = (|| {
            assert_eq!(
                (input.thread_id, input.turn_id),
                (self.thread.as_str(), self.turn.as_str())
            );
            let proposal = EphemeralModelInputProposal::new(
                EphemeralModelInputSource::parse(EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE)?,
                input.attempt_id,
                input.base_logical_request_sha256.clone(),
                input.thread_id,
                input.turn_id,
                digest(b"qualified-app-server-source"),
                digest(MARKER.as_bytes()),
                MARKER,
                u32::try_from(MARKER.len()).expect("bounded fixture claim"),
            )?
            .with_final_use_guard(Box::new(Guard(self.source.clone())))
            .with_encoded_body_observer(self.source.clone());
            Ok(Some(proposal))
        })();
        Box::pin(std::future::ready(result))
    }
}

struct Guard(Arc<Source>);

impl EphemeralModelInputFinalUseGuard for Guard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Err(ModelProviderPolicyError::new(
            "qualification_actual_binding_required",
            "actual finalized Core invocation is required",
        ))))
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            let snapshot = self
                .0
                .evidence
                .read_provider_turn_snapshot(&binding.thread_id, &binding.turn_id, 4)
                .await
                .map_err(|error| {
                    ModelProviderPolicyError::new(
                        "qualification_original_governance_read_failed",
                        error.to_string(),
                    )
                })?;
            assert_eq!(
                snapshot.attempts.len(),
                1,
                "original enforcing installer persisted intent before final guard"
            );
            let original = &snapshot.attempts[0];
            assert_original_governance_identity(&original.intent, &binding);
            assert!(original.receipt.is_none());
            assert!(
                self.0
                    .binding
                    .lock()
                    .expect("one finalized attempt")
                    .replace(binding)
                    .is_none()
            );
            self.0.guard_entered.add_permits(1);
            self.0
                .guard_release
                .acquire()
                .await
                .expect("test guard release")
                .forget();
            Ok(())
        })
    }
}

impl EncodedRequestBodyObserver for Source {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            assert!(self.binding.lock().expect("actual binding").is_some());
            assert!(
                self.body
                    .lock()
                    .expect("one complete body")
                    .replace(body.to_vec())
                    .is_none()
            );
            self.body_entered.add_permits(1);
            self.body_release
                .acquire()
                .await
                .expect("test body release")
                .forget();
            Ok(())
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            let binding = self
                .binding
                .lock()
                .expect("actual binding")
                .clone()
                .expect("finalized actual attempt");
            let snapshot = self
                .evidence
                .read_provider_turn_snapshot(&binding.thread_id, &binding.turn_id, 4)
                .await
                .map_err(|error| error.to_string())?;
            assert_eq!(snapshot.attempts.len(), 1);
            let original = &snapshot.attempts[0];
            assert_original_governance_identity(&original.intent, &binding);
            let receipt = original
                .receipt
                .as_ref()
                .expect("original governance observed actual terminal first");
            receipt
                .receipt
                .validate()
                .expect("valid original governance receipt");
            assert_eq!(&receipt.receipt.intent, &original.intent.intent);
            assert!(
                self.terminal
                    .lock()
                    .expect("one actual terminal")
                    .replace(terminal)
                    .is_none()
            );
            Ok(())
        })
    }
}

fn assert_original_governance_identity(
    stored: &StoredProviderIntent,
    binding: &EphemeralModelInputFinalUseBinding,
) {
    let intent = &stored.intent;
    intent.validate().expect("valid original governance intent");
    // Core retains opaque host IDs. Governance persists their digests and
    // derives its own request and attempt IDs from the complete binding.
    assert_eq!(
        intent.attempt_nonce_sha256.as_str(),
        digest(binding.attempt_id.as_bytes()).as_str()
    );
    assert_eq!(
        intent.binding.host_request_binding_id_sha256.as_str(),
        digest(binding.request_binding_id.as_bytes()).as_str()
    );
    assert_eq!(
        (&intent.binding.thread_id, &intent.binding.turn_id),
        (&binding.thread_id, &binding.turn_id)
    );
}

fn digest(bytes: &[u8]) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(format!("{:x}", Sha256::digest(bytes)))
        .expect("qualification digest")
}
