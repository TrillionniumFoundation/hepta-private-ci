//! Qualification-only preparation lifecycle around the original source owners.
//! This does not run or qualify a production generation tokenizer process.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::ProviderRequestProofErrorV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdMemoryPhysicalAdaptersV1;
use crate::AgentdMemoryPhysicalMaterialsV1;
use crate::AgentdMemoryRankPredictionsV1;
use crate::AgentdOwnedMemoryCandidatesV1;

use super::super::physical_fixture::Adapters;
use super::now_ms;

pub(super) struct PreparationState {
    pub(super) calls: AtomicUsize,
    pub(super) ready_checks: AtomicUsize,
    pub(super) prepared_counts: AtomicUsize,
    pub(super) live: AtomicBool,
    pub(super) fail: AtomicBool,
    pub(super) wrong_attempt: AtomicBool,
    pub(super) finished_unix_ms: AtomicU64,
    pub(super) hang: AtomicBool,
    pub(super) entered: tokio::sync::Notify,
    pub(super) cancelled: Mutex<Option<Arc<AtomicBool>>>,
    pub(super) after_preparation: Mutex<Option<Box<dyn FnOnce() + Send>>>,
}

struct PreparedIdentity {
    attempt_id: String,
    configuration: HostedModelConfigurationObservationV1,
}

pub(super) struct WarmAdapter {
    pub(super) inner: Arc<Adapters>,
    pub(super) state: Arc<PreparationState>,
    delay: Duration,
    bound: Option<PreparedIdentity>,
}

impl WarmAdapter {
    pub(super) fn template(delay: Duration) -> Arc<Self> {
        Arc::new(Self {
            inner: Arc::new(Adapters::new()),
            state: Arc::new(PreparationState {
                calls: AtomicUsize::new(0),
                ready_checks: AtomicUsize::new(0),
                prepared_counts: AtomicUsize::new(0),
                live: AtomicBool::new(true),
                fail: AtomicBool::new(false),
                wrong_attempt: AtomicBool::new(false),
                finished_unix_ms: AtomicU64::new(0),
                hang: AtomicBool::new(false),
                entered: tokio::sync::Notify::new(),
                cancelled: Mutex::new(None),
                after_preparation: Mutex::new(None),
            }),
            delay,
            bound: None,
        })
    }

    fn require_prepared(&self) -> Result<&PreparedIdentity, AgentdError> {
        if !self.state.live.load(Ordering::SeqCst) {
            return Err(AgentdError::Invalid(
                "qualification prepared owner expired".to_owned(),
            ));
        }
        self.bound
            .as_ref()
            .ok_or_else(|| AgentdError::Invalid("unprepared template cannot tokenize".to_owned()))
    }
}

impl AgentdMemoryPhysicalAdaptersV1 for WarmAdapter {
    fn prepare_for_physical_attempt(
        self: Arc<Self>,
        request: &EphemeralModelInputContext<'_>,
        original_deadline: std::time::Instant,
        cancelled: Arc<AtomicBool>,
    ) -> ModelProviderPolicyFuture<'static, Arc<Self>> {
        let attempt_id = request.attempt_id.to_owned();
        let configuration = request
            .turn_store
            .get::<HostedModelConfigurationObservationV1>()
            .expect("actual fixture host observation")
            .as_ref()
            .clone();
        Box::pin(async move {
            self.state.calls.fetch_add(1, Ordering::SeqCst);
            assert!(original_deadline > std::time::Instant::now());
            *self
                .state
                .cancelled
                .lock()
                .expect("actual preparation cancellation") = Some(Arc::clone(&cancelled));
            self.state.entered.notify_one();
            if self.state.hang.load(Ordering::SeqCst) {
                std::future::pending::<()>().await;
            }
            tokio::time::sleep(self.delay).await;
            if cancelled.load(Ordering::SeqCst) || std::time::Instant::now() >= original_deadline {
                return Err(ModelProviderPolicyError::new(
                    "qualification_preparation_cancelled",
                    "original preparation bounds expired",
                ));
            }
            if let Some(callback) = self
                .state
                .after_preparation
                .lock()
                .expect("fixture preparation callback")
                .take()
            {
                callback();
            }
            if self.state.fail.load(Ordering::SeqCst) {
                return Err(ModelProviderPolicyError::new(
                    "qualification_preparation_failed",
                    "explicit preparation failure",
                ));
            }
            self.state
                .finished_unix_ms
                .store(now_ms().expect("actual clock"), Ordering::SeqCst);
            let attempt_id = if self.state.wrong_attempt.load(Ordering::SeqCst) {
                "qualification.other-attempt".to_owned()
            } else {
                attempt_id
            };
            Ok(Arc::new(Self {
                inner: Arc::clone(&self.inner),
                state: Arc::clone(&self.state),
                delay: self.delay,
                bound: Some(PreparedIdentity {
                    attempt_id,
                    configuration,
                }),
            }))
        })
    }

    fn require_ready_for_physical_attempt(
        &self,
        attempt_id: &str,
        configuration: &HostedModelConfigurationObservationV1,
    ) -> Result<(), AgentdError> {
        self.state.ready_checks.fetch_add(1, Ordering::SeqCst);
        let prepared = self.require_prepared()?;
        if prepared.attempt_id != attempt_id {
            return Err(AgentdError::Invalid(
                "qualification prepared attempt differs".to_owned(),
            ));
        }
        prepared
            .configuration
            .require_same_observation(configuration)
            .map_err(|error| AgentdError::Invalid(error.detail().to_owned()))
    }

    fn compilation_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        input: &EphemeralModelInputContext<'_>,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        let configuration = input
            .turn_store
            .get::<HostedModelConfigurationObservationV1>()
            .expect("actual fixture host observation");
        self.require_ready_for_physical_attempt(input.attempt_id, &configuration)?;
        self.inner.compilation_materials(memory, predictions, input)
    }

    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        self.require_prepared()?;
        self.inner.current_admission_successor(predecessor)
    }
}

impl ContextAdmissionVerifierV2 for WarmAdapter {
    fn verifier_digest(&self) -> Digest32 {
        self.inner.verifier_digest()
    }
    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        self.inner.verify_record(record)
    }
    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        self.inner.verify_snapshot(snapshot)
    }
}

impl ExactTokenizerV2 for WarmAdapter {
    fn tokenizer_digest(&self) -> Digest32 {
        self.inner.tokenizer_digest()
    }
    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        self.require_prepared()
            .map_err(|error| ContextCompilerV2Error::TokenizerMismatch(error.to_string()))?;
        self.state.prepared_counts.fetch_add(1, Ordering::SeqCst);
        self.inner.count_tokens(bytes)
    }
}

impl ExactProviderRequestTokenizerV2 for WarmAdapter {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        self.require_prepared()
            .map_err(|_| ProviderRequestProofErrorV2::FinalRequestMismatch)?;
        self.inner.identity()
    }
    fn count_final_request_tokens(&self, bytes: &[u8]) -> Result<u64, ProviderRequestProofErrorV2> {
        self.require_prepared()
            .map_err(|_| ProviderRequestProofErrorV2::FinalRequestMismatch)?;
        self.state.prepared_counts.fetch_add(1, Ordering::SeqCst);
        self.inner.count_final_request_tokens(bytes)
    }
}
