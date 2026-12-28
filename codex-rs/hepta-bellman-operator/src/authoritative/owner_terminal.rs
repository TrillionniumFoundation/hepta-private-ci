//! A deliberately narrow local Cell baseline trained from the actual ledger.
//!
//! This constant-state terminal-value profile is not Laya, a general Bellman
//! solver, causal policy improvement, or deployment selection. Targets and
//! action labels are derived from authenticated current owner events, never
//! supplied by the trainer under arbitrary nonzero evidence digests.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningTrustDistributionError;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::fit_tabular_operator_strict_v2;
use crate::authoritative::StrictLearnedOperatorError;
use crate::authoritative::TabularOperatorArtifactV1;
use crate::authoritative::TabularOperatorPlanV1;
use crate::authoritative::TabularOperatorSampleV1;

const MAX_SOURCE_RECORDS: usize = 4096;

#[derive(Clone, Debug)]
pub struct TerminalCellProfileV1 {
    pub artifact_id: StableId,
    pub producer_id: StableId,
    pub generation: Generation,
    pub sensor_id: StableId,
    pub objective_digest: Digest32,
    pub run_snapshot_digest: Digest32,
    pub unit_profile_digest: Digest32,
    pub action_ids: Vec<StableId>,
    pub minimum_samples_per_action: usize,
}

#[derive(Clone, Debug)]
pub struct FrozenTerminalCellV1 {
    plan: TabularOperatorPlanV1,
    dataset: DatasetSnapshotReceiptV3,
    frozen_at: u64,
}

impl FrozenTerminalCellV1 {
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }
    pub fn sample_count(&self) -> usize {
        self.plan.samples.len()
    }

    pub(crate) fn plan(&self) -> &TabularOperatorPlanV1 {
        &self.plan
    }
}

#[derive(Debug)]
pub enum TerminalCellError {
    Ledger(ProductionLedgerError),
    TrustDistribution(LearningTrustDistributionError),
    SignedEvidence(SignedEvidenceError),
    ClockRegression,
    TimeOverflow,
    Unsupported(&'static str),
    Fit(StrictLearnedOperatorError),
}
impl fmt::Display for TerminalCellError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for TerminalCellError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Ledger(error) => Some(error),
            Self::TrustDistribution(error) => Some(error),
            Self::SignedEvidence(error) => Some(error),
            Self::Fit(error) => Some(error),
            Self::Unsupported(_) | Self::ClockRegression | Self::TimeOverflow => None,
        }
    }
}

impl crate::authoritative::ClassifyOperatorAdmissionFailure for TerminalCellError {
    fn disposition(&self) -> crate::authoritative::OperatorFailureDispositionV1 {
        use crate::authoritative::OperatorFailureScopeV1 as Scope;
        use crate::authoritative::OperatorRecoveryActionV1 as Action;
        match self {
            Self::Ledger(_)
            | Self::TrustDistribution(_)
            | Self::SignedEvidence(_)
            | Self::ClockRegression
            | Self::TimeOverflow => crate::authoritative::OperatorFailureDispositionV1 {
                scope: Scope::Consumer,
                action: Action::StopConsumer,
            },
            Self::Unsupported(_) => crate::authoritative::OperatorFailureDispositionV1 {
                scope: Scope::Request,
                action: Action::CorrectRequest,
            },
            Self::Fit(_) => crate::authoritative::OperatorFailureDispositionV1 {
                scope: Scope::Candidate,
                action: Action::RejectCandidate,
            },
        }
    }
}
impl From<ProductionLedgerError> for TerminalCellError {
    fn from(value: ProductionLedgerError) -> Self {
        Self::Ledger(value)
    }
}
impl From<LearningTrustDistributionError> for TerminalCellError {
    fn from(value: LearningTrustDistributionError) -> Self {
        Self::TrustDistribution(value)
    }
}
impl From<SignedEvidenceError> for TerminalCellError {
    fn from(value: SignedEvidenceError) -> Self {
        Self::SignedEvidence(value)
    }
}

pub fn freeze_terminal_cell_from_owner_v1(
    owner: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    mut profile: TerminalCellProfileV1,
    now: u64,
) -> Result<FrozenTerminalCellV1, TerminalCellError> {
    owner.ensure_current_trust(now)?;
    // Each supported episode needs a decision and an outcome. Check this
    // necessary support budget before owner materialization or sorting.
    if dataset.snapshot.objective_digest != profile.objective_digest
        || profile.objective_digest.is_zero()
        || profile.run_snapshot_digest.is_zero()
        || profile.unit_profile_digest.is_zero()
        || profile.minimum_samples_per_action == 0
        || profile.minimum_samples_per_action > MAX_SOURCE_RECORDS
        || profile.action_ids.is_empty()
        || profile.action_ids.len() > 128
        || dataset.snapshot.source_record_digests.len() > MAX_SOURCE_RECORDS
        || profile
            .action_ids
            .len()
            .checked_mul(profile.minimum_samples_per_action)
            .and_then(|samples| samples.checked_mul(2))
            .is_none_or(|records| records > dataset.snapshot.source_record_digests.len())
    {
        return Err(TerminalCellError::Unsupported("profile/dataset bounds"));
    }
    owner.revalidate_dataset_snapshot(dataset, now)?;
    profile.action_ids.sort();
    if profile.action_ids.windows(2).any(|pair| pair[0] == pair[1]) {
        return Err(TerminalCellError::Unsupported("duplicate action"));
    }
    let frozen: BTreeSet<_> = dataset
        .snapshot
        .source_record_digests
        .iter()
        .copied()
        .collect();
    let mut found = BTreeSet::new();
    let mut decisions = BTreeMap::new();
    let mut outcomes = BTreeMap::new();
    for record in owner.read_dataset_records(dataset, now)? {
        if !frozen.contains(&record.event_digest) {
            continue;
        }
        found.insert(record.event_digest);
        match &record.event {
            LedgerEvent::AuthenticatedInputReservationV1(_)
            | LedgerEvent::AuthenticatedDecisionV3(_)
            | LedgerEvent::AuthenticatedReservedOutcomeV3(_) => {
                return Err(TerminalCellError::Unsupported(
                    "reserved source requires reservation-aware Cell profile",
                ));
            }
            LedgerEvent::AuthenticatedDecisionV2(value) => {
                let mut actions = value.candidate_ids.clone();
                actions.sort();
                if value.objective_digest != profile.objective_digest
                    || value.run_snapshot_digest != profile.run_snapshot_digest
                    || actions != profile.action_ids
                {
                    return Err(TerminalCellError::Unsupported(
                        "heterogeneous state/objective/action set",
                    ));
                }
                if decisions
                    .insert(value.episode_id.clone(), value.clone())
                    .is_some()
                {
                    return Err(TerminalCellError::Unsupported("duplicate episode decision"));
                }
            }
            LedgerEvent::AuthenticatedOutcomeV2(value) => {
                if value.terminality != AuthenticatedOutcomeTerminality::Terminal
                    || value.value.is_none()
                    || value.unit_profile_digest != profile.unit_profile_digest
                    || value.finalized_at.is_none_or(|finalized| finalized > now)
                    || value.observed_at.is_none_or(|observed| observed > now)
                    || value.latest_observable_at > now
                {
                    return Err(TerminalCellError::Unsupported(
                        "nonterminal, future or different-unit target",
                    ));
                }
                if outcomes
                    .insert(
                        value.episode_id.clone(),
                        (value.clone(), record.event_digest),
                    )
                    .is_some()
                {
                    return Err(TerminalCellError::Unsupported(
                        "multiple active outcome heads",
                    ));
                }
            }
            // The frozen owner provenance may include additional causal facts.
            // They stay bound by the exact dataset but do not invent targets.
            // New event families require an explicit Cell-profile handling rule.
            LedgerEvent::Decision(_)
            | LedgerEvent::RetrievalAssignment(_)
            | LedgerEvent::Outcome(_)
            | LedgerEvent::Credit(_)
            | LedgerEvent::PromptDelivery(_)
            | LedgerEvent::Revocation(_)
            | LedgerEvent::CreditBatchV2(_)
            | LedgerEvent::UnlearningLineageV1(_) => {}
        }
    }
    if found != frozen || decisions.is_empty() || decisions.len() != outcomes.len() {
        return Err(TerminalCellError::Unsupported("incomplete owner evidence"));
    }
    let mut samples = Vec::with_capacity(outcomes.len());
    for (episode, (outcome, evidence_digest)) in outcomes {
        let decision = decisions
            .get(&episode)
            .ok_or(TerminalCellError::Unsupported("orphan outcome"))?;
        samples.push(TabularOperatorSampleV1 {
            sample_id: outcome.record_id,
            sensor_id: profile.sensor_id.clone(),
            action_id: decision.selected_candidate_id.clone(),
            target: outcome
                .value
                .ok_or(TerminalCellError::Unsupported("missing target"))?,
            evidence_digest,
        });
    }
    let mut bytes = b"hepta.terminal-cell.profile.v1\0".to_vec();
    bytes.extend_from_slice(profile.run_snapshot_digest.as_array());
    bytes.extend_from_slice(profile.unit_profile_digest.as_array());
    bytes.extend_from_slice(&(profile.minimum_samples_per_action as u64).to_be_bytes());
    for id in std::iter::once(&profile.sensor_id).chain(profile.action_ids.iter()) {
        bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    let profile_digest = Digest32::of_bytes(&bytes);
    let plan = TabularOperatorPlanV1 {
        artifact_id: profile.artifact_id,
        producer_id: profile.producer_id,
        generation: profile.generation,
        objective_digest: profile.objective_digest,
        dataset_digest: dataset.snapshot.dataset_digest,
        sensor_core_digest: profile.run_snapshot_digest,
        training_profile_digest: profile_digest,
        minimum_samples_per_cell: profile.minimum_samples_per_action,
        sensor_ids: vec![profile.sensor_id],
        action_ids: profile.action_ids,
        samples,
    };
    Ok(FrozenTerminalCellV1 {
        plan,
        dataset: dataset.clone(),
        frozen_at: now,
    })
}

pub fn fit_terminal_cell_from_owner_v1(
    owner: &LedgerWriter,
    frozen: FrozenTerminalCellV1,
    now: u64,
) -> Result<TabularOperatorArtifactV1, TerminalCellError> {
    let started = Instant::now();
    fit_terminal_cell_at(owner, &frozen, now, || {
        terminal_effective_now(now, started.elapsed())
    })
    .map(|(artifact, _)| artifact)
}

pub(super) fn terminal_effective_now(
    observed_at: u64,
    elapsed: Duration,
) -> Result<u64, TerminalCellError> {
    // Ledger trust, signed evidence and native Agentd owner clocks use
    // milliseconds. Round elapsed time upward so a fractional millisecond can
    // never extend the original exclusive expiry or refresh the observation.
    let elapsed_millis = u64::try_from(elapsed.as_nanos().div_ceil(1_000_000))
        .map_err(|_| TerminalCellError::TimeOverflow)?;
    observed_at
        .checked_add(elapsed_millis)
        .ok_or(TerminalCellError::TimeOverflow)
}

pub(super) fn fit_terminal_cell_at(
    owner: &LedgerWriter,
    frozen: &FrozenTerminalCellV1,
    now: u64,
    mut effective_now: impl FnMut() -> Result<u64, TerminalCellError>,
) -> Result<(TabularOperatorArtifactV1, u64), TerminalCellError> {
    owner.ensure_current_trust(now)?;
    if now < frozen.frozen_at {
        return Err(TerminalCellError::Unsupported(
            "fit predates dataset freeze",
        ));
    }
    // Correction or withdrawal between freeze and fitting
    // rejects the candidate rather than quietly training on a stale dataset.
    owner.revalidate_dataset_snapshot(&frozen.dataset, now)?;
    let artifact =
        fit_tabular_operator_strict_v2(frozen.plan.clone()).map_err(TerminalCellError::Fit)?;
    let finished_at = effective_now()?;
    if finished_at < now {
        return Err(TerminalCellError::ClockRegression);
    }
    owner.ensure_current_trust(finished_at)?;
    owner.revalidate_dataset_snapshot(&frozen.dataset, finished_at)?;
    let final_at = effective_now()?;
    if final_at < finished_at {
        return Err(TerminalCellError::ClockRegression);
    }
    owner.ensure_current_trust(final_at)?;
    Ok((artifact, final_at))
}
