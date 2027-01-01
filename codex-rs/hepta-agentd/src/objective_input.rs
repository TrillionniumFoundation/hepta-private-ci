//! Bounded observations of the actual authenticated ObjectiveStart publication.
//!
//! These values describe owner-compiled objective bytes, not a token/tool trace,
//! source truth, an embedding, training consent, or current use authority.
//! The existing RunStart journal remains the durable source; this optional
//! process-local cache grants no Replay, adoption, FinalUse or effect permission.

use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;

#[path = "objective_input_handoff.rs"]
mod handoff;
pub use handoff::AgentdObservedCanonicalHandoffV1;

/// Only the ordinary signed ObjectiveStart path can construct an observation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdObservedObjectiveInputV1 {
    owner: AgentId,
    generation: u64,
    record: Arc<RunStartRecordV1>,
    publication_sequence: u64,
    record_digest: Digest32,
    chain_digest: Digest32,
    observation_digest: Digest32,
    canonical_handoff: Option<AgentdObservedCanonicalHandoffV1>,
}

impl AgentdObservedObjectiveInputV1 {
    pub fn owner(&self) -> &AgentId {
        &self.owner
    }
    /// Agentd process spawn generation; the record carries its separate current
    /// supervisor lifecycle generation.
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub fn record(&self) -> &RunStartRecordV1 {
        &self.record
    }
    pub fn publication_sequence(&self) -> u64 {
        self.publication_sequence
    }
    pub fn record_digest(&self) -> Digest32 {
        self.record_digest
    }
    pub fn chain_digest(&self) -> Digest32 {
        self.chain_digest
    }
    pub fn observation_digest(&self) -> Digest32 {
        self.observation_digest
    }
    /// A later read can observe the actual canonical admission associated with
    /// this publication. Previously cloned observations remain unchanged.
    pub fn canonical_handoff(&self) -> Option<&AgentdObservedCanonicalHandoffV1> {
        self.canonical_handoff.as_ref()
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Clone, Copy, Debug)]
pub struct ObjectiveInputCapacityV1 {
    pub maximum_records: usize,
    /// Bounds the two retained objective byte vectors, not RSS or downstream
    /// copies held by callers. Metadata is separately bounded by record count;
    /// an optional canonical handoff retains at most 8 KiB per record.
    pub maximum_objective_bytes: usize,
}

/// An explicit host-owned capture capability. Holding this owner permits reading
/// its private observations; no RPC/wire constructor or cross-Agent lookup exists.
/// Full capacity refuses only observation, without interrupting the ordinary
/// Agent task or evicting an earlier entry. Refusals have a bounded saturating
/// counter. An exact request retry can capture after the host drains an entry.
pub struct AgentdObjectiveInputOwnerV1 {
    owner: AgentId,
    generation: u64,
    capacity: ObjectiveInputCapacityV1,
    state: Mutex<ObservedInputs>,
}

pub(super) enum CaptureDisposition {
    Captured,
    AlreadyPresent,
    CapacityRefused,
}

#[derive(Default)]
struct ObservedInputs {
    rows: BTreeMap<StableId, AgentdObservedObjectiveInputV1>,
    objective_bytes: usize,
    capacity_refusals: u64,
}

impl AgentdObjectiveInputOwnerV1 {
    pub fn new(
        owner: AgentId,
        generation: u64,
        capacity: ObjectiveInputCapacityV1,
    ) -> Result<Self, AgentdError> {
        if generation == 0
            || !(1..=256).contains(&capacity.maximum_records)
            || !(1..=16 * 1024 * 1024).contains(&capacity.maximum_objective_bytes)
        {
            return Err(invalid("identity or capacity"));
        }
        Ok(Self {
            owner,
            generation,
            capacity,
            state: Mutex::new(ObservedInputs::default()),
        })
    }

    pub(crate) fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if self.owner != identity.agent_id || self.generation != identity.spawn_generation {
            return Err(invalid("Agent or generation"));
        }
        Ok(())
    }

    /// Number of capture attempts refused by capacity; saturates at u64::MAX.
    pub fn capacity_refusals(&self) -> Result<u64, AgentdError> {
        Ok(self
            .state
            .lock()
            .map_err(|_| invalid("owner poisoned"))?
            .capacity_refusals)
    }

    pub fn get(
        &self,
        run_id: &StableId,
    ) -> Result<Option<AgentdObservedObjectiveInputV1>, AgentdError> {
        let state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
        Ok(state.rows.get(run_id).cloned())
    }

    pub fn take(
        &self,
        run_id: &StableId,
    ) -> Result<Option<AgentdObservedObjectiveInputV1>, AgentdError> {
        let mut state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
        let value = state.rows.remove(run_id);
        if let Some(value) = &value {
            state.objective_bytes -= value.record.objective_semantic_bytes.len()
                + value.record.objective_function_v1_bytes.len();
        }
        Ok(value)
    }

    /// Resolve the actual immutable publication without requiring a runtime
    /// run or a subsequently prepared context. This remains a bounded scan of
    /// the existing owner; no caller can insert an observation through it.
    pub(crate) fn get_by_publication(
        &self,
        publication: Digest32,
    ) -> Result<Option<AgentdObservedObjectiveInputV1>, AgentdError> {
        let state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
        let mut matches = state
            .rows
            .values()
            .filter(|row| row.record_digest == publication);
        let value = matches.next();
        if matches.next().is_some() {
            return Err(invalid("ambiguous publication"));
        }
        Ok(value.cloned())
    }

    /// Initial forward selector. Snapshot Arc-backed immutable records under
    /// the existing bounded lock, then decode outside it. Ambiguity is an error,
    /// never a choice of the newest or an arbitrary run for the same Objective.
    pub(crate) fn get_for_objective(
        &self,
        objective_id: &str,
        revision: u64,
        publication: Option<Digest32>,
    ) -> Result<Option<AgentdObservedObjectiveInputV1>, AgentdError> {
        let rows = {
            let state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
            state
                .rows
                .values()
                .filter(|row| publication.is_none_or(|pin| row.record_digest == pin))
                .cloned()
                .collect::<Vec<_>>()
        };
        let mut selected = None;
        for row in rows {
            if row.record.disposition
                != codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled
            {
                continue;
            }
            let decoded = codex_hepta_objective::decode_objective_function_v1(
                &row.record.objective_function_v1_bytes,
            )
            .map_err(|_| invalid("canonical Objective protocol"))?;
            if decoded.protocol_digest() != row.record.objective_function_v1_digest {
                return Err(invalid("Objective protocol digest"));
            }
            if decoded.objective_id() == objective_id && decoded.revision() == revision {
                if selected.is_some() {
                    return Err(invalid("ambiguous Objective publication"));
                }
                selected = Some(row);
            }
        }
        Ok(selected)
    }

    // Visible only to the parent ObjectiveRuntime module, after real AuthBus
    // verification, durable publication/readback and current trust revalidation.
    pub(super) fn observe(
        &self,
        identity: &AgentdIdentity,
        current_generation: u64,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
    ) -> Result<CaptureDisposition, AgentdError> {
        self.require_identity(identity)?;
        if current_generation == 0
            || record.snapshot.generation != current_generation
            || record.admission.authority != AuthorityPosture::DENY_ALL
            || record.objective_semantic_bytes.is_empty()
            || record.objective_semantic_bytes.len() > 256 * 1024
            || record.objective_function_v1_bytes.is_empty()
            || record.objective_function_v1_bytes.len() > 256 * 1024
            || Digest32::of_bytes(&record.objective_semantic_bytes)
                != record.snapshot.objective_digest
            || Digest32::of_bytes(&record.objective_function_v1_bytes)
                != record.objective_function_v1_digest
            || publication.sequence == 0
            || publication.record_digest.is_zero()
            || publication.chain_digest.is_zero()
        {
            return Err(invalid("RunStart publication"));
        }
        let mut state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
        if let Some(previous) = state.rows.get(&record.snapshot.run_id) {
            if previous.record.as_ref() != record
                || previous.publication_sequence != publication.sequence
                || previous.record_digest != publication.record_digest
                || previous.chain_digest != publication.chain_digest
            {
                return Err(invalid("changed replay"));
            }
            return Ok(CaptureDisposition::AlreadyPresent);
        }
        let objective_bytes =
            record.objective_semantic_bytes.len() + record.objective_function_v1_bytes.len();
        let total = state
            .objective_bytes
            .checked_add(objective_bytes)
            .ok_or_else(|| invalid("capacity"))?;
        if state.rows.len() >= self.capacity.maximum_records
            || total > self.capacity.maximum_objective_bytes
        {
            state.capacity_refusals = state.capacity_refusals.saturating_add(1);
            return Ok(CaptureDisposition::CapacityRefused);
        }
        let observation_digest = Digest32::of_parts(&[
            b"hepta.agentd.observed-objective-input.v1",
            self.owner.as_str().as_bytes(),
            &self.generation.to_be_bytes(),
            &publication.sequence.to_be_bytes(),
            publication.record_digest.as_array(),
            publication.chain_digest.as_array(),
        ]);
        let value = AgentdObservedObjectiveInputV1 {
            owner: self.owner.clone(),
            generation: self.generation,
            record: Arc::new(record.clone()),
            publication_sequence: publication.sequence,
            record_digest: publication.record_digest,
            chain_digest: publication.chain_digest,
            observation_digest,
            canonical_handoff: None,
        };
        state.rows.insert(record.snapshot.run_id.clone(), value);
        state.objective_bytes = total;
        Ok(CaptureDisposition::Captured)
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("objective input observation: {message}"))
}
