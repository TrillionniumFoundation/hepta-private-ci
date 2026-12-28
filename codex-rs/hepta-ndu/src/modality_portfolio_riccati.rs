//! Explicit alternative objective at the original complete-table owner boundary.
//! This pure evaluator does not dispatch, authenticate a law, or complete a service.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::modality_portfolio::ActionV1;
use crate::modality_portfolio::ActionValueV1;
use crate::modality_portfolio::PolicyV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;
use crate::riccati_common_clock::RICCATI_MAX_ATOMS_V1;
use crate::riccati_common_clock::RiccatiContextV1;
use crate::riccati_common_clock::RiccatiErrorV1;
use crate::riccati_common_clock::RiccatiServiceReceiptV1;
use crate::riccati_common_clock::RiccatiServiceV1;
use crate::riccati_common_clock::evaluate_riccati_common_clock_v1;
use crate::riccati_common_clock::riccati_common_clock_profile_digest_v1;

const MAX_MILLIS: u64 = 2_000;
const MAX_UNITS: u64 = 5 * (RICCATI_MAX_ATOMS_V1 as u64 + 40 + 2);

/// Rows use the ORIGINAL owner order: Emit, text, audio, image, video.
/// Every eligible action must have a complete conditional partition of the SAME
/// context.world_mask. Ineligible rows must be None. P is not this output array.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiActionTableV1 {
    pub snapshot: SnapshotV1,
    pub context: RiccatiContextV1,
    pub services: [Option<RiccatiServiceV1>; 5],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiChoiceReceiptV1 {
    pub profile_digest: Digest32,
    pub table_digest: Digest32,
    pub source_query_digest: Digest32,
    pub selected_index: u8,
    pub eligible_mask: u8,
    pub before: SnapshotV1,
    pub pending: SnapshotV1,
    pub services: [Option<RiccatiServiceReceiptV1>; 5],
    pub structural_work_units: u64,
    pub authority: AuthorityPosture,
}

#[derive(Debug)]
pub enum RiccatiChoiceErrorV1 {
    Owner(PortfolioError),
    Service(RiccatiErrorV1),
    Control(WorkControlError),
    CompleteMenu,
    AmbiguousIntervals,
    OwnerSelectionMismatch,
}

impl fmt::Display for RiccatiChoiceErrorV1 {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}
impl Error for RiccatiChoiceErrorV1 {}
impl From<PortfolioError> for RiccatiChoiceErrorV1 {
    fn from(error: PortfolioError) -> Self {
        Self::Owner(error)
    }
}

/// Candidate construction and all checks happen on a clone. A failed bound,
/// partial menu or overlapping value intervals leaves the original owner intact.
/// Fees/clock here bind the DECLARED continuation law, not measured host work.
/// The caller retains the full cumulative-cost ledger and advances its clock
/// only after actual completion; a selected pending snapshot is not such evidence.
pub(crate) fn choose_riccati_common_clock_v1(
    owner: &mut SessionV1,
    expected: SnapshotV1,
    table: &RiccatiActionTableV1,
) -> Result<RiccatiChoiceReceiptV1, RiccatiChoiceErrorV1> {
    if table.snapshot != expected {
        return Err(RiccatiChoiceErrorV1::Owner(
            PortfolioError::SnapshotMismatch,
        ));
    }
    let (control, _) =
        WorkControlV1::new(MAX_MILLIS, MAX_UNITS).map_err(RiccatiChoiceErrorV1::Control)?;
    let mut trial = owner.clone();
    let mut receipts: [Option<RiccatiServiceReceiptV1>; 5] = std::array::from_fn(|_| None);
    let mut units = 0;
    let mut winner = None;
    let mut mask = 0_u8;
    let mut query = None;
    let mut digest = None;
    let (selected, pending) = trial.choose_joint_v1(
        expected,
        |config, snapshot, menu| -> Result<[ActionValueV1; 5], RiccatiChoiceErrorV1> {
            control
                .checkpoint(MAX_UNITS)
                .map_err(RiccatiChoiceErrorV1::Control)?;
            if menu
                .iter()
                .zip(&table.services)
                .any(|(m, row)| m.eligible != row.is_some())
            {
                return Err(RiccatiChoiceErrorV1::CompleteMenu);
            }
            for (index, row) in table.services.iter().enumerate() {
                if let Some(service) = row {
                    let receipt = evaluate_riccati_common_clock_v1(&table.context, service)
                        .map_err(RiccatiChoiceErrorV1::Service)?;
                    units += u64::from(receipt.atoms) + u64::from(receipt.series_terms) + 2;
                    mask |= 1_u8 << index;
                    receipts[index] = Some(receipt);
                    control
                        .checkpoint(units)
                        .map_err(RiccatiChoiceErrorV1::Control)?;
                }
            }
            for (index, candidate) in receipts.iter().enumerate() {
                if let Some(candidate) = candidate {
                    let separated = receipts.iter().enumerate().all(|(other_index, other)| {
                        other_index == index
                            || other
                                .as_ref()
                                .is_none_or(|other| candidate.value.lower > other.value.upper)
                    });
                    if separated && winner.replace(index).is_some() {
                        return Err(RiccatiChoiceErrorV1::AmbiguousIntervals);
                    }
                }
            }
            let _ = winner.ok_or(RiccatiChoiceErrorV1::AmbiguousIntervals)?;
            let mut bytes = b"hepta.mp1.riccati-common-clock.table.v1\0".to_vec();
            bytes.extend_from_slice(riccati_common_clock_profile_digest_v1().as_array());
            bytes.extend_from_slice(config.q_digest.as_array());
            bytes.extend_from_slice(&config.q_index.to_be_bytes());
            for d in config.latent_digests {
                bytes.extend_from_slice(d.as_array());
            }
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
            for count in snapshot.counts {
                bytes.extend_from_slice(&count.to_be_bytes());
            }
            for d in snapshot.latent_digests {
                bytes.extend_from_slice(d.as_array());
            }
            bytes.push(mask);
            for (menu_row, result) in menu.iter().zip(&receipts) {
                bytes.extend_from_slice(&menu_row.cost_macs.to_be_bytes());
                if let Some(result) = result {
                    bytes.extend_from_slice(result.evidence_digest.as_array());
                }
            }
            query = Some(config.q_digest);
            digest = Some(Digest32::of_bytes(&bytes));
            // Every endpoint is a Q32 integer in [-4,0], exactly representable
            // as f64. One strict tick exceeds the ORIGINAL owner's 1e-12 tie band.
            Ok(std::array::from_fn(|index| ActionValueV1 {
                action: menu[index].action,
                value: receipts[index]
                    .as_ref()
                    .map_or(0.0, |r| r.value.lower.raw() as f64 / (1_u64 << 32) as f64),
                cost_macs: menu[index].cost_macs,
            }))
        },
    )?;
    let selected_index = match selected.action {
        ActionV1::Emit => 0,
        ActionV1::Refine(modality) => 1 + modality as usize,
    };
    if Some(selected_index) != winner {
        return Err(RiccatiChoiceErrorV1::OwnerSelectionMismatch);
    }
    let result = RiccatiChoiceReceiptV1 {
        profile_digest: riccati_common_clock_profile_digest_v1(),
        table_digest: digest.ok_or(RiccatiChoiceErrorV1::OwnerSelectionMismatch)?,
        source_query_digest: query.ok_or(RiccatiChoiceErrorV1::OwnerSelectionMismatch)?,
        selected_index: selected_index as u8,
        eligible_mask: mask,
        before: expected,
        pending,
        services: receipts,
        structural_work_units: units,
        authority: AuthorityPosture::DENY_ALL,
    };
    *owner = trial;
    Ok(result)
}

#[cfg(test)]
#[path = "modality_portfolio_riccati_tests.rs"]
mod tests;
