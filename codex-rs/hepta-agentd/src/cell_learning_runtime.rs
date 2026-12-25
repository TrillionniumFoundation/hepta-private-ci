//! Bounded observations from the actual canonical daemon invocation.
//!
//! Original input and policy acknowledgement remain in their existing durable
//! owners. This process-local handoff records a computation observed after that
//! input capture; it cannot retroactively make a historical Decision V2 causal,
//! attest an external teacher, or grant Replay, ModelUpdate or adoption.

use std::collections::BTreeMap;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntuitionDecisionReceiptV2;
use crate::AgentdObservedInvocationInputV1;
use crate::cell_semantic_binding::ObservedSemanticSourceV1;
use crate::descriptive_calibrated_request_from_bytes_v1;

/// Constructed only after the canonical runner and authenticated policy commit.
/// The policy's selected action is an observed local teacher label, not an
/// independent reward or evidence that executing the action succeeded.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdCellLearningObservationV1 {
    owner: AgentId,
    run_id: StableId,
    sample_use: Option<CellLearningSampleUseV1>,
    plan_digest: Digest32,
    input: AgentdObservedInvocationInputV1,
    policy: AgentdIntuitionDecisionReceiptV2,
    semantic: Option<ObservedSemanticSourceV1>,
    digest: Digest32,
}

impl AgentdCellLearningObservationV1 {
    pub fn owner(&self) -> &AgentId {
        &self.owner
    }
    pub fn sample_use(&self) -> Option<CellLearningSampleUseV1> {
        self.sample_use
    }
    pub fn plan_digest(&self) -> Digest32 {
        self.plan_digest
    }
    pub fn run_id(&self) -> &StableId {
        &self.run_id
    }
    pub fn input(&self) -> &AgentdObservedInvocationInputV1 {
        &self.input
    }
    pub fn policy(&self) -> &AgentdIntuitionDecisionReceiptV2 {
        &self.policy
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    /// Complete source bytes captured from the actual live producer. This is a
    /// description, not a source grant or an external outcome.
    pub fn semantic_source(&self) -> Option<(Digest32, &[u8])> {
        self.semantic
            .as_ref()
            .map(|source| (source.digest, source.bytes.as_slice()))
    }
    pub(crate) fn raw_pred_utilities(&self) -> Option<bool> {
        self.semantic
            .as_ref()
            .map(|source| source.raw_pred_utilities)
    }
}

/// Assigned by the host before the observer receives any canonical result.
/// Retention is a fit gate; it is not an independent usefulness evaluation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellLearningSampleUseV1 {
    Training,
    Retention,
}

#[derive(Clone, Copy, Debug)]
pub struct CellLearningObservationCapacityV1 {
    pub maximum_records: usize,
    /// Bounds retained input/context bytes. Policy metadata is separately
    /// bounded by the canonical request's 128-candidate limit and record count.
    pub maximum_input_bytes: usize,
}

#[derive(Default)]
struct Observations {
    rows: BTreeMap<StableId, AgentdCellLearningObservationV1>,
    input_bytes: usize,
    capacity_refusals: u64,
    started: bool,
}

/// Host-owned handoff for a separately authorized Memory/learning consumer.
/// Capacity never evicts an existing observation or fails the ordinary task.
/// Draining transfers descriptive data, not the original owners' authority.
/// Crash recovery uses those owners; this queue does not reconstruct live
/// observations from arbitrary files or historical receipts.
pub struct AgentdCellLearningObservationOwnerV1 {
    owner: AgentId,
    generation: u64,
    capacity: CellLearningObservationCapacityV1,
    sample_uses: BTreeMap<StableId, CellLearningSampleUseV1>,
    plan_digest: Digest32,
    state: Mutex<Observations>,
}

impl AgentdCellLearningObservationOwnerV1 {
    pub fn new(
        owner: AgentId,
        generation: u64,
        capacity: CellLearningObservationCapacityV1,
    ) -> Result<Self, AgentdError> {
        if generation == 0
            || !(1..=256).contains(&capacity.maximum_records)
            || !(1..=16 * 1024 * 1024).contains(&capacity.maximum_input_bytes)
        {
            return Err(invalid("identity or capacity"));
        }
        Ok(Self {
            owner,
            generation,
            capacity,
            sample_uses: BTreeMap::new(),
            plan_digest: Digest32::ZERO,
            state: Mutex::new(Observations::default()),
        })
    }

    /// Freeze a finite disjoint partition before attaching the observer to a
    /// daemon. Even draining every row cannot reopen or replace this plan.
    pub fn with_preassigned_uses(
        mut self,
        uses: BTreeMap<StableId, CellLearningSampleUseV1>,
    ) -> Result<Self, AgentdError> {
        if self
            .state
            .lock()
            .map_err(|_| invalid("owner poisoned"))?
            .started
            || !self.sample_uses.is_empty()
            || !(2..=256).contains(&uses.len())
            || !uses
                .values()
                .any(|usage| *usage == CellLearningSampleUseV1::Training)
            || !uses
                .values()
                .any(|usage| *usage == CellLearningSampleUseV1::Retention)
        {
            return Err(invalid("preassigned training/retention plan"));
        }
        let mut bytes = b"hepta.agentd.cell-learning-plan.v1".to_vec();
        for (run, usage) in &uses {
            bytes.extend_from_slice(&(run.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(run.as_str().as_bytes());
            bytes.push(match usage {
                CellLearningSampleUseV1::Training => 1,
                CellLearningSampleUseV1::Retention => 2,
            });
        }
        self.plan_digest = Digest32::of_bytes(&bytes);
        self.sample_uses = uses;
        Ok(self)
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if self.owner != identity.agent_id || self.generation != identity.spawn_generation {
            return Err(invalid("Agent or generation"));
        }
        Ok(())
    }

    pub fn capacity_refusals(&self) -> Result<u64, AgentdError> {
        Ok(self
            .state
            .lock()
            .map_err(|_| invalid("owner poisoned"))?
            .capacity_refusals)
    }

    pub fn take(
        &self,
        run_id: &StableId,
    ) -> Result<Option<AgentdCellLearningObservationV1>, AgentdError> {
        let mut state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
        let value = state.rows.remove(run_id);
        if let Some(value) = &value {
            state.input_bytes -= value.input.request_bytes().len()
                + value.input.run_context_bytes().len()
                + value
                    .semantic
                    .as_ref()
                    .map_or(0, |source| source.bytes.len());
        }
        Ok(value)
    }

    /// Borrowed by the explicitly attached effect owner after canonical
    /// admission. This is the same bounded handoff, not another source ledger.
    #[cfg(unix)]
    pub(crate) fn get(
        &self,
        run_id: &StableId,
    ) -> Result<Option<AgentdCellLearningObservationV1>, AgentdError> {
        Ok(self
            .state
            .lock()
            .map_err(|_| invalid("owner poisoned"))?
            .rows
            .get(run_id)
            .cloned())
    }

    // Sole product caller is start_canonical_intelligence, carrying the actual
    // capture result across the runner and policy commit. No public constructor.
    pub(crate) fn observe(
        &self,
        identity: &AgentdIdentity,
        run_id: &StableId,
        input: AgentdObservedInvocationInputV1,
        policy: &AgentdIntuitionDecisionReceiptV2,
    ) -> Result<(), AgentdError> {
        self.observe_with_semantics(identity, run_id, input, policy, /*semantic*/ None)
    }

    pub(crate) fn observe_with_semantics(
        &self,
        identity: &AgentdIdentity,
        run_id: &StableId,
        input: AgentdObservedInvocationInputV1,
        policy: &AgentdIntuitionDecisionReceiptV2,
        semantic: Option<ObservedSemanticSourceV1>,
    ) -> Result<(), AgentdError> {
        self.require_identity(identity)?;
        input
            .require_owner_run(identity, run_id)
            .map_err(|_| invalid("original owner or run"))?;
        let request = descriptive_calibrated_request_from_bytes_v1(input.request_bytes())
            .map_err(|_| invalid("original request"))?;
        if request.decision_id != policy.decision.decision.decision_id
            || policy.service_receipt_digest.is_zero()
            || policy.host_binding_digest.is_zero()
            || policy.decision.authentication_digest.is_zero()
            || policy.decision.decision.authority.grants_any()
            || policy.decision.decision.propensities.len() > request.candidates.len()
        {
            return Err(invalid("policy binding"));
        }
        match &policy.decision.decision.disposition {
            ProductionDispositionV1::Selected(selected) => {
                if policy.learning.is_none()
                    || policy.production_record_id.as_ref().map(StableId::as_str)
                        != Some(input.expected_decision_record_id())
                    || !request
                        .candidates
                        .iter()
                        .any(|candidate| &candidate.candidate_id == selected)
                {
                    return Err(invalid("selected policy acknowledgement"));
                }
            }
            ProductionDispositionV1::Abstained(_) | ProductionDispositionV1::SlowPath(_) => {
                if policy.learning.is_some() || policy.production_record_id.is_some() {
                    return Err(invalid("nonselected policy acknowledgement"));
                }
            }
        }
        let mut bytes = b"hepta.agentd.cell-learning-observation.v1".to_vec();
        bytes.extend_from_slice(input.anchor().checkpoint_digest.as_array());
        bytes.extend_from_slice(policy.service_receipt_digest.as_array());
        bytes.extend_from_slice(run_id.as_str().as_bytes());
        bytes.extend_from_slice(self.plan_digest.as_array());
        if let Some(source) = &semantic {
            if source.bytes.len() > 1024 * 1024
                || Digest32::of_bytes(&source.bytes) != source.digest
            {
                return Err(invalid("complete original semantic source"));
            }
            bytes.extend_from_slice(b":actual-semantic-source:");
            bytes.extend_from_slice(source.digest.as_array());
            bytes.push(u8::from(source.raw_pred_utilities));
        }
        let digest = Digest32::of_bytes(&bytes);
        let mut state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
        state.started = true;
        if let Some(previous) = state.rows.get(run_id) {
            return if previous.input == input
                && previous.policy == *policy
                && previous.semantic == semantic
                && previous.digest == digest
            {
                Ok(())
            } else {
                Err(invalid("changed observation"))
            };
        }
        let total = state
            .input_bytes
            .checked_add(input.request_bytes().len())
            .and_then(|value| value.checked_add(input.run_context_bytes().len()))
            .and_then(|value| {
                value.checked_add(semantic.as_ref().map_or(0, |source| source.bytes.len()))
            })
            .ok_or_else(|| invalid("capacity"))?;
        if state.rows.len() >= self.capacity.maximum_records
            || total > self.capacity.maximum_input_bytes
        {
            state.capacity_refusals = state.capacity_refusals.saturating_add(1);
            return Ok(());
        }
        state.rows.insert(
            run_id.clone(),
            AgentdCellLearningObservationV1 {
                owner: self.owner.clone(),
                sample_use: self.sample_uses.get(run_id).copied(),
                plan_digest: self.plan_digest,
                run_id: run_id.clone(),
                input,
                policy: policy.clone(),
                semantic,
                digest,
            },
        );
        state.input_bytes = total;
        Ok(())
    }
}

fn invalid(reason: &str) -> AgentdError {
    AgentdError::Invalid(format!("cell learning observation: {reason}"))
}
