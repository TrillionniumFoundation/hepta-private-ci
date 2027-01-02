//! Preserve the original ContextAttached owner through the actual provider
//! boundary. The process-local projection is never durable effect deduplication.

use std::fmt;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;
use codex_hepta_learning_ledger::RunStartRecordV1;

use super::invalid;
use super::model_error;
use crate::AgentdError;
use crate::PreparedAgentdIntelligenceRunV1;
use crate::RunPhase;
use crate::RunReceipt;
use crate::state::AgentdState;
use crate::state::run_error;

#[path = "objective_memory_dispatch_body.rs"]
mod body;

type ObserverFuture<'a> = Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>>;

pub(super) struct CanonicalUse {
    owner: Weak<AgentdState>,
    record: RunStartRecordV1,
    prepared: PreparedAgentdIntelligenceRunV1,
    prompt: crate::prompt_runtime::PromptContextObservation,
    expected: Mutex<RunReceipt>,
    deadline: tokio::time::Instant,
    live: Arc<AtomicBool>,
    original_policy: Option<crate::prompt_runtime::OriginalCanonicalPolicyAcknowledgement>,
}

impl CanonicalUse {
    pub(super) fn new(
        owner: Weak<AgentdState>,
        record: RunStartRecordV1,
        prepared: PreparedAgentdIntelligenceRunV1,
        expected: RunReceipt,
        deadline: tokio::time::Instant,
        live: Arc<AtomicBool>,
        original_policy: Option<crate::prompt_runtime::OriginalCanonicalPolicyAcknowledgement>,
    ) -> Result<Self, AgentdError> {
        let snapshot = prepared.run_snapshot();
        let attachment = prepared.context_attachment();
        if prepared.original_context_binding().is_none()
            || expected.idempotent
            || expected.phase != RunPhase::ContextAttached
            || expected.run_id != snapshot.run_id
            || snapshot.run_id != record.snapshot.run_id.as_str()
            || snapshot.objective_digest != record.snapshot.objective_digest.to_string()
            || snapshot.authority_epoch != record.snapshot.authority_epoch
            || snapshot.generation != record.snapshot.generation
            || snapshot.fence_digest != record.snapshot.fence_digest.to_string()
            || expected.authority_epoch != snapshot.authority_epoch
            || expected.generation != snapshot.generation
            || expected.fence_digest != snapshot.fence_digest
            || expected.deadline_ms != snapshot.deadline_ms
            || expected.context_digest.as_ref() != Some(&attachment.context_digest)
            || expected.compilation_receipt_digest.as_ref()
                != Some(&attachment.compilation_receipt_digest)
            || expected.terminal_observed
            || expected.cancel_reason.is_some()
            || expected.cancel_ack_deadline_ms.is_some()
        {
            return Err(invalid(
                "final canonical admission and original ContextAttached owner differ",
            ));
        }
        let prompt = prepared.original_prompt_observation()?;
        prompt.memory_turn_input().map_err(invalid)?;
        let result = Self {
            owner,
            record,
            prepared,
            prompt,
            expected: Mutex::new(expected),
            deadline,
            live,
            original_policy,
        };
        result.require_current()?;
        Ok(result)
    }

    fn current_owner(&self) -> Result<Arc<AgentdState>, AgentdError> {
        let (_, preparation_deadline) = self
            .prepared
            .original_context_binding()
            .ok_or_else(|| invalid("original canonical Context binding changed"))?;
        self.prepared
            .require_run_start(&self.record)
            .map_err(|error| {
                invalid(&format!("original canonical RunStart provenance: {error}"))
            })?;
        if !self.live.load(Ordering::SeqCst) || tokio::time::Instant::now() >= self.deadline {
            return Err(invalid(
                "original canonical caller was withdrawn, changed or expired",
            ));
        }
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| invalid("original canonical Agentd retired"))?;
        self.prompt.revalidate().map_err(invalid)?;
        let now = owner.require_current_run_start(&self.record)?;
        if now >= preparation_deadline {
            return Err(invalid("original canonical preparation deadline elapsed"));
        }
        Ok(owner)
    }

    pub(super) fn require_current(&self) -> Result<(), AgentdError> {
        let owner = self.current_owner()?;
        let expected = self
            .expected
            .lock()
            .map_err(|_| invalid("canonical use observation poisoned"))?;
        let runs = owner
            .runs
            .lock()
            .map_err(|_| invalid("original run coordinator poisoned"))?;
        let actual = runs
            .run(&expected.run_id)
            .ok_or_else(|| invalid("original canonical run retired"))?;
        if actual != *expected
            || !matches!(
                actual.phase,
                RunPhase::ContextAttached | RunPhase::Dispatched
            )
        {
            return Err(invalid(
                "original canonical run was cancelled, replaced or advanced",
            ));
        }
        Ok(())
    }

    /// Called synchronously after the inner complete-byte proof. The original
    /// runs lock linearizes exact current revision/cancellation/deadline and
    /// entry into the physical dispatch boundary. It does not prove HTTP sent.
    fn enter_transport_boundary(&self) -> Result<(), AgentdError> {
        let owner = self.current_owner()?;
        let mut expected = self
            .expected
            .lock()
            .map_err(|_| invalid("canonical use observation poisoned"))?;
        let mut runs = owner
            .runs
            .lock()
            .map_err(|_| invalid("original run coordinator poisoned"))?;
        let actual = runs
            .run(&expected.run_id)
            .ok_or_else(|| invalid("original canonical run retired"))?;
        if actual != *expected
            || !matches!(
                actual.phase,
                RunPhase::ContextAttached | RunPhase::Dispatched
            )
        {
            return Err(invalid(
                "canonical final ContextAttached/dispatch observation changed",
            ));
        }
        let now = crate::authbus_ingress::now_ms()?;
        if !self.live.load(Ordering::SeqCst)
            || tokio::time::Instant::now() >= self.deadline
            || now >= actual.deadline_ms
        {
            return Err(invalid(
                "canonical final dispatch boundary expired or was withdrawn",
            ));
        }
        if actual.phase == RunPhase::ContextAttached {
            *expected = runs
                .mark_dispatched(now, &actual.run_id, actual.revision)
                .map_err(run_error)?;
        }
        Ok(())
    }

    fn observe_unknown_transport_terminal(&self) -> Result<(), AgentdError> {
        // Historical actual terminal evidence remains admissible after expiry,
        // cancellation or shutdown. Do not apply a new live-use check here.
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| invalid("original run owner unavailable for terminal projection"))?;
        let mut expected = self
            .expected
            .lock()
            .map_err(|_| invalid("canonical use observation poisoned"))?;
        let mut runs = owner
            .runs
            .lock()
            .map_err(|_| invalid("original run coordinator poisoned"))?;
        let actual = runs
            .run(&expected.run_id)
            .ok_or_else(|| invalid("original dispatched run is unavailable"))?;
        if actual.run_id != expected.run_id
            || actual.authority_epoch != expected.authority_epoch
            || actual.generation != expected.generation
            || actual.fence_digest != expected.fence_digest
            || actual.deadline_ms != expected.deadline_ms
            || actual.context_digest != expected.context_digest
            || actual.compilation_receipt_digest != expected.compilation_receipt_digest
            || !matches!(
                actual.phase,
                RunPhase::Dispatched | RunPhase::Cancelling | RunPhase::Indeterminate
            )
        {
            return Err(invalid(
                "actual transport terminal does not match its original unresolved run",
            ));
        }
        runs.observe_terminal(
            &actual.run_id,
            actual.revision,
            RunPhase::Indeterminate,
            /*terminal_observed*/ false,
        )
        .map_err(run_error)?;
        *expected = runs.run(&actual.run_id).ok_or_else(|| {
            invalid("original run projection disappeared after terminal observation")
        })?;
        Ok(())
    }
}

pub(super) struct CanonicalSourceFactory {
    current: Arc<CanonicalUse>,
    source: Arc<dyn ObjectiveMemoryInputSourceFactoryV1>,
}

impl CanonicalSourceFactory {
    pub(super) fn new(
        current: Arc<CanonicalUse>,
        source: Arc<dyn ObjectiveMemoryInputSourceFactoryV1>,
    ) -> Self {
        Self { current, source }
    }
}

impl ObjectiveMemoryInputSourceFactoryV1 for CanonicalSourceFactory {
    fn source_for_turn(
        &self,
        thread: &str,
        turn: &str,
    ) -> Result<Arc<dyn EphemeralModelInputContributor>, ModelProviderPolicyError> {
        self.current.require_current().map_err(model_error)?;
        let source = self.source.source_for_turn(thread, turn)?;
        let attached = self
            .current
            .expected
            .lock()
            .map_err(|_| model_error(invalid("canonical use observation poisoned")))?
            .clone();
        let stage = self
            .current
            .prompt
            .stage_memory_turn(
                &self.current.prepared,
                &attached,
                thread,
                turn,
                self.current.original_policy.as_ref(),
            )
            .map_err(|error| model_error(invalid(error)))?;
        self.current.require_current().map_err(model_error)?;
        Ok(Arc::new(CanonicalSource {
            current: self.current.clone(),
            source,
            thread: thread.to_owned(),
            turn: turn.to_owned(),
            _stage: stage,
        }))
    }
}

struct CanonicalSource {
    current: Arc<CanonicalUse>,
    source: Arc<dyn EphemeralModelInputContributor>,
    thread: String,
    turn: String,
    _stage: Arc<dyn Send + Sync>,
}

impl EphemeralModelInputContributor for CanonicalSource {
    fn is_active(&self, thread: &ExtensionData, turn: &ExtensionData) -> bool {
        // Once staged this remains a required contributor. A failed currentness
        // check must reject contribute, not select ordinary fallback content.
        self.source.is_active(thread, turn)
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            self.current.require_current().map_err(model_error)?;
            if input.thread_id != self.thread || input.turn_id != self.turn {
                return Err(model_error(invalid(
                    "canonical source received another Core scope",
                )));
            }
            self.current
                .prompt
                .require_provider(input.provider_id, input.model)
                .map_err(|error| model_error(invalid(error)))?;
            let attempt = Arc::new(Attempt {
                id: input.attempt_id.to_owned(),
                thread: self.thread.clone(),
                turn: self.turn.clone(),
                binding: Mutex::new(None),
                encoded: AtomicBool::new(false),
            });
            let proposal =
                tokio::time::timeout_at(self.current.deadline, self.source.contribute(input))
                    .await
                    .map_err(|_| {
                        model_error(invalid(
                            "physical contribution exceeded the original canonical deadline",
                        ))
                    })??
                    .ok_or_else(|| {
                        model_error(invalid(
                            "required original Memory source returned no contribution",
                        ))
                    })?;
            self.current.require_current().map_err(model_error)?;
            let guard_attempt = attempt.clone();
            proposal
                .map_required_attempt_gates(
                    |guard| {
                        Box::new(CanonicalGuard {
                            current: self.current.clone(),
                            attempt: guard_attempt,
                            guard,
                        })
                    },
                    |observer| {
                        Arc::new(CanonicalObserver {
                            current: self.current.clone(),
                            attempt,
                            observer,
                        })
                    },
                )
                .map(Some)
        })
    }
}

struct Attempt {
    id: String,
    thread: String,
    turn: String,
    binding: Mutex<Option<EphemeralModelInputFinalUseBinding>>,
    encoded: AtomicBool,
}

struct CanonicalGuard {
    current: Arc<CanonicalUse>,
    attempt: Arc<Attempt>,
    guard: Box<dyn EphemeralModelInputFinalUseGuard>,
}

impl EphemeralModelInputFinalUseGuard for CanonicalGuard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Err(model_error(invalid(
            "canonical dispatch requires the actual finalized provider binding",
        )))))
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.current.require_current().map_err(model_error)?;
            if binding.attempt_id != self.attempt.id
                || binding.thread_id != self.attempt.thread
                || binding.turn_id != self.attempt.turn
            {
                return Err(model_error(invalid(
                    "canonical final guard received another physical attempt",
                )));
            }
            self.current
                .prompt
                .require_runtime_dispatch(&binding)
                .map_err(|error| model_error(invalid(error)))?;
            tokio::time::timeout_at(
                self.current.deadline,
                self.guard.revalidate_for_provider_attempt(binding.clone()),
            )
            .await
            .map_err(|_| {
                model_error(invalid(
                    "physical final guard exceeded the original canonical deadline",
                ))
            })??;
            self.current.require_current().map_err(model_error)?;
            self.current
                .prompt
                .require_runtime_dispatch(&binding)
                .map_err(|error| model_error(invalid(error)))?;
            let mut slot = self
                .attempt
                .binding
                .lock()
                .map_err(|_| model_error(invalid("canonical attempt binding poisoned")))?;
            if slot.is_some() {
                return Err(model_error(invalid(
                    "canonical physical attempt already bound",
                )));
            }
            *slot = Some(binding);
            Ok(())
        })
    }
}

struct CanonicalObserver {
    current: Arc<CanonicalUse>,
    attempt: Arc<Attempt>,
    observer: Arc<dyn EncodedRequestBodyObserver>,
}

impl fmt::Debug for CanonicalObserver {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("CanonicalObjectiveMemoryObserver")
            .finish_non_exhaustive()
    }
}

impl EncodedRequestBodyObserver for CanonicalObserver {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> ObserverFuture<'a> {
        Box::pin(async move {
            self.current
                .require_current()
                .map_err(|error| error.to_string())?;
            let binding = self
                .attempt
                .binding
                .lock()
                .map_err(|_| "canonical attempt binding poisoned".to_owned())?
                .clone()
                .ok_or_else(|| {
                    "canonical physical attempt has no original finalized binding".to_owned()
                })?;
            body::require_original_request(&self.current.prompt, &binding, body)
                .map_err(|error| error.to_string())?;
            tokio::time::timeout_at(
                self.current.deadline,
                self.observer.observe_encoded_body(body),
            )
            .await
            .map_err(|_| "full byte proof exceeded the original canonical deadline".to_owned())??;
            self.current
                .prompt
                .require_runtime_dispatch(&binding)
                .map_err(|error| error.to_string())?;
            // The actual Memory owner has now proved these complete bytes and
            // refreshed its original sources. No await follows this transition.
            self.current
                .enter_transport_boundary()
                .map_err(|error| error.to_string())?;
            self.attempt.encoded.store(true, Ordering::SeqCst);
            Ok(())
        })
    }

    fn observe_terminal<'a>(&'a self, terminal: EncodedRequestTerminal) -> ObserverFuture<'a> {
        Box::pin(async move {
            let unknown = matches!(
                terminal,
                EncodedRequestTerminal::Indeterminate { .. }
                    | EncodedRequestTerminal::Abandoned { .. }
            );
            let original = self.observer.observe_terminal(terminal).await;
            let projection =
                if original.is_ok() && unknown && self.attempt.encoded.load(Ordering::SeqCst) {
                    self.current
                        .observe_unknown_transport_terminal()
                        .map_err(|error| error.to_string())
                } else {
                    Ok(())
                };
            // Both domains see an actual terminal. A completed model response
            // is not Objective success; known outcomes leave the run unresolved
            // until its original evaluator/lifecycle owner supplies that fact.
            original.and(projection)
        })
    }
}
