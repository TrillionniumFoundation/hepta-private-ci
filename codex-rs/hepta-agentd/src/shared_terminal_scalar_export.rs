//! Read-only observations from the live terminal runtime's original ledger.
//! A signed freeze authenticates an attestation, not scalar semantics or payment.
//! No result here is a net-terminal law, model qualification or activation permit.

use std::collections::BTreeMap;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::LedgerWitnessFrontier;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeOwnerV1;
use crate::AgentdState;
use crate::shared_terminal_clock::SharedTerminalClockV1;

// Same materialization bound as LedgerWriter::read_dataset_records.
const MAX_SOURCE_RECORDS: usize = 4096;

/// The complete expected cohort, in strictly increasing StableId order.
/// The existing Evaluator signature binds the current full ledger freeze, not
/// an arbitrary caller-supplied dataset. Units are compared, never converted.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnedScalarExportRequestV1 {
    pub plan: DatasetFreezePlanV2,
    pub evidence: SignedLearningEvidenceV1,
    pub episode_ids: Vec<StableId>,
    pub unit_profile_digest: Digest32,
}

impl OwnedScalarExportRequestV1 {
    pub(crate) fn validate_bounds(&self) -> Result<(), Error> {
        if !(1..=MAX_SOURCE_RECORDS).contains(&self.episode_ids.len())
            || self.unit_profile_digest.is_zero()
            || self.episode_ids.windows(2).any(|pair| pair[0] >= pair[1])
        {
            return Err(Error::Binding("scalar export cohort or unit bounds"));
        }
        Ok(())
    }
}

/// These states describe the active record at one frozen ledger prefix.
/// Unknown means no active Outcome; it is neither a zero value nor proof that
/// a provider did not run. Pending and Censored also carry no imputed scalar.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OwnedScalarObservationV1 {
    Unknown,
    Pending,
    Censored,
    UnclassifiedObservedScalar {
        value: FixedQ32,
        unit_profile_digest: Digest32,
    },
}

/// Indices refer to complete original records in source_records(), not copies
/// of selected fields. The Outcome retains its watermark and censoring reason.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnedScalarEpisodeV1 {
    episode_id: StableId,
    decision_record_index: usize,
    outcome_record_index: Option<usize>,
    observation: OwnedScalarObservationV1,
}

impl OwnedScalarEpisodeV1 {
    pub fn episode_id(&self) -> &StableId {
        &self.episode_id
    }

    pub fn decision_record_index(&self) -> usize {
        self.decision_record_index
    }

    pub fn outcome_record_index(&self) -> Option<usize> {
        self.outcome_record_index
    }

    pub fn observation(&self) -> OwnedScalarObservationV1 {
        self.observation
    }
}

/// Immutable process-local historical data, constructible only by this owner.
/// Source records preserve the stored authentication digests; they do not invent
/// original Observer signatures which the ledger does not store. Later use must
/// recheck the real owner: this value does not remain current after withdrawal.
/// It grants no coverage, causal, fee, quality, net-value or CURRENT authority.
#[derive(Clone, Debug)]
pub struct FrozenOwnedScalarExportV1 {
    request: OwnedScalarExportRequestV1,
    dataset: DatasetSnapshotReceiptV3,
    records: Vec<LedgerRecord>,
    episodes: Vec<OwnedScalarEpisodeV1>,
    captured_at_ms: u64,
    agent_id: AgentId,
    spawn_generation: u64,
    witness: LedgerWitnessFrontier,
    trust_distribution_digest: Digest32,
}

impl FrozenOwnedScalarExportV1 {
    pub fn request(&self) -> &OwnedScalarExportRequestV1 {
        &self.request
    }

    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }

    pub fn source_records(&self) -> &[LedgerRecord] {
        &self.records
    }

    pub fn episodes(&self) -> &[OwnedScalarEpisodeV1] {
        &self.episodes
    }

    pub fn captured_at_ms(&self) -> u64 {
        self.captured_at_ms
    }

    pub fn agent_id(&self) -> &AgentId {
        &self.agent_id
    }

    pub fn spawn_generation(&self) -> u64 {
        self.spawn_generation
    }

    pub fn witness_frontier(&self) -> LedgerWitnessFrontier {
        self.witness
    }

    pub fn trust_distribution_digest(&self) -> Digest32 {
        self.trust_distribution_digest
    }
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn export_owned_scalars(
        &self,
        request: OwnedScalarExportRequestV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<FrozenOwnedScalarExportV1, Error> {
        request.validate_bounds()?;
        self.learning.with_writer(|writer| -> Result<_, Error> {
            Self::require_admission(state, cancellation)?;
            let now = SharedTerminalClockV1::NativeMilliseconds.now()?;
            // Both operations use the same original writer borrow. Freeze derives
            // all active sources and checks the full current witness frontier.
            // An old or subset receipt is never accepted as a complete cohort.
            let dataset = writer.freeze_dataset(request.plan.clone(), &request.evidence, now)?;
            let records: Vec<_> = writer
                .read_dataset_records(&dataset, now)?
                .into_iter()
                .cloned()
                .collect();
            let mut decisions = BTreeMap::new();
            let mut outcomes = BTreeMap::new();
            for (index, record) in records.iter().enumerate() {
                match &record.event {
                    LedgerEvent::AuthenticatedDecisionV2(value) => {
                        if value.objective_digest != dataset.snapshot.objective_digest
                            || decisions.insert(value.episode_id.clone(), index).is_some()
                        {
                            return Err(Error::Binding("scalar export decision binding"));
                        }
                    }
                    LedgerEvent::AuthenticatedOutcomeV2(value) => {
                        if value.unit_profile_digest != request.unit_profile_digest
                            || value.latest_observable_at > now
                            || value.observed_at.is_some_and(|at| at > now)
                            || value.finalized_at.is_some_and(|at| at > now)
                        {
                            return Err(Error::Binding("scalar export outcome unit or time"));
                        }
                        let observation = match (value.terminality, value.value) {
                            (AuthenticatedOutcomeTerminality::Terminal, Some(scalar)) => {
                                OwnedScalarObservationV1::UnclassifiedObservedScalar {
                                    value: scalar,
                                    unit_profile_digest: value.unit_profile_digest,
                                }
                            }
                            (AuthenticatedOutcomeTerminality::Pending, None) => {
                                OwnedScalarObservationV1::Pending
                            }
                            (AuthenticatedOutcomeTerminality::Censored, None) => {
                                OwnedScalarObservationV1::Censored
                            }
                            (AuthenticatedOutcomeTerminality::Terminal, None)
                            | (AuthenticatedOutcomeTerminality::Pending, Some(_))
                            | (AuthenticatedOutcomeTerminality::Censored, Some(_)) => {
                                return Err(Error::Binding("scalar export outcome state"));
                            }
                        };
                        if outcomes
                            .insert(value.episode_id.clone(), (index, observation))
                            .is_some()
                        {
                            return Err(Error::Binding("scalar export multiple outcome heads"));
                        }
                    }
                    // Kept verbatim as provenance, never interpreted as paid cost.
                    LedgerEvent::CreditBatchV2(_) => {}
                    LedgerEvent::Decision(_)
                    | LedgerEvent::RetrievalAssignment(_)
                    | LedgerEvent::Outcome(_)
                    | LedgerEvent::Credit(_)
                    | LedgerEvent::PromptDelivery(_)
                    | LedgerEvent::Revocation(_)
                    | LedgerEvent::UnlearningLineageV1(_)
                    | LedgerEvent::AuthenticatedInputReservationV1(_)
                    | LedgerEvent::AuthenticatedDecisionV3(_) => {
                        return Err(Error::Binding("scalar export unsupported source profile"));
                    }
                }
            }
            if !decisions.keys().eq(request.episode_ids.iter()) {
                return Err(Error::Binding("scalar export complete episode set"));
            }
            let mut episodes = Vec::with_capacity(decisions.len());
            let mut pending = 0_u32;
            let mut censored = 0_u32;
            for (episode_id, decision_record_index) in decisions {
                let (outcome_record_index, observation) = match outcomes.remove(&episode_id) {
                    Some((index, observation)) => (Some(index), observation),
                    None => (None, OwnedScalarObservationV1::Unknown),
                };
                // At most 4096 records were admitted by the original reader.
                match observation {
                    OwnedScalarObservationV1::Unknown | OwnedScalarObservationV1::Pending => {
                        pending += 1;
                    }
                    OwnedScalarObservationV1::Censored => censored += 1,
                    OwnedScalarObservationV1::UnclassifiedObservedScalar { .. } => {}
                }
                episodes.push(OwnedScalarEpisodeV1 {
                    episode_id,
                    decision_record_index,
                    outcome_record_index,
                    observation,
                });
            }
            if !outcomes.is_empty()
                || pending != dataset.snapshot.pending_outcomes
                || censored != dataset.snapshot.censored_outcomes
            {
                return Err(Error::Binding("scalar export outcome accounting"));
            }
            Ok(FrozenOwnedScalarExportV1 {
                request,
                dataset,
                records,
                episodes,
                captured_at_ms: now,
                agent_id: self.agent_id.clone(),
                spawn_generation: self.spawn_generation,
                witness: writer.witness_frontier()?,
                trust_distribution_digest: writer.trust_distribution_digest(),
            })
        })?
    }
}
