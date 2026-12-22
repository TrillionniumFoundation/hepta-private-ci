//! Authority-free DecisionCell adapter for calibrated intuition receipts.
//!
//! `hepta-intuition` owns the calibrated decision kernel and (when used by the
//! host) the authenticated profile/evidence admission.  This module binds the
//! resulting receipt to the shared `CellRoleStepV1` contract.  It deliberately
//! does not load a policy, mutate a route, persist state, or dispatch an action.
//! A target-host owner must supply the policy/evidence binding and the committed
//! successor state digest.

use std::error::Error as StdError;
use std::fmt;
use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::CalibratedIntuitionReceiptV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use crate::CellAdapterContextV1;
use crate::CellRoleAdapterErrorV1;
use crate::CellRoleStepV1;
use crate::adapter_context::digest_bytes;
use crate::adapter_context::step_receipt;
use crate::decision_validation::validate_intuition_receipt;
use crate::decision_validation::selected_propensity;
use crate::decision_validation::digest_propensities;
use crate::decision_validation::digest_disposition;

/// Versioned schema for the typed Decision result and its receipt binding.
pub const DECISION_SCHEMA_V1: &str = "hepta.cell-role.decision.v1";
/// The calibrated policy kernel remains the execution owner.  This adapter is
/// only the role projection and receipt binder.
pub const DECISION_OWNER_MODULE: &str = "hepta-intuition::decide_calibrated_v3";

/// Policy and candidate-set facts supplied by the owner that authenticated the
/// intuition request.  The calibrated receipt intentionally does not duplicate
/// every request field, so these facts are carried as an explicit binding.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionPolicyBindingV1 {
    pub policy_digest: Digest32,
    pub policy_profile_digest: Digest32,
    pub candidate_set_digest: Digest32,
    pub candidate_order_digest: Digest32,
    pub policy_generation: u64,
    pub sequence: u64,
}

impl DecisionPolicyBindingV1 {
    pub fn validate(&self) -> Result<(), DecisionAdapterErrorV1> {
        for (label, digest) in [
            ("policy", self.policy_digest),
            ("policy profile", self.policy_profile_digest),
            ("candidate set", self.candidate_set_digest),
            ("candidate order", self.candidate_order_digest),
        ] {
            if digest.is_zero() {
                return Err(DecisionAdapterErrorV1::EmptyDigest(label));
            }
        }
        Ok(())
    }
}

/// Authentication evidence produced by the host/evaluator boundary.  The
/// adapter binds these digests but never verifies signatures itself; signature
/// verification remains owned by `hepta-intelligence` and the host trust
/// snapshot.  `runtime_payload_digest` is optional so both authenticated V1
/// (profile qualification) and V2 (per-decision observer) evidence can be
/// represented without weakening the binding.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionAuthenticationBindingV1 {
    pub trust_digest: Digest32,
    pub completeness_payload_digest: Digest32,
    pub qualification_payload_digest: Digest32,
    pub runtime_payload_digest: Option<Digest32>,
    pub authentication_digest: Digest32,
}

impl DecisionAuthenticationBindingV1 {
    pub fn validate(&self) -> Result<(), DecisionAdapterErrorV1> {
        for (label, digest) in [
            ("trust", self.trust_digest),
            ("completeness payload", self.completeness_payload_digest),
            ("qualification payload", self.qualification_payload_digest),
            ("authentication", self.authentication_digest),
        ] {
            if digest.is_zero() {
                return Err(DecisionAdapterErrorV1::EmptyDigest(label));
            }
        }
        if let Some(digest) = self.runtime_payload_digest
            && digest.is_zero()
        {
            return Err(DecisionAdapterErrorV1::EmptyDigest("runtime payload"));
        }
        Ok(())
    }
}

/// Facts supplied by the real Decision owner for one invocation.  In
/// particular, the successor state must be a committed/checkpointed state
/// digest from that owner; the adapter never invents it from the predecessor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionExecutionBindingV1 {
    pub policy: DecisionPolicyBindingV1,
    pub authentication: Option<DecisionAuthenticationBindingV1>,
    pub completeness_receipt_digest: Digest32,
    pub state_successor_digest: Digest32,
    pub uncertainty_ppm: u32,
    pub ood_ppm: u32,
}

impl DecisionExecutionBindingV1 {
    pub fn validate(&self) -> Result<(), DecisionAdapterErrorV1> {
        self.policy.validate()?;
        if self.completeness_receipt_digest.is_zero() {
            return Err(DecisionAdapterErrorV1::EmptyDigest("completeness receipt"));
        }
        if self.state_successor_digest.is_zero() {
            return Err(DecisionAdapterErrorV1::EmptyDigest("state successor"));
        }
        if self.uncertainty_ppm > 1_000_000 || self.ood_ppm > 1_000_000 {
            return Err(DecisionAdapterErrorV1::InvalidPpm);
        }
        if let Some(authentication) = &self.authentication {
            authentication.validate()?;
        }
        Ok(())
    }
}

/// Typed output of DecisionCell.  It contains no action capability.  A
/// selected candidate can be converted into an `ActionProposalV1`, but effect
/// execution remains owned by the downstream effect boundary.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionResultV1 {
    pub decision_id: StableId,
    /// Exact calibrated-intuition receipt that was projected.  Keeping this
    /// separate from the derived output digest prevents a caller from
    /// replacing the receipt digest while leaving the visible disposition
    /// fields unchanged.
    pub intuition_receipt_digest: Digest32,
    pub disposition_digest: Digest32,
    pub selected_candidate: Option<StableId>,
    pub selected_propensity_raw_q32: u64,
    pub policy_digest: Digest32,
    pub policy_profile_digest: Digest32,
    pub completeness_receipt_digest: Digest32,
    pub candidate_set_digest: Digest32,
    pub candidate_order_digest: Digest32,
    pub propensity_digest: Digest32,
    pub calibration_artifact_digest: Digest32,
    pub ood_artifact_digest: Digest32,
    pub policy_generation: u64,
    pub sequence: u64,
    pub candidate_count: u32,
    pub abstain_probability_raw_q32: u64,
    pub slow_path_probability_raw_q32: u64,
    pub authentication_digest: Option<Digest32>,
    pub authority: AuthorityPosture,
}

impl DecisionResultV1 {
    pub fn validate(&self) -> Result<(), DecisionAdapterErrorV1> {
        if self.decision_id.as_str().is_empty() {
            return Err(DecisionAdapterErrorV1::EmptyId("decision"));
        }
        for (label, digest) in [
            ("intuition receipt", self.intuition_receipt_digest),
            ("disposition", self.disposition_digest),
            ("policy", self.policy_digest),
            ("policy profile", self.policy_profile_digest),
            ("completeness receipt", self.completeness_receipt_digest),
            ("candidate set", self.candidate_set_digest),
            ("candidate order", self.candidate_order_digest),
            ("propensity", self.propensity_digest),
            ("calibration artifact", self.calibration_artifact_digest),
            ("OOD artifact", self.ood_artifact_digest),
        ] {
            if digest.is_zero() {
                return Err(DecisionAdapterErrorV1::EmptyDigest(label));
            }
        }
        if self.candidate_count == 0 {
            return Err(DecisionAdapterErrorV1::InvalidCandidateSet);
        }
        if let Some(digest) = self.authentication_digest
            && digest.is_zero()
        {
            return Err(DecisionAdapterErrorV1::EmptyDigest("authentication"));
        }
        if self.authority.grants_any() {
            return Err(DecisionAdapterErrorV1::AuthorityGrant);
        }
        Ok(())
    }

    pub fn content_digest(&self) -> Result<Digest32, DecisionAdapterErrorV1> {
        self.validate()?;
        let selected = self
            .selected_candidate
            .as_ref()
            .map_or(&[][..], |candidate| candidate.as_str().as_bytes());
        let authentication = self.authentication_digest.unwrap_or(Digest32::ZERO);
        Ok(digest_bytes(
            DECISION_SCHEMA_V1.as_bytes(),
            &[
                self.decision_id.as_str().as_bytes(),
                self.intuition_receipt_digest.as_array(),
                self.disposition_digest.as_array(),
                selected,
                &self.selected_propensity_raw_q32.to_be_bytes(),
                self.policy_digest.as_array(),
                self.policy_profile_digest.as_array(),
                self.completeness_receipt_digest.as_array(),
                self.candidate_set_digest.as_array(),
                self.candidate_order_digest.as_array(),
                self.propensity_digest.as_array(),
                self.calibration_artifact_digest.as_array(),
                self.ood_artifact_digest.as_array(),
                &self.policy_generation.to_be_bytes(),
                &self.sequence.to_be_bytes(),
                &self.candidate_count.to_be_bytes(),
                &self.abstain_probability_raw_q32.to_be_bytes(),
                &self.slow_path_probability_raw_q32.to_be_bytes(),
                authentication.as_array(),
                &[u8::from(self.authority.grants_any())],
            ],
        ))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum DecisionAdapterErrorV1 {
    Adapter(CellRoleAdapterErrorV1),
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    InvalidPpm,
    InvalidCandidateSet,
    DuplicateCandidate,
    InvalidPropensityDistribution,
    SelectedCandidateMissing,
    AuthorityGrant,
    BindingMismatch(&'static str),
    ReplayMismatch,
}

impl fmt::Display for DecisionAdapterErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for DecisionAdapterErrorV1 {}

impl From<CellRoleAdapterErrorV1> for DecisionAdapterErrorV1 {
    fn from(error: CellRoleAdapterErrorV1) -> Self {
        Self::Adapter(error)
    }
}

/// Projection adapter from the calibrated intuition owner to the shared
/// DecisionCell role receipt.
pub struct DecisionAdapterV1;

impl DecisionAdapterV1 {
    pub const OWNER_MODULE: &'static str = DECISION_OWNER_MODULE;

    pub fn adapt(
        context: &CellAdapterContextV1,
        intuition: &CalibratedIntuitionReceiptV1,
        binding: &DecisionExecutionBindingV1,
    ) -> Result<CellRoleStepV1<DecisionResultV1>, DecisionAdapterErrorV1> {
        context.validate(CellRoleV1::Decision)?;
        binding.validate()?;
        validate_intuition_receipt(intuition, binding)?;

        let propensity_digest = digest_propensities(intuition);
        let disposition_digest = digest_disposition(intuition);
        let selected = selected_propensity(intuition)?;
        let result = DecisionResultV1 {
            decision_id: intuition.decision_id.clone(),
            intuition_receipt_digest: intuition.receipt_digest,
            disposition_digest,
            selected_candidate: selected.as_ref().map(|(id, _)| id.clone()),
            selected_propensity_raw_q32: selected.map_or(0, |(_, probability)| probability.raw()),
            policy_digest: binding.policy.policy_digest,
            policy_profile_digest: binding.policy.policy_profile_digest,
            completeness_receipt_digest: intuition.completeness_receipt_digest,
            candidate_set_digest: binding.policy.candidate_set_digest,
            candidate_order_digest: binding.policy.candidate_order_digest,
            propensity_digest,
            calibration_artifact_digest: intuition.calibration_artifact_digest,
            ood_artifact_digest: intuition.ood_artifact_digest,
            policy_generation: binding.policy.policy_generation,
            sequence: binding.policy.sequence,
            candidate_count: u32::try_from(intuition.propensities.len()).unwrap_or(u32::MAX),
            abstain_probability_raw_q32: intuition.abstain_probability.raw(),
            slow_path_probability_raw_q32: intuition.slow_path_probability.raw(),
            authentication_digest: binding
                .authentication
                .as_ref()
                .map(|evidence| evidence.authentication_digest),
            authority: intuition.authority,
        };
        let output_digest = result.content_digest()?;
        let status = match intuition.disposition {
            CalibratedDispositionV1::Selected(_) => CellStepStatusV1::Accepted,
            CalibratedDispositionV1::Abstained(_) => CellStepStatusV1::Abstained,
            CalibratedDispositionV1::SlowPath(_) => CellStepStatusV1::SlowPath,
        };
        let receipt = step_receipt(
            context,
            CellRoleV1::Decision,
            binding.state_successor_digest,
            output_digest,
            binding.uncertainty_ppm,
            binding.ood_ppm,
            status,
        )?;
        Ok(CellRoleStepV1 { result, receipt })
    }

    /// Explicit authenticated path.  This makes it difficult for a caller to
    /// accidentally omit the trust/evaluator binding when a production host
    /// has one available.
    pub fn adapt_authenticated(
        context: &CellAdapterContextV1,
        intuition: &CalibratedIntuitionReceiptV1,
        mut binding: DecisionExecutionBindingV1,
        authentication: DecisionAuthenticationBindingV1,
    ) -> Result<CellRoleStepV1<DecisionResultV1>, DecisionAdapterErrorV1> {
        authentication.validate()?;
        binding.authentication = Some(authentication);
        Self::adapt(context, intuition, &binding)
    }

    pub fn replay(
        context: &CellAdapterContextV1,
        intuition: &CalibratedIntuitionReceiptV1,
        binding: &DecisionExecutionBindingV1,
        expected: &CellRoleStepV1<DecisionResultV1>,
    ) -> Result<(), DecisionAdapterErrorV1> {
        let replayed = Self::adapt(context, intuition, binding)?;
        if replayed != *expected {
            return Err(DecisionAdapterErrorV1::ReplayMismatch);
        }
        Ok(())
    }
}

/// A narrow execution-owner contract for the Decision role.  Real owners
/// implement this by loading a committed policy, invoking calibrated intuition,
/// committing a successor checkpoint, and then calling `DecisionAdapterV1`.
/// The projection implementation below is intentionally useful in repository
/// qualification and tests, but does not claim durable production ownership.
pub trait DecisionExecutionOwnerV1 {
    fn execute_calibrated(
        &mut self,
        context: &CellAdapterContextV1,
        intuition: &CalibratedIntuitionReceiptV1,
        binding: &DecisionExecutionBindingV1,
    ) -> Result<CellRoleStepV1<DecisionResultV1>, DecisionAdapterErrorV1>;

    fn replay_calibrated(
        &mut self,
        context: &CellAdapterContextV1,
        intuition: &CalibratedIntuitionReceiptV1,
        binding: &DecisionExecutionBindingV1,
        expected: &CellRoleStepV1<DecisionResultV1>,
    ) -> Result<(), DecisionAdapterErrorV1>;
}

/// Repository qualification owner.  This is an adapter fixture/seam, not a
/// registry, CAS, route, or target-host owner.
#[derive(Default)]
pub struct DecisionProjectionOwnerV1;

impl DecisionExecutionOwnerV1 for DecisionProjectionOwnerV1 {
    fn execute_calibrated(
        &mut self,
        context: &CellAdapterContextV1,
        intuition: &CalibratedIntuitionReceiptV1,
        binding: &DecisionExecutionBindingV1,
    ) -> Result<CellRoleStepV1<DecisionResultV1>, DecisionAdapterErrorV1> {
        DecisionAdapterV1::adapt(context, intuition, binding)
    }

    fn replay_calibrated(
        &mut self,
        context: &CellAdapterContextV1,
        intuition: &CalibratedIntuitionReceiptV1,
        binding: &DecisionExecutionBindingV1,
        expected: &CellRoleStepV1<DecisionResultV1>,
    ) -> Result<(), DecisionAdapterErrorV1> {
        DecisionAdapterV1::replay(context, intuition, binding, expected)
    }
}

#[cfg(test)]
#[path = "decision_tests.rs"]
mod tests;
