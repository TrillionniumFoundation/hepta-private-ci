//! Complete MP1 menu from one immutable joint model and original integer counts.
//! Terminal-cost Riccati is separate from the fixed-eta entropic wire.
//! A declaration of model/state semantics is not a natural decoder observation.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::JointCountedErrorV1;
use crate::JointCountedReceiptV1;
use crate::JointCountedRequestV1;
use crate::counted_riccati_profile_digest_v1;
use crate::episode_work_meter::WorkMeter;
use crate::modality_portfolio::ActionV1;
use crate::modality_portfolio::ActionValueV1;
use crate::modality_portfolio::PolicyV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;
use crate::riccati_common_clock::evaluate_joint_counted_riccati_metered_v1;

/// Fixed order: Emit, Refine(text), Refine(audio), Refine(image), Refine(video).
/// The caller authenticates the semantic assignment when constructing the map.
/// A ledger owns this immutable map for its whole session.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedPortfolioActionMapV1 {
    ids: [StableId; 5],
    digest: Digest32,
}

impl CountedPortfolioActionMapV1 {
    pub fn new(ids: [StableId; 5]) -> Result<Self, CountedPortfolioErrorV1> {
        if ids.iter().enumerate().any(|(i, id)| ids[..i].contains(id)) {
            return Err(CountedPortfolioErrorV1::Binding);
        }
        let mut bytes = b"hepta.mp1.counted-action-map.v1\0".to_vec();
        for id in &ids {
            bytes.extend_from_slice(&(id.as_str().len() as u32).to_be_bytes());
            bytes.extend_from_slice(id.as_str().as_bytes());
        }
        Ok(Self {
            ids,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    pub fn ids(&self) -> &[StableId; 5] {
        &self.ids
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

/// One observable decision boundary, common to every eligible row.
/// Only the per-action estimate digest and service may vary between rows.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedPortfolioContextV1 {
    pub model_id: StableId,
    pub dataset_digest: Digest32,
    pub model_digest: Digest32,
    pub state_id: StableId,
    pub objective_digest: Digest32,
    pub units_digest: Digest32,
    pub continuation_digest: Digest32,
    pub preference_digest: Digest32,
    pub preference_axes_q32: [FixedQ32; 2],
    pub clock: u8,
    pub deadline: u8,
    pub accumulated_cost_q32: FixedQ32,
}

impl CountedPortfolioContextV1 {
    fn matches(&self, row: &JointCountedRequestV1) -> bool {
        let c = &row.context;
        row.model_id == self.model_id
            && row.dataset_digest == self.dataset_digest
            && row.state_id == self.state_id
            && c.source_counts_digest == self.model_digest
            && c.objective_digest == self.objective_digest
            && c.units_digest == self.units_digest
            && c.continuation_digest == self.continuation_digest
            && c.preference_digest == self.preference_digest
            && c.preference_axes_q32 == self.preference_axes_q32
            && c.clock == self.clock
            && c.deadline == self.deadline
            && c.accumulated_cost_q32 == self.accumulated_cost_q32
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedPortfolioTableV1 {
    pub snapshot: SnapshotV1,
    pub query_digest: Digest32,
    pub context: CountedPortfolioContextV1,
    pub rows: [Option<JointCountedRequestV1>; 5],
}

/// Retained on failure as well as success. Units are conservative structural
/// charges, not measured hardware instructions, wall time, or utility fees.
/// A failed attempted row can have charged work without a completed receipt.
#[derive(Debug)]
pub struct CountedPortfolioWorkV1 {
    pub cumulative_units: u64,
    pub attempted_mask: u8,
    pub completed_mask: u8,
    pub rows: [Option<JointCountedReceiptV1>; 5],
}

impl Default for CountedPortfolioWorkV1 {
    fn default() -> Self {
        Self {
            cumulative_units: 0,
            attempted_mask: 0,
            completed_mask: 0,
            rows: std::array::from_fn(|_| None),
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CountedPortfolioChoiceV1 {
    pub profile_digest: Digest32,
    pub table_digest: Digest32,
    pub action_map_digest: Digest32,
    pub source_query_digest: Digest32,
    pub selected_index: u8,
    pub eligible_mask: u8,
    pub before: SnapshotV1,
    pub pending: SnapshotV1,
    pub charged_work_units: u64,
    pub authority: AuthorityPosture,
}

#[derive(Debug)]
pub enum CountedPortfolioErrorV1 {
    Owner(PortfolioError),
    Joint(JointCountedErrorV1),
    Control(WorkControlError),
    Episode(crate::episode_work::EpisodeWorkFailureV1),
    Binding,
    CompleteMenu,
    ReusedAttempt,
    AmbiguousIntervals,
    SelectionMismatch,
}

impl From<PortfolioError> for CountedPortfolioErrorV1 {
    fn from(error: PortfolioError) -> Self {
        Self::Owner(error)
    }
}
impl fmt::Display for CountedPortfolioErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for CountedPortfolioErrorV1 {}

/// Atomic owner selection; evaluations run on the full original legal menu.
/// No masks or ProbabilityQ32 approximations replace the model's original counts.
/// The caller retains work on Err and charges real costs BEFORE valuing actions.
/// This function does not implement a clock/cost ledger or authenticate a model.
pub(crate) fn choose_counted_portfolio_v1(
    owner: &mut SessionV1,
    expected: SnapshotV1,
    model: &JointWorldModelV1,
    action_map: &CountedPortfolioActionMapV1,
    table: &CountedPortfolioTableV1,
    control: &WorkControlV1,
    work: &mut CountedPortfolioWorkV1,
) -> Result<CountedPortfolioChoiceV1, CountedPortfolioErrorV1> {
    let mut meter = crate::episode_work_meter::LocalWorkMeter::new(control);
    choose_counted_portfolio_metered_v1(owner, expected, model, action_map, table, &mut meter, work)
}

pub(crate) fn choose_counted_portfolio_metered_v1(
    owner: &mut SessionV1,
    expected: SnapshotV1,
    model: &JointWorldModelV1,
    action_map: &CountedPortfolioActionMapV1,
    table: &CountedPortfolioTableV1,
    meter: &mut dyn WorkMeter,
    work: &mut CountedPortfolioWorkV1,
) -> Result<CountedPortfolioChoiceV1, CountedPortfolioErrorV1> {
    if table.snapshot != expected {
        return Err(PortfolioError::SnapshotMismatch.into());
    }
    if work.attempted_mask != 0 || work.completed_mask != 0 || work.rows.iter().any(Option::is_some)
    {
        return Err(CountedPortfolioErrorV1::ReusedAttempt);
    }
    meter
        .checkpoint(work.cumulative_units)
        .map_err(meter_error)?;
    let initial_work = work.cumulative_units;
    let mut trial = owner.clone();
    let mut winner = None;
    let mut eligible_mask = 0;
    let mut table_digest = None;
    let (selected, pending) = trial.choose_joint_v1(
        expected,
        |config, snapshot, menu| -> Result<[ActionValueV1; 5], CountedPortfolioErrorV1> {
            if table.query_digest != config.q_digest || table.query_digest.is_zero() {
                return Err(CountedPortfolioErrorV1::Binding);
            }
            for (i, (entry, row)) in menu.iter().zip(&table.rows).enumerate() {
                if entry.eligible != row.is_some() {
                    return Err(CountedPortfolioErrorV1::CompleteMenu);
                }
                if let Some(row) = row
                    && (row.action_id != action_map.ids[i] || !table.context.matches(row))
                {
                    return Err(CountedPortfolioErrorV1::Binding);
                }
            }
            for (i, row) in table.rows.iter().enumerate() {
                if let Some(row) = row {
                    work.attempted_mask |= 1 << i;
                    let receipt = evaluate_joint_counted_riccati_metered_v1(
                        model,
                        row,
                        meter,
                        &mut work.cumulative_units,
                    )
                    .map_err(CountedPortfolioErrorV1::Joint)?;
                    work.rows[i] = Some(receipt);
                    work.completed_mask |= 1 << i;
                    eligible_mask |= 1 << i;
                }
            }
            for (i, row) in work.rows.iter().enumerate() {
                if let Some(row) = row {
                    let strict = work.rows.iter().enumerate().all(|(j, other)| {
                        i == j
                            || other.as_ref().is_none_or(|other| {
                                row.numeric.value.lower > other.numeric.value.upper
                            })
                    });
                    if strict && winner.replace(i).is_some() {
                        return Err(CountedPortfolioErrorV1::AmbiguousIntervals);
                    }
                }
            }
            let _ = winner.ok_or(CountedPortfolioErrorV1::AmbiguousIntervals)?;
            let mut bytes = b"hepta.mp1.counted-riccati-menu.v1\0".to_vec();
            bytes.extend_from_slice(counted_riccati_profile_digest_v1().as_array());
            bytes.extend_from_slice(action_map.digest.as_array());
            bytes.extend_from_slice(config.q_digest.as_array());
            bytes.extend_from_slice(&config.q_index.to_be_bytes());
            match &config.policy {
                PolicyV1::Adaptive => bytes.extend_from_slice(&[0, 0]),
                PolicyV1::Clean => bytes.extend_from_slice(&[1, 0]),
                PolicyV1::Committed(plan) => {
                    bytes.extend_from_slice(&[2, plan.len() as u8]);
                    bytes.extend(plan.iter().map(|m| *m as u8));
                }
            }
            bytes.extend_from_slice(&snapshot.session_id.to_be_bytes());
            bytes.extend_from_slice(&snapshot.version.to_be_bytes());
            bytes.extend_from_slice(&snapshot.remaining_macs.to_be_bytes());
            for n in snapshot.counts {
                bytes.extend_from_slice(&n.to_be_bytes());
            }
            for digest in snapshot.latent_digests {
                bytes.extend_from_slice(digest.as_array());
            }
            bytes.push(eligible_mask);
            for (menu_row, row) in menu.iter().zip(&work.rows) {
                bytes.extend_from_slice(&menu_row.cost_macs.to_be_bytes());
                if let Some(row) = row {
                    bytes.extend_from_slice(row.numeric.evidence_digest.as_array());
                }
            }
            table_digest = Some(Digest32::of_bytes(&bytes));
            Ok(std::array::from_fn(|i| ActionValueV1 {
                action: menu[i].action,
                cost_macs: menu[i].cost_macs,
                // Q32 endpoints in [-4,0] are exact f64; one tick exceeds 1e-12.
                value: work.rows[i].as_ref().map_or(0.0, |row| {
                    row.numeric.value.lower.raw() as f64 / (1_u64 << 32) as f64
                }),
            }))
        },
    )?;
    let index = match selected.action {
        ActionV1::Emit => 0,
        ActionV1::Refine(m) => 1 + m as usize,
    };
    if winner != Some(index) {
        return Err(CountedPortfolioErrorV1::SelectionMismatch);
    }
    let receipt = CountedPortfolioChoiceV1 {
        profile_digest: counted_riccati_profile_digest_v1(),
        table_digest: table_digest.ok_or(CountedPortfolioErrorV1::SelectionMismatch)?,
        action_map_digest: action_map.digest,
        source_query_digest: table.query_digest,
        selected_index: index as u8,
        eligible_mask,
        before: expected,
        pending,
        charged_work_units: work.cumulative_units - initial_work,
        authority: AuthorityPosture::DENY_ALL,
    };
    *owner = trial;
    Ok(receipt)
}

fn meter_error(error: crate::episode_work_meter::WorkMeterError) -> CountedPortfolioErrorV1 {
    use crate::episode_work_meter::WorkMeterError;
    match error {
        WorkMeterError::Control(error) => CountedPortfolioErrorV1::Control(error),
        WorkMeterError::Arithmetic => {
            CountedPortfolioErrorV1::Joint(JointCountedErrorV1::Arithmetic)
        }
        WorkMeterError::Episode(error) => CountedPortfolioErrorV1::Episode(error),
    }
}

#[cfg(test)]
#[path = "modality_portfolio_counted_tests.rs"]
pub(crate) mod tests;
