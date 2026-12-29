use super::CellRoleGateErrorV1;
use super::CellRoleMetricKindV1;
use super::CellRoleMetricUnitV1;
use super::PPM_MAX_V1;
use super::ROLE_GATES_SCHEMA_V1;
use super::require_digest;
use super::require_id;
use crate::AuthorityPosture;
use crate::CellRoleV1;
use crate::Digest32;
use crate::Generation;
use crate::StableId;

/// One measured metric with an evidence binding.  `value` is an integer for
/// PPM/count/bytes/microseconds and signed raw fixed-point for Q32.  Validation
/// checks representation and units; it does not evaluate an acceptance policy.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoleMetricV1 {
    pub kind: CellRoleMetricKindV1,
    pub unit: CellRoleMetricUnitV1,
    pub value: i64,
    pub sample_count: u64,
    pub observation_digest: Digest32,
}

impl CellRoleMetricV1 {
    pub fn validate(&self) -> Result<(), CellRoleGateErrorV1> {
        if self.sample_count == 0 {
            return Err(CellRoleGateErrorV1::ZeroSampleCount(self.kind));
        }
        require_digest(self.observation_digest, "metric observation")?;
        if self.unit != self.kind.unit() {
            return Err(CellRoleGateErrorV1::MetricUnitMismatch(self.kind));
        }
        if self.value < 0 && !self.kind.permits_negative() {
            return Err(CellRoleGateErrorV1::InvalidMetricValue(self.kind));
        }
        if self.kind.is_bounded_ppm() && self.value > PPM_MAX_V1 as i64 {
            return Err(CellRoleGateErrorV1::InvalidMetricValue(self.kind));
        }
        Ok(())
    }
}

/// Acceptance profile for one role.  `required_metrics` must contain only
/// metrics belonging to `role`; a standard profile is available for each P5
/// role and includes the complete list from the design contract.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoleMetricProfileV1 {
    pub role: CellRoleV1,
    pub required_metrics: Vec<CellRoleMetricKindV1>,
    pub objective_digest: Digest32,
    pub no_change_baseline_digest: Digest32,
    pub acceptance_policy_digest: Digest32,
    pub future_window_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl CellRoleMetricProfileV1 {
    pub fn standard_for_role(
        role: CellRoleV1,
        objective_digest: Digest32,
        no_change_baseline_digest: Digest32,
        acceptance_policy_digest: Digest32,
        future_window_digest: Digest32,
    ) -> Self {
        Self {
            role,
            required_metrics: CellRoleMetricKindV1::standard_for_role(role).to_vec(),
            objective_digest,
            no_change_baseline_digest,
            acceptance_policy_digest,
            future_window_digest,
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    pub fn validate(&self) -> Result<(), CellRoleGateErrorV1> {
        if self.required_metrics.is_empty() {
            return Err(CellRoleGateErrorV1::EmptyMetricProfile(self.role));
        }
        for (index, metric) in self.required_metrics.iter().enumerate() {
            if metric.role() != self.role {
                return Err(CellRoleGateErrorV1::MetricRoleMismatch {
                    expected: self.role,
                    actual: metric.role(),
                });
            }
            if self.required_metrics[..index].contains(metric) {
                return Err(CellRoleGateErrorV1::DuplicateMetric(*metric));
            }
        }
        for metric in CellRoleMetricKindV1::standard_for_role(self.role) {
            if !self.required_metrics.contains(metric) {
                return Err(CellRoleGateErrorV1::MissingCanonicalMetric(*metric));
            }
        }
        for (label, digest) in [
            ("objective", self.objective_digest),
            ("no-change baseline", self.no_change_baseline_digest),
            ("acceptance policy", self.acceptance_policy_digest),
            ("future window", self.future_window_digest),
        ] {
            require_digest(digest, label)?;
        }
        if self.authority.grants_any() {
            return Err(CellRoleGateErrorV1::AuthorityGrant);
        }
        Ok(())
    }

    pub fn content_digest(&self) -> Result<Digest32, CellRoleGateErrorV1> {
        self.validate()?;
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ROLE_GATES_SCHEMA_V1.as_bytes());
        bytes.push(self.role.tag());
        for metric in &self.required_metrics {
            bytes.push(metric.tag());
        }
        for digest in [
            self.objective_digest,
            self.no_change_baseline_digest,
            self.acceptance_policy_digest,
            self.future_window_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Replayable role measurement result.  Structural validation checks that
/// every required metric is present exactly once and joins the frozen baseline
/// and future window.  This record deliberately has no `accepted` flag.
/// Independent owner signatures, observations and policy execution must be
/// verified by the existing learning-ledger/evaluator owner before retention
/// or activation can be authorized.  Distinct identifiers are a necessary
/// structural boundary, not proof that two evaluators are independent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoleMetricReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub role: CellRoleV1,
    pub proposer_id: StableId,
    pub evaluator_id: StableId,
    pub profile_digest: Digest32,
    pub baseline_digest: Digest32,
    pub evaluation_window_digest: Digest32,
    pub metrics: Vec<CellRoleMetricV1>,
    pub evidence_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl CellRoleMetricReceiptV1 {
    pub fn validate_structure_against(
        &self,
        profile: &CellRoleMetricProfileV1,
    ) -> Result<(), CellRoleGateErrorV1> {
        require_id(&self.cell_id, "cell")?;
        require_id(&self.proposer_id, "proposer")?;
        require_id(&self.evaluator_id, "evaluator")?;
        if self.proposer_id == self.evaluator_id {
            return Err(CellRoleGateErrorV1::EvaluatorIsProposer);
        }
        for (label, digest) in [
            ("profile", self.profile_digest),
            ("baseline", self.baseline_digest),
            ("evaluation window", self.evaluation_window_digest),
            ("evidence", self.evidence_digest),
        ] {
            require_digest(digest, label)?;
        }
        if self.authority.grants_any() {
            return Err(CellRoleGateErrorV1::AuthorityGrant);
        }
        profile.validate()?;
        if self.role != profile.role {
            return Err(CellRoleGateErrorV1::MetricRoleMismatch {
                expected: profile.role,
                actual: self.role,
            });
        }
        if self.profile_digest != profile.content_digest()? {
            return Err(CellRoleGateErrorV1::ProfileDigestMismatch);
        }
        if self.baseline_digest != profile.no_change_baseline_digest {
            return Err(CellRoleGateErrorV1::BaselineDigestMismatch);
        }
        if self.evaluation_window_digest != profile.future_window_digest {
            return Err(CellRoleGateErrorV1::FutureWindowDigestMismatch);
        }
        if self.metrics.is_empty() {
            return Err(CellRoleGateErrorV1::EmptyMetricReceipt(self.role));
        }
        for (index, metric) in self.metrics.iter().enumerate() {
            metric.validate()?;
            if metric.kind.role() != self.role {
                return Err(CellRoleGateErrorV1::MetricRoleMismatch {
                    expected: self.role,
                    actual: metric.kind.role(),
                });
            }
            if self.metrics[..index]
                .iter()
                .any(|previous| previous.kind == metric.kind)
            {
                return Err(CellRoleGateErrorV1::DuplicateMetric(metric.kind));
            }
        }
        for required in &profile.required_metrics {
            if !self.metrics.iter().any(|metric| metric.kind == *required) {
                return Err(CellRoleGateErrorV1::MissingMetric(*required));
            }
        }
        Ok(())
    }

    pub fn content_digest(
        &self,
        profile: &CellRoleMetricProfileV1,
    ) -> Result<Digest32, CellRoleGateErrorV1> {
        self.validate_structure_against(profile)?;
        let mut bytes = Vec::new();
        bytes.extend_from_slice(b"hepta.cell-role.metric-receipt.v1");
        bytes.extend_from_slice(&(self.cell_id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(self.cell_id.as_str().as_bytes());
        bytes.extend_from_slice(&(self.proposer_id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(self.proposer_id.as_str().as_bytes());
        bytes.extend_from_slice(&(self.evaluator_id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(self.evaluator_id.as_str().as_bytes());
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.push(self.role.tag());
        for digest in [
            self.profile_digest,
            self.baseline_digest,
            self.evaluation_window_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for metric in &self.metrics {
            bytes.push(metric.kind.tag());
            bytes.push(metric.unit.tag());
            bytes.extend_from_slice(&metric.value.to_be_bytes());
            bytes.extend_from_slice(&metric.sample_count.to_be_bytes());
            bytes.extend_from_slice(metric.observation_digest.as_array());
        }
        bytes.extend_from_slice(self.evidence_digest.as_array());
        Ok(Digest32::of_bytes(&bytes))
    }
}
