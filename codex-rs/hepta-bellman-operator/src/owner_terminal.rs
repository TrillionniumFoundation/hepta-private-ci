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

use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::VerifiedLearningEvidenceV1;
use codex_hepta_learning_ledger::candidate_order_digest_v2;
use codex_hepta_learning_ledger::validate_candidate_set_completeness;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::StrictLearnedOperatorError;
use crate::TabularOperatorArtifactV1;
use crate::TabularOperatorPlanV1;
use crate::TabularOperatorSampleV1;
use crate::fit_tabular_operator_strict_v2;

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
    witnessed_prefix: Option<Box<TerminalSourcePrefixV4>>,
}

/// The exact chain through the dataset cut, including any non-training rows.
/// Later appends can advance the witness without invalidating this prefix.
/// Only an actual LedgerWriter can supply the records and witness.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TerminalSourcePrefixV4 {
    anchor: LedgerAnchor,
    dataset_digest: Digest32,
    evaluator: VerifiedLearningEvidenceV1,
    evidence_digest: Digest32,
}

impl TerminalSourcePrefixV4 {
    pub fn anchor(&self) -> LedgerAnchor {
        self.anchor
    }

    pub fn evaluator_evidence_digest(&self) -> Digest32 {
        self.evidence_digest
    }

    /// Recheck live trust, active membership and acknowledgement before use.
    pub fn read_records<'a>(
        &self,
        owner: &'a LedgerWriter,
        dataset: &DatasetSnapshotReceiptV3,
        now: u64,
    ) -> Result<Vec<&'a LedgerRecord>, TerminalCellError> {
        if self.dataset_digest != dataset.snapshot.dataset_digest {
            return Err(TerminalCellError::Unsupported("source dataset changed"));
        }
        self.evaluator
            .revalidate_current(owner.verifier(), now)
            .map_err(ProductionLedgerError::from)?;
        owner.verify_witnessed_prefix_v4(self.anchor)?;
        Ok(owner.read_dataset_records(dataset, now)?)
    }
}

impl FrozenTerminalCellV1 {
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }
    pub fn witnessed_prefix_v4(&self) -> Option<&TerminalSourcePrefixV4> {
        self.witnessed_prefix.as_deref()
    }
    pub fn sample_count(&self) -> usize {
        self.plan.samples.len()
    }
}

#[derive(Debug)]
pub enum TerminalCellError {
    Ledger(ProductionLedgerError),
    Unsupported(&'static str),
    Fit(StrictLearnedOperatorError),
}
impl fmt::Display for TerminalCellError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for TerminalCellError {}
impl From<ProductionLedgerError> for TerminalCellError {
    fn from(value: ProductionLedgerError) -> Self {
        Self::Ledger(value)
    }
}

pub fn freeze_terminal_cell_from_owner_v1(
    owner: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    profile: TerminalCellProfileV1,
    now: u64,
) -> Result<FrozenTerminalCellV1, TerminalCellError> {
    freeze_terminal_inner(owner, dataset, profile, TerminalSensors::Constant, now)
}

enum TerminalSensors {
    Constant,
    ByReceipt(BTreeMap<Digest32, StableId>),
    ByOccurrence(BTreeMap<Digest32, StableId>),
    Executable(BTreeMap<Digest32, StableId>),
}

/// A predeclared, finite state partition for logged, complete-action experiments.
/// One generator/schema and exactly one canonical completeness receipt per state.
/// The source state is recovered by matching the owner's authenticated digest.
/// A missing state or action is not imputed. Caller-side labels cannot relabel rows.
/// This estimates conditional means, not off-policy or causal effects.
pub fn freeze_partitioned_terminal_cell_from_owner_v2(
    owner: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    profile: TerminalCellProfileV1,
    states: &[CandidateSetCompletenessReceiptV1],
    now: u64,
) -> Result<FrozenTerminalCellV1, TerminalCellError> {
    if !(2..=128).contains(&states.len()) {
        return Err(TerminalCellError::Unsupported("state count"));
    }
    let mut grid = BTreeMap::new();
    for state in states {
        let mut canonical = states[0].clone();
        canonical.state_digest = state.state_digest;
        if state != &canonical || state.omitted_count_bound != 0 {
            return Err(TerminalCellError::Unsupported("mixed state schemas"));
        }
        let key = validate_candidate_set_completeness(state)
            .map_err(|_| TerminalCellError::Unsupported("invalid completeness receipt"))?;
        let sensor = StableId::new(state.state_digest.to_string())
            .map_err(|_| TerminalCellError::Unsupported("invalid state identity"))?;
        if grid.insert(key, sensor).is_some() {
            return Err(TerminalCellError::Unsupported("duplicate state"));
        }
    }
    freeze_terminal_inner(
        owner,
        dataset,
        profile,
        TerminalSensors::ByReceipt(grid),
        now,
    )
}

/// The native owner may sign a unique set_id for every decision. Verify
/// that exact digest first. Only occurrence identity and state can vary.
/// Enumerate precisely the distinct receipts used by the frozen dataset.
pub fn freeze_occurrence_terminal_cell_from_owner_v3(
    owner: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    profile: TerminalCellProfileV1,
    receipts: &[CandidateSetCompletenessReceiptV1],
    now: u64,
) -> Result<FrozenTerminalCellV1, TerminalCellError> {
    let grid = occurrence_grid(receipts)?;
    freeze_terminal_inner(
        owner,
        dataset,
        profile,
        TerminalSensors::ByOccurrence(grid),
        now,
    )
}

/// Train on the exact executable axis of intuition Selected events. The signed
/// candidate list must be the executable actions followed by the reserved
/// abstention disposition. No abstention row is discarded, fabricated, or scored.
/// V4 additionally requires one distinct set_id per occurrence and a single
/// policy digest. These checks constrain the signed data shape, not its origin.
/// Caller-supplied receipts must match the immutable ledger in full.
pub fn freeze_executable_terminal_cell_from_owner_v4(
    owner: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    profile: TerminalCellProfileV1,
    receipts: &[CandidateSetCompletenessReceiptV1],
    freeze_evidence: &SignedLearningEvidenceV1,
    now: u64,
) -> Result<FrozenTerminalCellV1, TerminalCellError> {
    if !(2..=MAX_SOURCE_RECORDS / 2).contains(&receipts.len())
        || !(1..128).contains(&profile.action_ids.len())
        || profile.action_ids.iter().any(|id| id.as_str() == "abstain")
    {
        return Err(TerminalCellError::Unsupported("executable profile bounds"));
    }
    let grid = occurrence_grid(receipts)?;
    // The ledger normalizes stored candidate IDs. Recover the original order
    // from the authenticated receipt, not the order of the projected vector.
    let mut canonical = profile.action_ids.clone();
    canonical.sort();
    canonical.push(
        StableId::new("abstain")
            .map_err(|_| TerminalCellError::Unsupported("reserved disposition id"))?,
    );
    if receipts[0].canonical_order_digest != candidate_order_digest_v2(&canonical) {
        return Err(TerminalCellError::Unsupported("executable order"));
    }
    let mut ids = BTreeSet::new();
    if receipts.iter().any(|receipt| !ids.insert(&receipt.set_id)) {
        return Err(TerminalCellError::Unsupported("duplicate decision set"));
    }
    let mut frozen = freeze_terminal_inner(
        owner,
        dataset,
        profile,
        TerminalSensors::Executable(grid),
        now,
    )?;
    let evaluator = owner.verify_witnessed_projection_v4(dataset, freeze_evidence, now)?;
    let mut signed = freeze_evidence.signing_bytes();
    signed.extend_from_slice(&freeze_evidence.signature);
    frozen.witnessed_prefix = Some(Box::new(TerminalSourcePrefixV4 {
        anchor: LedgerAnchor {
            sequence: dataset.snapshot.eligible_frontier,
            chain_digest: dataset.snapshot.ledger_head_digest,
        },
        dataset_digest: dataset.snapshot.dataset_digest,
        evaluator,
        evidence_digest: Digest32::of_bytes(&signed),
    }));
    Ok(frozen)
}

fn occurrence_grid(
    receipts: &[CandidateSetCompletenessReceiptV1],
) -> Result<BTreeMap<Digest32, StableId>, TerminalCellError> {
    if !(2..=MAX_SOURCE_RECORDS).contains(&receipts.len()) {
        return Err(TerminalCellError::Unsupported("receipt count"));
    }
    let mut grid = BTreeMap::new();
    let mut states = BTreeSet::new();
    for receipt in receipts {
        let mut canonical = receipts[0].clone();
        canonical.state_digest = receipt.state_digest;
        canonical.set_id = receipt.set_id.clone();
        if receipt != &canonical || receipt.omitted_count_bound != 0 {
            return Err(TerminalCellError::Unsupported("mixed occurrence schemas"));
        }
        let key = validate_candidate_set_completeness(receipt)
            .map_err(|_| TerminalCellError::Unsupported("invalid occurrence"))?;
        let sensor = StableId::new(receipt.state_digest.to_string())
            .map_err(|_| TerminalCellError::Unsupported("invalid occurrence state"))?;
        states.insert(sensor.clone());
        if grid.insert(key, sensor).is_some() {
            return Err(TerminalCellError::Unsupported("duplicate occurrence"));
        }
    }
    if !(2..=128).contains(&states.len()) {
        return Err(TerminalCellError::Unsupported("state count"));
    }
    Ok(grid)
}

fn freeze_terminal_inner(
    owner: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    mut profile: TerminalCellProfileV1,
    sensors: TerminalSensors,
    now: u64,
) -> Result<FrozenTerminalCellV1, TerminalCellError> {
    if dataset.snapshot.objective_digest != profile.objective_digest
        || profile.objective_digest.is_zero()
        || profile.run_snapshot_digest.is_zero()
        || profile.unit_profile_digest.is_zero()
        || profile.minimum_samples_per_action == 0
        || profile.minimum_samples_per_action > MAX_SOURCE_RECORDS
        || profile.action_ids.is_empty()
        || profile.action_ids.len() > 128
        || dataset.snapshot.source_record_digests.len() > MAX_SOURCE_RECORDS
    {
        return Err(TerminalCellError::Unsupported("profile/dataset bounds"));
    }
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
    let executable = matches!(&sensors, TerminalSensors::Executable(_));
    let mut policy = None;
    for record in owner.read_dataset_records(dataset, now)? {
        if !frozen.contains(&record.event_digest) {
            continue;
        }
        found.insert(record.event_digest);
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV2(value) => {
                let mut actions = value.candidate_ids.clone();
                if executable {
                    let signed_count = actions.len();
                    actions.retain(|id| id.as_str() != "abstain");
                    if signed_count != actions.len() + 1
                        || value.selected_candidate_id.as_str() == "abstain"
                        || value.selected_propensity.raw() == 0
                    {
                        return Err(TerminalCellError::Unsupported("reserved disposition"));
                    }
                    if *policy.get_or_insert(value.policy_digest) != value.policy_digest {
                        return Err(TerminalCellError::Unsupported("mixed policy"));
                    }
                }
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
            _ => {}
        }
    }
    if found != frozen || decisions.is_empty() || decisions.len() != outcomes.len() {
        return Err(TerminalCellError::Unsupported("incomplete owner evidence"));
    }
    if let TerminalSensors::ByOccurrence(grid) | TerminalSensors::Executable(grid) = &sensors {
        let actual = decisions
            .values()
            .map(|d| d.candidate_completeness_digest)
            .collect::<BTreeSet<_>>();
        if (executable && actual.len() != decisions.len()) || !actual.iter().eq(grid.keys()) {
            return Err(TerminalCellError::Unsupported("occurrence coverage"));
        }
    }
    let mut samples = Vec::with_capacity(outcomes.len());
    for (episode, (outcome, evidence_digest)) in outcomes {
        let decision = decisions
            .get(&episode)
            .ok_or(TerminalCellError::Unsupported("orphan outcome"))?;
        samples.push(TabularOperatorSampleV1 {
            sample_id: outcome.record_id,
            sensor_id: match &sensors {
                TerminalSensors::Constant => profile.sensor_id.clone(),
                TerminalSensors::ByReceipt(grid)
                | TerminalSensors::ByOccurrence(grid)
                | TerminalSensors::Executable(grid) => grid
                    .get(&decision.candidate_completeness_digest)
                    .ok_or(TerminalCellError::Unsupported("undeclared terminal state"))?
                    .clone(),
            },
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
    let by_occurrence = matches!(&sensors, TerminalSensors::ByOccurrence(_));
    let sensor_ids = match sensors {
        TerminalSensors::Constant => vec![profile.sensor_id],
        TerminalSensors::ByReceipt(grid)
        | TerminalSensors::ByOccurrence(grid)
        | TerminalSensors::Executable(grid) => {
            let mut bound = if executable {
                b"hepta.terminal-cell.profile.v4.executable-abstain-reserved".to_vec()
            } else if by_occurrence {
                b"hepta.terminal-cell.profile.v3.occurrences".to_vec()
            } else {
                b"hepta.terminal-cell.profile.v2.partition".to_vec()
            };
            bound.extend_from_slice(Digest32::of_bytes(&bytes).as_array());
            bound.extend_from_slice(&(grid.len() as u64).to_be_bytes());
            for (key, sensor) in &grid {
                bound.extend_from_slice(key.as_array());
                bound.extend_from_slice(&(sensor.as_str().len() as u64).to_be_bytes());
                bound.extend_from_slice(sensor.as_str().as_bytes());
            }
            bytes = bound;
            if by_occurrence || executable {
                grid.into_values()
                    .collect::<BTreeSet<_>>()
                    .into_iter()
                    .collect()
            } else {
                grid.into_values().collect()
            }
        }
    };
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
        sensor_ids,
        action_ids: profile.action_ids,
        samples,
    };
    Ok(FrozenTerminalCellV1 {
        plan,
        dataset: dataset.clone(),
        frozen_at: now,
        witnessed_prefix: None,
    })
}

pub fn fit_terminal_cell_from_owner_v1(
    owner: &LedgerWriter,
    frozen: FrozenTerminalCellV1,
    now: u64,
) -> Result<TabularOperatorArtifactV1, TerminalCellError> {
    if now < frozen.frozen_at {
        return Err(TerminalCellError::Unsupported(
            "fit predates dataset freeze",
        ));
    }
    // Correction or withdrawal between freeze and fitting
    // rejects the candidate rather than quietly training on a stale dataset.
    if let Some(prefix) = frozen.witnessed_prefix_v4() {
        prefix.read_records(owner, &frozen.dataset, now)?;
    } else {
        owner.revalidate_dataset_snapshot(&frozen.dataset, now)?;
    }
    fit_tabular_operator_strict_v2(frozen.plan).map_err(TerminalCellError::Fit)
}
