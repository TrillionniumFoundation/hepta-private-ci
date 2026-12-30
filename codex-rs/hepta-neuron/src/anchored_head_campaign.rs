//! Candidate snapshots for one fixed-prior readout objective across generations.
//!
//! Observation contracts stay pinned to the original anchor generation. Emitted
//! heads advance separately; their weights never become the next solver prior.
//! Removing all partitions restores the anchor parameters at a new generation.
//! This removes this campaign's readout contribution, not information already in
//! its encoder or anchor. Hosts still own permission, evaluation, durable CAS,
//! publication and withdrawal of previously published artifacts.

use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AnchoredHeadPriorV1;
use crate::AnchoredHeadRidgeErrorV1;
use crate::AnchoredHeadSolutionV1;
use crate::CellHeadError;
use crate::CellHeadLearningDeclarationV1;
use crate::CellHeadV1;
use crate::HeadStatisticsPartitionRemovalV1;
use crate::HeadStatisticsPartitionV1;
use crate::HeadStatisticsWindowErrorV1;
use crate::HeadStatisticsWindowV1;
use crate::anchored_head_ridge_objective_v1;
use crate::canonical_cell_head_digest_v1;
use crate::solve_anchored_head_ridge_v1;

/// Separate lifetime displacement from the size of an individual transition.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AnchoredHeadCampaignLimitsV1 {
    pub maximum_partitions: usize,
    pub maximum_anchor_delta_l2_q24: u64,
    pub maximum_step_delta_l2_q24: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AnchoredHeadCampaignErrorV1 {
    InvalidDeclaration,
    ContractMismatch,
    StaleCampaign,
    GenerationOverflow,
    StepBudget,
    Window(HeadStatisticsWindowErrorV1),
    Ridge(AnchoredHeadRidgeErrorV1),
    Head(CellHeadError),
}

impl fmt::Display for AnchoredHeadCampaignErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for AnchoredHeadCampaignErrorV1 {}

/// Immutable candidate state, never an assertion that its head was adopted.
///
/// The host must bind the exact anchor declaration to its semantic owner and
/// retain this state alongside the actually adopted head. A returned digest is
/// an identity, not authorization. Old single-step ridge payloads do not encode
/// this cross-generation objective and must not be used as its publication API.
#[derive(Clone, Debug, PartialEq)]
pub struct AnchoredCellHeadCampaignV1 {
    anchor: CellHeadV1,
    declaration: CellHeadLearningDeclarationV1,
    prior: AnchoredHeadPriorV1,
    limits: AnchoredHeadCampaignLimitsV1,
    window: HeadStatisticsWindowV1,
    head: CellHeadV1,
    solution: Option<AnchoredHeadSolutionV1>,
    step_squared_l2_q48: u128,
    parent_digest: Digest32,
    digest: Digest32,
}

impl AnchoredCellHeadCampaignV1 {
    pub fn new(
        campaign_id: StableId,
        anchor: CellHeadV1,
        declaration: CellHeadLearningDeclarationV1,
        lambda_q24: i64,
        limits: AnchoredHeadCampaignLimitsV1,
    ) -> Result<Self, AnchoredHeadCampaignErrorV1> {
        use AnchoredHeadCampaignErrorV1 as E;
        if declaration.semantic_owner_record_digest.is_zero()
            || declaration.source_head_digest != anchor.head_digest()
        {
            return Err(E::InvalidDeclaration);
        }
        declaration
            .contract
            .require_head(&anchor)
            .map_err(|_| E::ContractMismatch)?;
        let prior = AnchoredHeadPriorV1::from_cell_head(
            &anchor,
            declaration.contract.action_ids.clone(),
            lambda_q24,
        )
        .map_err(E::Ridge)?;
        if declaration.contract.prior_digest != prior.digest()
            || declaration.contract.objective_digest != anchored_head_ridge_objective_v1()
        {
            return Err(E::ContractMismatch);
        }
        let window = HeadStatisticsWindowV1::new(
            campaign_id,
            declaration.contract.clone(),
            limits.maximum_partitions,
        )
        .map_err(E::Window)?;
        let mut value = Self {
            head: anchor.clone(),
            anchor,
            declaration,
            prior,
            limits,
            window,
            solution: None,
            step_squared_l2_q48: 0,
            parent_digest: Digest32::ZERO,
            digest: Digest32::ZERO,
        };
        value.digest = value.compute_digest();
        Ok(value)
    }

    /// Prepare a whole-partition revision against this exact candidate state.
    ///
    /// For every retained union, solve once against the original numerical prior.
    /// A repeated union gives the same parameters, even after intermediate edits.
    /// Empty unions restore that prior without constructing fake training rows.
    /// Both trust budgets also apply to removals. A rejected removal leaves this
    /// value unchanged; a host handling revoked permission must separately stop
    /// serving the affected old head, not interpret failure as continued consent.
    pub fn revise(
        &self,
        expected_campaign_digest: Digest32,
        removals: &[HeadStatisticsPartitionRemovalV1],
        additions: &[HeadStatisticsPartitionV1],
    ) -> Result<Self, AnchoredHeadCampaignErrorV1> {
        use AnchoredHeadCampaignErrorV1 as E;
        if expected_campaign_digest != self.digest {
            return Err(E::StaleCampaign);
        }
        let generation = self
            .head
            .generation()
            .get()
            .checked_add(1)
            .and_then(|value| Generation::new(value).ok())
            .ok_or(E::GenerationOverflow)?;
        let window = self
            .window
            .revise(self.window.digest(), removals, additions)
            .map_err(E::Window)?;
        let solution = window
            .statistics()
            .map(|statistics| {
                solve_anchored_head_ridge_v1(
                    statistics,
                    &self.prior,
                    self.limits.maximum_anchor_delta_l2_q24,
                )
            })
            .transpose()
            .map_err(E::Ridge)?;
        let mut weights = self.anchor.weights_q24().to_vec();
        let mut bias = self.anchor.bias_q24().to_vec();
        let width = self.anchor.input_width();
        if let Some(solution) = &solution {
            for (action, parameters) in solution
                .action_parameters_q24
                .chunks_exact(width + 1)
                .enumerate()
            {
                weights[action * width..(action + 1) * width]
                    .copy_from_slice(&parameters[..width]);
                bias[action] = parameters[width];
            }
        }
        // All represented parameters are bounded by 8*2^24, and the accepted
        // contract has <=64 features and <=16 actions. This sum fits u128.
        let step_squared_l2_q48 = weights
            .iter()
            .chain(&bias)
            .zip(self.head.weights_q24().iter().chain(self.head.bias_q24()))
            .map(|(new, old)| (i128::from(*new) - i128::from(*old)).unsigned_abs().pow(2))
            .sum::<u128>();
        if step_squared_l2_q48 > u128::from(self.limits.maximum_step_delta_l2_q24).pow(2)
        {
            return Err(E::StepBudget);
        }
        let head_digest = canonical_cell_head_digest_v1(
            self.anchor.cell_id(),
            generation,
            self.anchor.encoder_digest(),
            width,
            self.anchor.action_width(),
            &weights,
            &bias,
            self.anchor.abstain_threshold_q24(),
        );
        let head = CellHeadV1::new(
            self.anchor.cell_id().clone(),
            generation,
            self.anchor.encoder_digest(),
            head_digest,
            width,
            self.anchor.action_width(),
            weights,
            bias,
            self.anchor.abstain_threshold_q24(),
        )
        .map_err(E::Head)?;
        let mut next = Self {
            anchor: self.anchor.clone(),
            declaration: self.declaration.clone(),
            prior: self.prior.clone(),
            limits: self.limits,
            window,
            head,
            solution,
            step_squared_l2_q48,
            parent_digest: self.digest,
            digest: Digest32::ZERO,
        };
        next.digest = next.compute_digest();
        Ok(next)
    }

    pub fn anchor_head(&self) -> &CellHeadV1 {
        &self.anchor
    }
    pub fn lambda_q24(&self) -> i64 {
        self.prior.lambda_q24()
    }
    pub fn limits(&self) -> AnchoredHeadCampaignLimitsV1 {
        self.limits
    }

    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }
    pub fn anchor_declaration(&self) -> &CellHeadLearningDeclarationV1 {
        &self.declaration
    }
    pub fn window(&self) -> &HeadStatisticsWindowV1 {
        &self.window
    }
    /// None means the exact anchor parameters, not a numerical solver failure.
    pub fn solution(&self) -> Option<&AnchoredHeadSolutionV1> {
        self.solution.as_ref()
    }
    pub fn step_squared_l2_q48(&self) -> u128 {
        self.step_squared_l2_q48
    }
    pub fn parent_digest(&self) -> Digest32 {
        self.parent_digest
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    fn compute_digest(&self) -> Digest32 {
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.cell-head.fixed-anchor-campaign.v1\0");
        for pin in [
            self.anchor.head_digest(),
            self.declaration.semantic_owner_record_digest,
            self.window.digest(),
            self.head.head_digest(),
            self.parent_digest,
        ] {
            digest.update(pin.as_array());
        }
        digest.update(&self.limits.maximum_anchor_delta_l2_q24.to_be_bytes());
        digest.update(&self.limits.maximum_step_delta_l2_q24.to_be_bytes());
        digest.update(&self.step_squared_l2_q48.to_be_bytes());
        match &self.solution {
            Some(solution) => {
                digest.update(&[1]);
                digest.update(solution.candidate_digest.as_array());
            }
            None => digest.update(&[0]),
        }
        digest.finish()
    }
}

#[cfg(test)]
#[path = "anchored_head_campaign_tests.rs"]
pub(crate) mod tests;
