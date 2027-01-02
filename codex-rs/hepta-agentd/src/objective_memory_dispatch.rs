//! First-publication caller from final canonical admission to the actual Core
//! queue. This owns no durable writer, provider permission or replay recovery.

use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_app_server::AppServerObjectiveTurnOwnerV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_extension_api::ObjectiveMemoryInputSourceFactoryV1;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_types::Digest32;
use codex_protocol::ThreadId;
use codex_protocol::turn_input::StartIfIdleSubmission;
use codex_protocol::turn_input::TurnInput;
use codex_protocol::turn_input::TurnInputRequest;
use codex_protocol::user_input::UserInput;

use super::AgentdState;
use crate::AgentdError;
use crate::AgentdInitialMemorySourceV1;
use crate::AgentdMemoryPhysicalAdaptersV1;
use crate::AgentdPublishedObjectiveInputV1;
use crate::intuition_policy_service::CanonicalIntuitionAdmissionV2;

#[path = "objective_memory_dispatch_use.rs"]
mod final_use;
use final_use::CanonicalSourceFactory;
use final_use::CanonicalUse;

#[path = "objective_memory_dispatch_generation.rs"]
mod generation;
pub use generation::AgentdCanonicalGenerationMemoryTurnConfigurationV1;

/// Explicit host-produced request material, not an authority or serialized
/// request API. A registered invocation producer must derive this from its real
/// request composition. No query, target, text or numerical utility is guessed.
#[derive(Clone, Eq, PartialEq)]
pub struct AgentdObjectiveMemoryTurnInputV1 {
    pub thread_id: ThreadId,
    pub user_text: String,
    pub memory_query: String,
    pub memory_limit: u16,
}

trait SourceBuilder: Send + Sync {
    fn build(
        &self,
        source: &AgentdInitialMemorySourceV1,
        cwd: PathBuf,
        input: &AgentdObjectiveMemoryTurnInputV1,
        prompt: crate::prompt_runtime::PromptContextObservation,
    ) -> Result<Arc<dyn ObjectiveMemoryInputSourceFactoryV1>, AgentdError>;
}

struct PhysicalBuilder<A>(Arc<A>);

impl<A: AgentdMemoryPhysicalAdaptersV1 + 'static> SourceBuilder for PhysicalBuilder<A> {
    fn build(
        &self,
        source: &AgentdInitialMemorySourceV1,
        cwd: PathBuf,
        input: &AgentdObjectiveMemoryTurnInputV1,
        prompt: crate::prompt_runtime::PromptContextObservation,
    ) -> Result<Arc<dyn ObjectiveMemoryInputSourceFactoryV1>, AgentdError> {
        source.physical_source_factory_for_canonical(
            cwd,
            input.memory_query.clone(),
            input.memory_limit,
            self.0.clone(),
            prompt,
        )
    }
}

/// Explicit composition of the same original Memory routing owner, actual App
/// Server route and independent physical-input producers. Both runtime owners
/// remain weak. This object cannot manufacture a loaded thread or a source.
pub struct AgentdObjectiveMemoryTurnRouteV1 {
    memory: Weak<ObjectiveMemoryInputOwnerV1>,
    host: Weak<AppServerObjectiveTurnOwnerV1>,
    source: Arc<dyn SourceBuilder>,
}

impl AgentdObjectiveMemoryTurnRouteV1 {
    pub fn new<A: AgentdMemoryPhysicalAdaptersV1 + 'static>(
        memory: &Arc<ObjectiveMemoryInputOwnerV1>,
        host: &Arc<AppServerObjectiveTurnOwnerV1>,
        adapters: Arc<A>,
    ) -> Result<Self, AgentdError> {
        if memory.host() != host.memory_input_host() {
            return Err(invalid(
                "canonical turn route has a different original Memory owner",
            ));
        }
        memory.host().require_available().map_err(policy_error)?;
        Ok(Self {
            memory: Arc::downgrade(memory),
            host: Arc::downgrade(host),
            source: Arc::new(PhysicalBuilder(adapters)),
        })
    }

    pub(crate) fn require_host(
        &self,
        actual: &Arc<AppServerObjectiveTurnOwnerV1>,
    ) -> Result<(), AgentdError> {
        let host = self
            .host
            .upgrade()
            .ok_or_else(|| invalid("original App Server route retired"))?;
        let memory = self
            .memory
            .upgrade()
            .ok_or_else(|| invalid("original Memory routing owner retired"))?;
        if !Arc::ptr_eq(&host, actual) || host.memory_input_host() != memory.host() {
            return Err(invalid(
                "canonical route differs from the installed actual runtime owner",
            ));
        }
        memory.host().require_available().map_err(policy_error)
    }
}

/// Actual ordered Core acknowledgement, never a delivery or task-success claim.
/// Existing App Server turn events and original SQLite provider evidence remain
/// the source of attempt outcomes; this in-process receipt is not a journal.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct MemoryTurnAdmission {
    pub(crate) thread_id: String,
    pub(crate) turn_id: String,
    pub(crate) publication_digest: Digest32,
}

struct WithdrawUnacknowledged {
    live: Arc<AtomicBool>,
    armed: bool,
}

impl Drop for WithdrawUnacknowledged {
    fn drop(&mut self) {
        if self.armed {
            self.live.store(false, Ordering::SeqCst);
        }
    }
}

impl AgentdState {
    pub(crate) async fn submit_canonical_memory_turn(
        &self,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
        admission: &CanonicalIntuitionAdmissionV2,
    ) -> Result<Option<MemoryTurnAdmission>, AgentdError> {
        let Some(route) = self.objective_memory_turn_route.get() else {
            return Ok(None);
        };
        let Some((prepared, receipt)) = admission.ready() else {
            return Ok(None);
        };
        if objective.publication().disposition != RunStartAppendDisposition::Appended {
            return Err(invalid(
                "canonical Memory replay cannot create another physical turn",
            ));
        }
        let original = objective.original_memory_owner()?;
        if !original
            .upgrade()
            .is_some_and(|owner| std::ptr::eq(owner.as_ref(), self))
        {
            return Err(invalid(
                "canonical Objective and final admission have different original owners",
            ));
        }
        let host = self
            .objective_turn_owner
            .get()
            .ok_or_else(|| invalid("actual App Server owner is unavailable"))?;
        route.require_host(host)?;
        let started = tokio::time::Instant::now();
        let now = self.require_current_run_start(objective.record())?;
        let (_, prepared_deadline) = prepared
            .original_context_binding()
            .ok_or_else(|| invalid("original canonical Context binding changed"))?;
        let deadline_ms = prepared_deadline
            .min(objective.record().admission.deadline_unix_micros / 1_000)
            .min(objective.record().authentication.expires_at_ms);
        let remaining = deadline_ms
            .checked_sub(now)
            .filter(|remaining| *remaining > 0)
            .ok_or_else(|| invalid("original canonical turn deadline elapsed"))?;
        let deadline = started
            .checked_add(Duration::from_millis(remaining))
            .ok_or_else(|| invalid("original canonical turn deadline overflowed"))?
            .min(tokio::time::Instant::from_std(
                prepared.original_run_start_deadline().map_err(|error| {
                    invalid(&format!("original canonical monotonic deadline: {error}"))
                })?,
            ));
        let live = Arc::new(AtomicBool::new(true));
        let mut cancellation = WithdrawUnacknowledged {
            live: live.clone(),
            armed: true,
        };
        let use_owner = Arc::new(CanonicalUse::new(
            original,
            objective.record().clone(),
            prepared.clone(),
            receipt.clone(),
            deadline,
            live,
            if codex_hepta_codex_adapter::PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
                crate::prompt_runtime::OriginalCanonicalPolicyAcknowledgement::from_admission(
                    admission,
                )?
            } else {
                None
            },
        )?);
        use_owner.require_current()?;
        let runner = self
            .intelligence_product
            .get()
            .ok_or_else(|| invalid("original canonical runner is unavailable"))?;
        let provider = self
            .intelligence_invocation
            .get()
            .ok_or_else(|| invalid("original invocation producer is unavailable"))?;
        let input = runner
            .build_admitted_memory_turn_input(
                self.identity(),
                objective,
                prepared,
                provider.clone(),
                deadline,
            )
            .await?;
        let prompt = prepared.original_prompt_observation()?;
        prompt
            .require_memory_turn_input(objective.record(), objective.publication(), &input)
            .map_err(invalid)?;
        if input.user_text.is_empty()
            || input.user_text.len() > 32 * 1024
            || input.memory_query.is_empty()
            || input.memory_query.len() > 2048
            || !(1..=4).contains(&input.memory_limit)
        {
            return Err(invalid(
                "explicit canonical Memory turn input exceeds fixed route bounds",
            ));
        }
        use_owner.require_current()?;
        let source = objective.initial_memory_source()?;
        let scope = tokio::time::timeout_at(deadline, host.thread(input.thread_id))
            .await
            .map_err(|_| invalid("actual thread lookup exceeded the original canonical deadline"))?
            .map_err(policy_error)?;
        route.require_host(host)?;
        use_owner.require_current()?;
        let original_source =
            route
                .source
                .build(&source, scope.cwd().to_path_buf(), &input, prompt)?;
        let source = Arc::new(CanonicalSourceFactory::new(
            use_owner.clone(),
            original_source,
        ));
        let memory = route
            .memory
            .upgrade()
            .ok_or_else(|| invalid("original Memory routing owner retired"))?;
        let request = TurnInputRequest::new(TurnInput::UserInput {
            content: vec![UserInput::Text {
                text: input.user_text,
                text_elements: Vec::new(),
            }],
            // Match this original publication's exact Core persistence admission.
            // Durable idempotency still belongs to RunStart's Appended receipt.
            client_id: Some(format!(
                "hepta-objective-memory:{}",
                objective.publication().record_digest
            )),
        });
        let outcome = tokio::time::timeout_at(
            deadline,
            scope.start_memory_turn_if_idle(request, &memory, source),
        )
        .await
        .map_err(|_| {
            invalid("canonical Core submission outcome is unknown after its original deadline")
        })?
        .map_err(policy_error)?;
        let StartIfIdleSubmission::Started { turn_id } = outcome else {
            return Err(invalid(
                "original ordered Core queue did not submit the canonical Memory turn",
            ));
        };
        // Started acknowledges input admission only. Actual mark_dispatched is
        // owned by the final-byte observer after proof and final owner checks.
        if tokio::time::Instant::now() >= deadline {
            return Err(invalid(
                "canonical Core acknowledgement arrived after its original deadline; delivery is unresolved",
            ));
        }
        cancellation.armed = false;
        Ok(Some(MemoryTurnAdmission {
            thread_id: input.thread_id.to_string(),
            turn_id,
            publication_digest: objective.publication().record_digest,
        }))
    }
}

fn invalid(detail: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!(
        "canonical Objective Memory turn unavailable: {detail}"
    ))
}

fn policy_error(error: ModelProviderPolicyError) -> AgentdError {
    invalid(format!("{}: {}", error.reason_code(), error.detail()))
}

fn model_error(error: AgentdError) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "canonical_objective_memory_turn_unavailable",
        error.to_string(),
    )
}
