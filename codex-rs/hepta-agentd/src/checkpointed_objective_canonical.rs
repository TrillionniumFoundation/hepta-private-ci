//! Explicit canonical composition owned by the checkpointed objective host.
//! The original root and one deadline survive every provider and owner wait.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1;
use codex_hepta_types::Digest32;

use super::ObjectiveRuntimeHost;
use super::owned_root::ObjectiveRunStartOwnedRoot;
use super::require_compatibility_mode;
use super::runtime_projection;
use crate::AgentRunError;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceProductError;
use crate::AgentdIntelligenceProductOutcomeV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::AgentdProductQualifiedInvocationV1;
use crate::AgentdState;
use crate::authbus_trust::invalid;
use crate::intelligence_run_start::RunStartProvenance;
use crate::intelligence_run_start::wall_clock_micros;

/// An in-process owner supplies qualified inputs for this exact typed record.
/// No wire request installs a provider or supplies a product qualification seal.
pub trait AgentdCheckpointedIntelligenceInvocationProviderV1: Send + Sync {
    fn build_checkpointed_product_qualified(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        context: &AgentdCheckpointedIntelligenceInvocationContextV1,
    ) -> Result<AgentdProductQualifiedInvocationV1, AgentdError>;
}

/// Created by the checkpointed host. It retains the same root and time window.
/// The context carries no effect, publication, or dispatch authority.
#[derive(Clone)]
pub struct AgentdCheckpointedIntelligenceInvocationContextV1 {
    original: RunStartProvenance,
    entered_wall_micros: u64,
    deadline: Instant,
    root: Arc<ObjectiveRunStartOwnedRoot>,
    identity: AgentdIdentity,
    profile_digest: Digest32,
    authenticated_replay: bool,
}

impl AgentdCheckpointedIntelligenceInvocationContextV1 {
    fn new(
        host: &ObjectiveRuntimeHost,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        authenticated_replay: bool,
    ) -> Result<Self, AgentdError> {
        let (original, entered_wall_micros, deadline) =
            AgentdIntelligenceProductRunnerV1::checkpointed_invocation_window(record)
                .map_err(preparation_error)?;
        let value = Self {
            original,
            entered_wall_micros,
            deadline,
            root: Arc::clone(&host.owned_root),
            identity: identity.clone(),
            profile_digest: host.profile_digest,
            authenticated_replay,
        };
        value.require_record(record)?;
        Ok(value)
    }

    #[must_use]
    pub fn deadline(&self) -> Instant {
        self.deadline
    }

    pub fn require_live(&self) -> Result<(), AgentdError> {
        self.require_live_for_preparation()
            .map_err(preparation_error)
    }

    pub fn require_record(&self, record: &RunStartRecordV1) -> Result<(), AgentdError> {
        let original =
            RunStartProvenance::from_checkpointed_record(record).map_err(preparation_error)?;
        self.require_provenance(&original)
            .map_err(preparation_error)
    }

    pub(crate) fn authenticated_replay(&self) -> bool {
        self.authenticated_replay
    }

    pub(crate) fn require_host(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        self.root.require_identity(identity, self.profile_digest)?;
        self.require_live()
    }

    pub(crate) fn require_provenance(
        &self,
        original: &RunStartProvenance,
    ) -> Result<(), AgentdIntelligenceProductError> {
        self.require_live_for_preparation()?;
        if original != &self.original || !original.is_checkpointed() {
            return Err(AgentdIntelligenceProductError::Run(
                AgentRunError::MixedSnapshot,
            ));
        }
        Ok(())
    }

    pub(crate) fn require_live_for_preparation(
        &self,
    ) -> Result<(), AgentdIntelligenceProductError> {
        self.root
            .require_identity(&self.identity, self.profile_digest)
            .map_err(|_| {
                AgentdIntelligenceProductError::Run(AgentRunError::InvalidRunStart(
                    "checkpointed original root",
                ))
            })?;
        let now = wall_clock_micros()?;
        if now < self.entered_wall_micros {
            return Err(AgentdIntelligenceProductError::Clock);
        }
        self.original.require_live_at(now)?;
        if Instant::now() >= self.deadline {
            return Err(AgentdIntelligenceProductError::TimedOut);
        }
        Ok(())
    }
}

pub(super) struct CheckpointedCanonicalCompositionV1 {
    runner: Arc<AgentdIntelligenceProductRunnerV1>,
    provider: Arc<dyn AgentdCheckpointedIntelligenceInvocationProviderV1>,
}

pub(super) enum CheckpointedCanonicalAdmissionV1 {
    Ready(Box<crate::RunReceipt>),
    Abstained,
    SlowPath,
}

impl ObjectiveRuntimeHost {
    #[cfg(test)]
    pub(crate) fn install_canonical_intelligence(
        &self,
        agentd: &AgentdState,
        runner: Arc<AgentdIntelligenceProductRunnerV1>,
        provider: Arc<dyn AgentdCheckpointedIntelligenceInvocationProviderV1>,
    ) -> Result<(), AgentdError> {
        require_compatibility_mode(agentd)?;
        agentd.require_checkpointed_intelligence_configuration()?;
        self.owned_root
            .require_identity(agentd.identity(), self.profile_digest)?;
        let mut state = self.state.lock().map_err(|_| {
            AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
        })?;
        if state.canonical_sealed || state.canonical.is_some() {
            return Err(invalid(
                "checkpointed canonical composition is already sealed",
            ));
        }
        state.canonical = Some(Arc::new(CheckpointedCanonicalCompositionV1 {
            runner,
            provider,
        }));
        Ok(())
    }

    pub(super) fn seal_canonical_configuration(
        &self,
    ) -> Result<Option<Arc<CheckpointedCanonicalCompositionV1>>, AgentdError> {
        let mut state = self.state.lock().map_err(|_| {
            AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
        })?;
        state.canonical_sealed = true;
        Ok(state.canonical.clone())
    }

    pub(super) async fn prepare_checkpointed_canonical(
        &self,
        agentd: &AgentdState,
        record: &RunStartRecordV1,
        composition: Arc<CheckpointedCanonicalCompositionV1>,
        authenticated_replay: bool,
    ) -> Result<CheckpointedCanonicalAdmissionV1, AgentdError> {
        require_compatibility_mode(agentd)?;
        agentd.require_checkpointed_intelligence_configuration()?;
        self.owned_root
            .require_identity(agentd.identity(), self.profile_digest)?;
        // This projection is used only for the existing live AuthBus/Fleet
        // check. Preparation and final admission retain the checkpointed type.
        let authentication_projection = runtime_projection(record)?;
        agentd.require_current_run_start(&authentication_projection)?;
        let context = AgentdCheckpointedIntelligenceInvocationContextV1::new(
            self,
            agentd.identity(),
            record,
            authenticated_replay,
        )?;
        composition
            .runner
            .telemetry()
            .set_provider_configured(/*configured*/ true);
        let built = composition
            .runner
            .build_checkpointed_product_invocation(
                Arc::clone(&composition.provider),
                agentd.identity().clone(),
                record.clone(),
                context.clone(),
            )
            .await?;
        context.require_record(record)?;
        context.require_host(agentd.identity())?;
        agentd.require_current_run_start(&authentication_projection)?;
        agentd.require_checkpointed_intelligence_configuration()?;
        let AgentdProductQualifiedInvocationV1 {
            invocation,
            evaluation,
        } = built;
        invocation
            .validate_checkpointed(agentd.identity(), record)
            .inspect_err(|_| {
                composition
                    .runner
                    .telemetry()
                    .record_run_identity_rejection()
            })?;
        let crate::AgentdIntelligenceInvocationV1 {
            request,
            inputs,
            intuition_product: _,
        } = invocation;
        let outcome = composition
            .runner
            .prepare_checkpointed_product_qualified_for_run_start(
                record, request, inputs, evaluation, &context,
            )
            .await
            .map_err(preparation_error)?;
        context.require_record(record)?;
        context.require_host(agentd.identity())?;
        require_compatibility_mode(agentd)?;
        agentd.require_checkpointed_intelligence_configuration()?;
        agentd.require_current_run_start(&authentication_projection)?;
        match outcome {
            AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                prepared
                    .require_checkpointed_run_start(record)
                    .map_err(preparation_error)?;
                let receipt =
                    agentd.admit_checkpointed_canonical_prepared(record, &prepared, &context)?;
                if let Ok(observed_at_ms) = crate::authbus_ingress::now_ms() {
                    composition
                        .runner
                        .telemetry()
                        .observe_run_receipt(&receipt, observed_at_ms);
                }
                Ok(CheckpointedCanonicalAdmissionV1::Ready(Box::new(receipt)))
            }
            AgentdIntelligenceProductOutcomeV1::Abstained => {
                Ok(CheckpointedCanonicalAdmissionV1::Abstained)
            }
            AgentdIntelligenceProductOutcomeV1::SlowPath => {
                Ok(CheckpointedCanonicalAdmissionV1::SlowPath)
            }
        }
    }
}

impl crate::AgentdIntelligenceInvocationV1 {
    pub(crate) fn validate_checkpointed(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        let snapshot = &record.snapshot;
        if self.intuition_product.is_some()
            || self.request.run_id != snapshot.run_id
            || self.request.snapshot.objective_digest() != snapshot.objective_digest
            || self.request.snapshot.authority_epoch() != snapshot.authority_epoch
            || self.request.snapshot.body_generation().get() != snapshot.generation
            || self.request.legal_candidates.state_digest != snapshot.objective_digest
            || identity.spawn_generation.checked_add(/*rhs*/ 1) != Some(snapshot.generation)
            || snapshot.fence_digest.to_string()
                != crate::state::objective_run_fence(identity, snapshot.generation)
        {
            return Err(invalid(
                "checkpointed canonical invocation differs from its durable owner",
            ));
        }
        Ok(())
    }
}

fn preparation_error(error: AgentdIntelligenceProductError) -> AgentdError {
    AgentdError::Protocol(format!(
        "checkpointed canonical preparation failed: {error}"
    ))
}

#[cfg(test)]
#[path = "checkpointed_objective_canonical_tests.rs"]
mod tests;
