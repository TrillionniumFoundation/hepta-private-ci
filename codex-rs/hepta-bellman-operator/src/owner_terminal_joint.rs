//! Owner-derived CE of completed terminal observations, in their original units.
//! This statistical target adds no fees or continuation. Its internal boundary
//! marker is not an observed next state, decoder completion, STOP or budget reset.
//! Immutable candidates remain qualification-only; shared-source permission and
//! any daemon/artifact adoption still belong to their existing owners.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::FrozenTerminalCellV1;
use crate::FrozenJointEntropicTargetV1;
use crate::JointEntropicError;
use crate::JointEntropicEstimateV1;
use crate::JointWorldModelV1;
use crate::WorkControlError;
use crate::WorkControlV1;
use crate::WorldModelError;
use crate::WorldModelSampleV1;
use crate::evaluate_joint_entropic_controlled_v1;
use crate::fit_joint_transition_model_controlled_v1;
use crate::push_id;

#[path = "owner_terminal_numeric.rs"]
mod numeric;
pub use numeric::OwnerTerminalNumericObservationV1;

const SCHEME: &str = "owner-terminal.observed-unit-value.empirical-count-ce.v1";

/// Original owner events, paired by episode rather than record order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct OwnerTerminalPairV1 {
    pub episode_id: StableId,
    pub decision_record_id: StableId,
    pub decision_event_digest: Digest32,
    pub outcome_record_id: StableId,
    pub outcome_event_digest: Digest32,
}

/// No public row, model or continuation constructor can manufacture this type.
#[derive(Clone, Debug)]
pub struct FrozenOwnerTerminalJointV1 {
    frozen: FrozenTerminalCellV1,
    model: JointWorldModelV1,
    target: FrozenJointEntropicTargetV1,
    state_id: StableId,
    terminal_boundary_id: StableId,
    pairs: Vec<OwnerTerminalPairV1>,
    binding_digest: Digest32,
    fitted_at: u64,
}

impl FrozenOwnerTerminalJointV1 {
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        self.frozen.dataset()
    }
}

/// Detached inspection result; never accepted back as a fitted owner capability.
#[derive(Clone, Debug, PartialEq)]
pub struct OwnerTerminalJointEstimateV1 {
    pub scheme: &'static str,
    pub owner_binding_digest: Digest32,
    pub terminal_boundary_id: StableId,
    /// Only the queried action's original Decision/Outcome pairs.
    pub source_pairs: Vec<OwnerTerminalPairV1>,
    pub estimate: JointEntropicEstimateV1,
    pub evaluated_at: u64,
    pub output_digest: Digest32,
}

#[derive(Debug)]
pub enum OwnerTerminalJointError {
    Ledger(ProductionLedgerError),
    WorldModel(WorldModelError),
    Entropic(JointEntropicError),
    WorkControl(WorkControlError),
    Unsupported(&'static str),
}
impl fmt::Display for OwnerTerminalJointError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for OwnerTerminalJointError {}

/// Reuse the actual owner freeze, preserve original pairing and fit count/N.
/// Work admission covers source rows, sample mapping and joint fit rows/groups.
/// The same deadline/cancellation is checked inside each phase; these structural
/// units are not CPU instructions or a bound on owner I/O latency.
pub fn fit_terminal_joint_from_owner_v1(
    owner: &LedgerWriter,
    frozen: FrozenTerminalCellV1,
    eta: f64,
    now: u64,
    control: &WorkControlV1,
) -> Result<FrozenOwnerTerminalJointV1, OwnerTerminalJointError> {
    let work = (frozen.dataset.snapshot.source_record_digests.len()
        + 2 * frozen.plan.samples.len()
        + frozen.plan.action_ids.len()) as u64;
    admit(control, work)?;
    if now < frozen.frozen_at {
        return Err(OwnerTerminalJointError::Unsupported("fit predates freeze"));
    }
    if !eta.is_finite() || eta <= 0.0 {
        return Err(OwnerTerminalJointError::Entropic(
            JointEntropicError::InvalidEta,
        ));
    }
    let terminal_boundary_id = StableId::new("owner-terminal-boundary-v1".to_owned())
        .map_err(|_| OwnerTerminalJointError::Unsupported("terminal boundary id"))?;
    let state_id = frozen
        .plan
        .sensor_ids
        .first()
        .cloned()
        .filter(|state| frozen.plan.sensor_ids.len() == 1 && *state != terminal_boundary_id)
        .ok_or(OwnerTerminalJointError::Unsupported(
            "constant state profile",
        ))?;
    let records = owner
        .read_dataset_records(&frozen.dataset, now)
        .map_err(OwnerTerminalJointError::Ledger)?;
    let mut decisions = BTreeMap::new();
    let mut outcomes = BTreeMap::new();
    for (index, record) in records.into_iter().enumerate() {
        control
            .checkpoint((index + 1) as u64)
            .map_err(OwnerTerminalJointError::WorkControl)?;
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV2(value) => {
                if decisions
                    .insert(value.episode_id.clone(), (value, record.event_digest))
                    .is_some()
                {
                    return Err(OwnerTerminalJointError::Unsupported(
                        "duplicate owner decision",
                    ));
                }
            }
            LedgerEvent::AuthenticatedOutcomeV2(value)
                if outcomes
                    .insert(value.record_id.clone(), (value, record.event_digest))
                    .is_some() =>
            {
                return Err(OwnerTerminalJointError::Unsupported(
                    "duplicate owner outcome",
                ));
            }
            // Other causal facts remain in the exact dataset; no targets invented.
            _ => {}
        }
    }
    let mut counts: BTreeMap<_, usize> = frozen
        .plan
        .action_ids
        .iter()
        .cloned()
        .map(|action| (action, 0))
        .collect();
    let mut pairs = Vec::with_capacity(frozen.plan.samples.len());
    let mut rows = Vec::with_capacity(frozen.plan.samples.len());
    for sample in &frozen.plan.samples {
        let (outcome, outcome_digest) =
            outcomes
                .get(&sample.sample_id)
                .ok_or(OwnerTerminalJointError::Unsupported(
                    "missing owner outcome",
                ))?;
        let (decision, decision_digest) =
            decisions
                .get(&outcome.episode_id)
                .ok_or(OwnerTerminalJointError::Unsupported(
                    "missing paired owner decision",
                ))?;
        let value = outcome.value.ok_or(OwnerTerminalJointError::Unsupported(
            "missing terminal value",
        ))?;
        if *outcome_digest != sample.evidence_digest
            || value != sample.target
            || decision.selected_candidate_id != sample.action_id
            || sample.sensor_id != state_id
        {
            return Err(OwnerTerminalJointError::Unsupported("owner sample binding"));
        }
        if !(-FixedQ32::ONE.raw()..=FixedQ32::ONE.raw()).contains(&value.raw()) {
            return Err(OwnerTerminalJointError::WorldModel(
                WorldModelError::InvalidOutcome,
            ));
        }
        *counts.get_mut(&decision.selected_candidate_id).ok_or(
            OwnerTerminalJointError::Unsupported("action outside frozen profile"),
        )? += 1;
        pairs.push(OwnerTerminalPairV1 {
            episode_id: outcome.episode_id.clone(),
            decision_record_id: decision.record_id.clone(),
            decision_event_digest: *decision_digest,
            outcome_record_id: outcome.record_id.clone(),
            outcome_event_digest: *outcome_digest,
        });
        rows.push(WorldModelSampleV1 {
            sample_id: outcome.record_id.clone(),
            state_id: state_id.clone(),
            action_id: decision.selected_candidate_id.clone(),
            next_state_id: terminal_boundary_id.clone(),
            outcome: value,
            evidence_digest: *outcome_digest,
        });
        control
            .checkpoint((frozen.dataset.snapshot.source_record_digests.len() + rows.len()) as u64)
            .map_err(OwnerTerminalJointError::WorkControl)?;
    }
    if counts
        .values()
        .any(|count| *count < frozen.plan.minimum_samples_per_cell)
    {
        return Err(OwnerTerminalJointError::Unsupported(
            "minimum samples per action",
        ));
    }
    pairs.sort_by(|left, right| left.outcome_record_id.cmp(&right.outcome_record_id));
    let mut contract = SCHEME.as_bytes().to_vec();
    for digest in [
        frozen.plan.objective_digest,
        frozen.plan.dataset_digest,
        frozen.plan.sensor_core_digest,
        frozen.plan.training_profile_digest,
    ] {
        contract.extend_from_slice(digest.as_array());
    }
    push_id(&mut contract, &state_id);
    push_id(&mut contract, &terminal_boundary_id);
    let contract_digest = Digest32::of_bytes(&contract);
    let target = FrozenJointEntropicTargetV1::new(
        StableId::new("owner-terminal-observed-ce-target-v1".to_owned())
            .map_err(|_| OwnerTerminalJointError::Unsupported("terminal target id"))?,
        contract_digest,
        eta,
        vec![(terminal_boundary_id.clone(), 0.0)],
    )
    .map_err(OwnerTerminalJointError::Entropic)?;
    let model = fit_joint_transition_model_controlled_v1(
        frozen.plan.artifact_id.clone(),
        frozen.plan.dataset_digest,
        rows,
        control,
    )
    .map_err(OwnerTerminalJointError::WorldModel)?;
    let mut binding = b"hepta.owner-terminal-joint.binding.v1".to_vec();
    binding.extend_from_slice(contract_digest.as_array());
    binding.extend_from_slice(pair_digest(&pairs).as_array());
    push_id(&mut binding, &frozen.plan.artifact_id);
    push_id(&mut binding, &frozen.plan.producer_id);
    for word in [
        frozen.plan.generation.get(),
        frozen.plan.minimum_samples_per_cell as u64,
        frozen.frozen_at,
        now,
        eta.to_bits(),
    ] {
        binding.extend_from_slice(&word.to_be_bytes());
    }
    owner
        .revalidate_dataset_snapshot(&frozen.dataset, now)
        .map_err(OwnerTerminalJointError::Ledger)?;
    control
        .checkpoint(work)
        .map_err(OwnerTerminalJointError::WorkControl)?;
    Ok(FrozenOwnerTerminalJointV1 {
        frozen,
        model,
        target,
        state_id,
        terminal_boundary_id,
        pairs,
        binding_digest: Digest32::of_bytes(&binding),
        fitted_at: now,
    })
}

/// Revalidate owner sources at every use. No caller continuation or prediction.
/// The declared target is observed terminal value only; no global fee/STOP claim.
pub fn evaluate_terminal_joint_from_owner_v1(
    owner: &LedgerWriter,
    candidate: &FrozenOwnerTerminalJointV1,
    action: &StableId,
    now: u64,
    control: &WorkControlV1,
) -> Result<OwnerTerminalJointEstimateV1, OwnerTerminalJointError> {
    let work = (candidate
        .frozen
        .dataset
        .snapshot
        .source_record_digests
        .len()
        + 4 * candidate.frozen.plan.samples.len()) as u64;
    admit(control, work)?;
    if now < candidate.fitted_at {
        return Err(OwnerTerminalJointError::Unsupported(
            "evaluation predates fit",
        ));
    }
    owner
        .revalidate_dataset_snapshot(candidate.dataset(), now)
        .map_err(OwnerTerminalJointError::Ledger)?;
    let estimate = evaluate_joint_entropic_controlled_v1(
        &candidate.model,
        &candidate.state_id,
        action,
        &candidate.target,
        control,
    )
    .map_err(OwnerTerminalJointError::Entropic)?;
    let selected: BTreeSet<_> = estimate
        .source
        .atoms
        .iter()
        .flat_map(|atom| atom.sources.iter().map(|source| source.sample_id.clone()))
        .collect();
    let source_pairs: Vec<_> = candidate
        .pairs
        .iter()
        .filter(|pair| selected.contains(&pair.outcome_record_id))
        .cloned()
        .collect();
    if selected.len() != estimate.source.sample_count as usize
        || source_pairs.len() != selected.len()
    {
        return Err(OwnerTerminalJointError::Unsupported(
            "selected owner pair coverage",
        ));
    }
    let mut bytes = b"hepta.owner-terminal-joint.estimate.v1".to_vec();
    bytes.extend_from_slice(candidate.binding_digest.as_array());
    bytes.extend_from_slice(estimate.output_digest.as_array());
    bytes.extend_from_slice(pair_digest(&source_pairs).as_array());
    bytes.extend_from_slice(&now.to_be_bytes());
    owner
        .revalidate_dataset_snapshot(candidate.dataset(), now)
        .map_err(OwnerTerminalJointError::Ledger)?;
    control
        .checkpoint(work)
        .map_err(OwnerTerminalJointError::WorkControl)?;
    Ok(OwnerTerminalJointEstimateV1 {
        scheme: SCHEME,
        owner_binding_digest: candidate.binding_digest,
        terminal_boundary_id: candidate.terminal_boundary_id.clone(),
        source_pairs,
        estimate,
        evaluated_at: now,
        output_digest: Digest32::of_bytes(&bytes),
    })
}

fn admit(control: &WorkControlV1, work: u64) -> Result<(), OwnerTerminalJointError> {
    control
        .checkpoint(/*completed_operations*/ 0)
        .map_err(OwnerTerminalJointError::WorkControl)?;
    if work > control.max_operations() {
        return Err(OwnerTerminalJointError::WorkControl(
            WorkControlError::OperationBudgetExceeded,
        ));
    }
    Ok(())
}

fn pair_digest(pairs: &[OwnerTerminalPairV1]) -> Digest32 {
    let mut bytes = b"hepta.owner-terminal-joint.original-pairs.v1".to_vec();
    bytes.extend_from_slice(&(pairs.len() as u64).to_be_bytes());
    for pair in pairs {
        for id in [
            &pair.episode_id,
            &pair.decision_record_id,
            &pair.outcome_record_id,
        ] {
            push_id(&mut bytes, id);
        }
        bytes.extend_from_slice(pair.decision_event_digest.as_array());
        bytes.extend_from_slice(pair.outcome_event_digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "owner_terminal_joint_tests.rs"]
mod tests;
