//! Opt-in durable capture at the actual structured policy input boundary.
//!
//! This records this invocation's exact structured input before its canonical
//! decision. A historical Decision may already exist from an invocation
//! made before capture was enabled. This record MUST NOT establish a source
//! relation for that old Decision. Its expected record ID is only a join key;
//! timestamps or a later relation signature do not prove first-decision order.
//! No signed-Decision association API, teacher token/tool trace, source grant or
//! ModelUpdate authority is provided. Cold readback cannot mint an invocation.

use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::AgentdIdentity;
use crate::AgentdObservedObjectiveInputV1;

#[path = "predecision_input_storage.rs"]
mod storage;
#[path = "predecision_input_wire.rs"]
mod wire;

const MAX_CANDIDATES: usize = 128;

/// Complete canonical descriptive bytes of an operator-supplied request.
/// This pure encoding does not construct an observed invocation, assert when
/// input existed, authenticate its scores, or grant any source/learning use.
pub fn descriptive_calibrated_request_bytes_v1(
    request: &CalibratedDecisionRequestV1,
) -> Result<Vec<u8>, PredecisionInputErrorV1> {
    wire::request_bytes(request)
}

/// Decode the existing canonical request into public description values only.
/// It authenticates no input origin, measurement, RunStart or observation and
/// cannot reconstruct AgentdObservedInvocationInputV1 or any permission.
pub fn descriptive_calibrated_request_from_bytes_v1(
    bytes: &[u8],
) -> Result<CalibratedDecisionRequestV1, PredecisionInputErrorV1> {
    wire::descriptive_request_from_bytes(bytes)
}

#[derive(Debug, thiserror::Error)]
pub enum PredecisionInputErrorV1 {
    #[error("predecision input is invalid")]
    InvalidInput,
    #[error("predecision input context changed")]
    ContextMismatch,
    #[error("predecision input capacity exceeded")]
    Capacity,
    #[error("predecision original owner unavailable")]
    OwnerUnavailable,
    #[error("predecision commit uncertain; reconcile the original owner")]
    CommitUncertain,
    #[error("predecision journal corrupt")]
    Corrupt,
    #[error("predecision acknowledged history is missing")]
    AcknowledgedHistoryMissing,
    #[error("predecision file I/O: {0}")]
    Io(#[from] std::io::Error),
}

/// Fixed original owner and independent capture budget. These names grant no
/// authority. The host must enroll the matching independent witness itself.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PredecisionInputScopeV1 {
    pub owner: AgentId,
    pub spawn_generation: u64,
    pub maximum_records: u32,
    pub maximum_record_bytes: u32,
}
impl PredecisionInputScopeV1 {
    pub fn digest(&self) -> Result<Digest32, PredecisionInputErrorV1> {
        if self.spawn_generation == 0
            || !(1..=256).contains(&self.maximum_records)
            || !(1..=128 * 1024).contains(&self.maximum_record_bytes)
        {
            return Err(PredecisionInputErrorV1::Capacity);
        }
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.predecision-owner.v1",
            self.owner.as_str(),
            self.spawn_generation,
            self.maximum_records,
            self.maximum_record_bytes,
        ))
        .map_err(|_| PredecisionInputErrorV1::InvalidInput)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Historical original bytes, with no public or wire constructor. The request
/// is complete canonical structured input; later outcomes are absent by schema.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdObservedInvocationInputV1 {
    record: wire::Record,
    anchor: JournalAnchor,
}
impl AgentdObservedInvocationInputV1 {
    pub fn request_bytes(&self) -> &[u8] {
        self.record.request.as_bytes()
    }
    pub fn run_context_bytes(&self) -> &[u8] {
        self.record.run_context.as_bytes()
    }
    pub fn run_id(&self) -> &str {
        &self.record.run_id
    }
    pub fn anchor(&self) -> JournalAnchor {
        self.anchor
    }
    pub fn canonical_snapshot_digest(&self) -> Digest32 {
        Digest32::from_array(self.record.canonical_snapshot)
    }
    pub fn expected_decision_record_id(&self) -> &str {
        &self.record.expected_decision_record_id
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub(crate) fn require_owner_run(
        &self,
        identity: &AgentdIdentity,
        run_id: &codex_hepta_types::StableId,
    ) -> Result<(), PredecisionInputErrorV1> {
        if self.record.owner != identity.agent_id.as_str()
            || self.record.spawn_generation != identity.spawn_generation
            || self.record.run_id != run_id.as_str()
        {
            return Err(PredecisionInputErrorV1::ContextMismatch);
        }
        Ok(())
    }

    /// Compare against the actual recovered RunStart observation, not a caller's
    /// claimed run/hash. This comparison supplies no Decision association or
    /// current Replay authority. A future adapter requires a new causal protocol;
    /// an old Decision V1 plus a later relation signature is insufficient.
    pub fn require_objective(
        &self,
        source: &AgentdObservedObjectiveInputV1,
    ) -> Result<(), PredecisionInputErrorV1> {
        let s = &source.record().snapshot;
        let r = &self.record;
        if r.owner != source.owner().as_str()
            || r.spawn_generation != source.generation()
            || r.run_id != s.run_id.as_str()
            || r.run_generation != s.generation
            || r.publication_sequence != source.publication_sequence()
            || r.run_start_record != source.record_digest().into_array()
            || r.run_start_chain != source.chain_digest().into_array()
            || r.objective_observation != source.observation_digest().into_array()
            || r.objective_digest != s.objective_digest.into_array()
        {
            return Err(PredecisionInputErrorV1::ContextMismatch);
        }
        Ok(())
    }

    pub fn require_invocation(
        &self,
        run: &CanonicalIntelligenceRunRequestV1,
        request: &CalibratedDecisionRequestV1,
    ) -> Result<(), PredecisionInputErrorV1> {
        if self.canonical_snapshot_digest() != run.snapshot.digest()
            || self.run_context_bytes() != wire::run_bytes(run)?
            || self.request_bytes() != wire::request_bytes(request)?
        {
            return Err(PredecisionInputErrorV1::ContextMismatch);
        }
        Ok(())
    }
}

/// The host supplies fresh exclusively owned file handles, original scope and an
/// independently durable witness. Directory durability and private file routing
/// are host responsibilities; copying files is not an ownership transfer.
/// Capture/serialization/I/O costs are outside any numerical fitting receipt.
pub struct AgentdPredecisionInputOwnerV1 {
    scope: PredecisionInputScopeV1,
    store: Mutex<storage::Store>,
    blocking: Arc<tokio::sync::Semaphore>,
}
impl AgentdPredecisionInputOwnerV1 {
    pub fn open<W: AnchorWitnessStore + Send + 'static>(
        file: File,
        witness: W,
        scope: PredecisionInputScopeV1,
    ) -> Result<Self, PredecisionInputErrorV1> {
        let store = storage::Store::open(file, Box::new(witness), scope.clone())?;
        Ok(Self {
            scope,
            store: Mutex::new(store),
            blocking: Arc::new(tokio::sync::Semaphore::new(1)),
        })
    }
    pub(crate) fn require_identity(
        &self,
        identity: &AgentdIdentity,
    ) -> Result<(), PredecisionInputErrorV1> {
        if self.scope.owner != identity.agent_id
            || self.scope.spawn_generation != identity.spawn_generation
        {
            return Err(PredecisionInputErrorV1::ContextMismatch);
        }
        Ok(())
    }
    pub fn recover(&self) -> Result<(), PredecisionInputErrorV1> {
        self.store
            .lock()
            .map_err(|_| PredecisionInputErrorV1::OwnerUnavailable)?
            .recover()
    }
    pub fn readback(
        &self,
        source: &AgentdObservedObjectiveInputV1,
    ) -> Result<Option<AgentdObservedInvocationInputV1>, PredecisionInputErrorV1> {
        let row = self
            .store
            .lock()
            .map_err(|_| PredecisionInputErrorV1::OwnerUnavailable)?
            .read(source.record().snapshot.run_id.as_str())?;
        row.map(|(record, anchor)| {
            let observed = AgentdObservedInvocationInputV1 { record, anchor };
            observed.require_objective(source)?;
            Ok(observed)
        })
        .transpose()
    }

    fn require_run(
        &self,
        identity: &AgentdIdentity,
        source: &AgentdObservedObjectiveInputV1,
        run: &CanonicalIntelligenceRunRequestV1,
    ) -> Result<(), PredecisionInputErrorV1> {
        self.require_identity(identity)?;
        let original = &source.record().snapshot;
        if source.owner() != &self.scope.owner
            || source.generation() != self.scope.spawn_generation
            || source.record().disposition
                != codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled
            || run.run_id != original.run_id
            || run.snapshot.objective_digest() != original.objective_digest
            || run.legal_candidates.state_digest != original.objective_digest
            || run.snapshot.body_generation().get() != original.generation
            || run.snapshot.authority_epoch() != original.authority_epoch
        {
            return Err(PredecisionInputErrorV1::ContextMismatch);
        }
        Ok(())
    }

    // Sole product path: the original canonical input capture boundary.
    pub(crate) fn capture(
        &self,
        identity: &AgentdIdentity,
        source: &AgentdObservedObjectiveInputV1,
        run: &CanonicalIntelligenceRunRequestV1,
        request: &CalibratedDecisionRequestV1,
    ) -> Result<AgentdObservedInvocationInputV1, PredecisionInputErrorV1> {
        self.require_run(identity, source, run)?;
        let original = &source.record().snapshot;
        if request.objective_digest != original.objective_digest
            || run
                .legal_candidates
                .candidates
                .iter()
                .map(|c| &c.candidate_id)
                .ne(request.candidates.iter().map(|c| &c.candidate_id))
        {
            return Err(PredecisionInputErrorV1::ContextMismatch);
        }
        let expected_decision_record_id = crate::intuition_policy::intuition_policy_record_id_v1(
            &identity.agent_id,
            identity.spawn_generation,
            &request.decision_id,
            request.policy_digest,
            request.sequence,
        )
        .map_err(|_| PredecisionInputErrorV1::InvalidInput)?;
        let record = wire::Record {
            profile: "hepta.agentd.durable-invocation-input.v1".into(),
            owner: self.scope.owner.to_string(),
            spawn_generation: self.scope.spawn_generation,
            run_id: original.run_id.to_string(),
            run_generation: original.generation,
            publication_sequence: source.publication_sequence(),
            run_start_record: source.record_digest().into_array(),
            run_start_chain: source.chain_digest().into_array(),
            objective_observation: source.observation_digest().into_array(),
            objective_digest: original.objective_digest.into_array(),
            canonical_snapshot: run.snapshot.digest().into_array(),
            expected_decision_record_id: expected_decision_record_id.to_string(),
            run_context: String::from_utf8(wire::run_bytes(run)?)
                .map_err(|_| PredecisionInputErrorV1::InvalidInput)?,
            request: String::from_utf8(wire::request_bytes(request)?)
                .map_err(|_| PredecisionInputErrorV1::InvalidInput)?,
        };
        let anchor = self
            .store
            .lock()
            .map_err(|_| PredecisionInputErrorV1::OwnerUnavailable)?
            .append(record.clone())?;
        Ok(AgentdObservedInvocationInputV1 { record, anchor })
    }
}

pub(crate) struct CanonicalPredecisionCaptureV1<'a> {
    pub runner: &'a crate::AgentdIntelligenceProductRunnerV1,
    pub deadline: std::time::Instant,
    pub writer_custody: Option<Arc<File>>,
}

/// Retain the original source and owner reservation before dispatching Cell
/// work. The actual scored request is supplied once at the decision boundary;
/// constructing this value writes nothing and grants no decision authority.
pub(crate) struct PreparedCanonicalPredecisionCaptureV1 {
    owner: Arc<AgentdPredecisionInputOwnerV1>,
    identity: AgentdIdentity,
    source: AgentdObservedObjectiveInputV1,
    run: CanonicalIntelligenceRunRequestV1,
    _permit: tokio::sync::OwnedSemaphorePermit,
}

impl PreparedCanonicalPredecisionCaptureV1 {
    pub(crate) fn prepare(
        state: &crate::AgentdState,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        run: &CanonicalIntelligenceRunRequestV1,
    ) -> Result<Option<Self>, crate::AgentdError> {
        let Some(owner) = state.predecision_input_owner.get() else {
            return Ok(None);
        };
        let permit = Arc::clone(&owner.blocking)
            .try_acquire_owned()
            .map_err(|_| crate::AgentdError::Invalid("predecision original owner busy".into()))?;
        require_candidate_capacity(run.legal_candidates.candidates.len())?;
        let source = state
            .objective_input_owner
            .get()
            .ok_or_else(|| {
                crate::AgentdError::Invalid(
                    "predecision requires original objective capture".into(),
                )
            })?
            .get(&record.snapshot.run_id)?
            .ok_or_else(|| {
                crate::AgentdError::Invalid("predecision original objective capture missing".into())
            })?;
        if source.record() != record {
            return Err(crate::AgentdError::Invalid(
                "predecision RunStart mismatch".into(),
            ));
        }
        owner
            .require_run(state.identity(), &source, run)
            .map_err(|error| crate::AgentdError::Invalid(error.to_string()))?;
        Ok(Some(Self {
            owner: Arc::clone(owner),
            identity: state.identity().clone(),
            source,
            run: run.clone(),
            _permit: permit,
        }))
    }

    /// Called synchronously inside an already bounded original-owner worker.
    /// Keep the reservation through the actual file/witness result; callers
    /// retain their original deadline and writer custody around this work.
    pub(crate) fn capture(
        self,
        request: &CalibratedDecisionRequestV1,
    ) -> Result<AgentdObservedInvocationInputV1, crate::AgentdError> {
        require_candidate_capacity(request.candidates.len())?;
        self.owner
            .capture(&self.identity, &self.source, &self.run, request)
            .map_err(|error| crate::AgentdError::Invalid(error.to_string()))
    }
}

fn require_candidate_capacity(count: usize) -> Result<(), crate::AgentdError> {
    if !(1..=MAX_CANDIDATES).contains(&count) {
        return Err(crate::AgentdError::Invalid(
            PredecisionInputErrorV1::Capacity.to_string(),
        ));
    }
    Ok(())
}

/// An opted-in host requires the original publication capture and acknowledges
/// the predecision file+witness before the real canonical runner can begin.
pub(crate) async fn capture_canonical_input(
    state: &crate::AgentdState,
    record: &codex_hepta_learning_ledger::RunStartRecordV1,
    run: &CanonicalIntelligenceRunRequestV1,
    request: &CalibratedDecisionRequestV1,
    execution: CanonicalPredecisionCaptureV1<'_>,
) -> Result<Option<AgentdObservedInvocationInputV1>, crate::AgentdError> {
    let Some(prepared) = PreparedCanonicalPredecisionCaptureV1::prepare(state, record, run)? else {
        return Ok(None);
    };
    // Preserve the existing pre-worker capacity refusal as well as the check
    // at the consuming boundary used by a later Cell-scored request.
    require_candidate_capacity(request.candidates.len())?;
    let request = request.clone();
    // The existing retained worker keeps capacity and the original File until
    // the real capture finishes, even when its request times out or is dropped.
    // An uncertain capture never authorizes or repeats canonical preparation.
    let writer_custody = execution.writer_custody;
    let observed = execution
        .runner
        .run_retained_owner_work_until(execution.deadline, move || {
            let result = prepared.capture(&request);
            drop(writer_custody);
            result
        })
        .await
        .map_err(|error| match error {
            crate::AgentdIntelligenceIoErrorV1::NotStarted(error)
            | crate::AgentdIntelligenceIoErrorV1::WorkerFailed(error) => {
                crate::AgentdError::Protocol(format!("predecision owner work: {error}"))
            }
            crate::AgentdIntelligenceIoErrorV1::Pending(_observation) => {
                crate::AgentdError::Invalid(PredecisionInputErrorV1::CommitUncertain.to_string())
            }
        })??;
    Ok(Some(observed))
}
