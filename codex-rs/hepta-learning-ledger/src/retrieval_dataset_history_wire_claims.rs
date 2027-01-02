//! Private canonical wire claims. No decoded value is current owner evidence.

use super::Bounded;
use super::invalid;
use crate::AuthenticatedOutcomeV1;
use crate::AuthenticatedPrincipalV1;
use crate::LearningEvidenceRoleV1;
use crate::OutcomeTerminalityV1;
use crate::OutcomeWatermarkV1;
use crate::ProductionLedgerError;
use crate::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

pub(super) fn id(value: String) -> Result<StableId, ProductionLedgerError> {
    StableId::new(value).map_err(|_| invalid("retrieval history stable identity"))
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Principal {
    principal_id: String,
    credential_chain_digest: [u8; 32],
    signing_key_digest: [u8; 32],
    scope_digest: [u8; 32],
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64,
}

impl From<&AuthenticatedPrincipalV1> for Principal {
    fn from(v: &AuthenticatedPrincipalV1) -> Self {
        Self {
            principal_id: v.principal_id.to_string(),
            credential_chain_digest: *v.credential_chain_digest.as_array(),
            signing_key_digest: *v.signing_key_digest.as_array(),
            scope_digest: *v.scope_digest.as_array(),
            authority_epoch: v.authority_epoch,
            authenticated_at: v.authenticated_at,
            expires_at: v.expires_at,
        }
    }
}
impl TryFrom<Principal> for AuthenticatedPrincipalV1 {
    type Error = ProductionLedgerError;
    fn try_from(v: Principal) -> Result<Self, Self::Error> {
        Ok(Self {
            principal_id: id(v.principal_id)?,
            credential_chain_digest: Digest32::from_array(v.credential_chain_digest),
            signing_key_digest: Digest32::from_array(v.signing_key_digest),
            scope_digest: Digest32::from_array(v.scope_digest),
            authority_epoch: v.authority_epoch,
            authenticated_at: v.authenticated_at,
            expires_at: v.expires_at,
        })
    }
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Evidence {
    evidence_id: String,
    principal_id: String,
    role: u8,
    trust_digest: [u8; 32],
    scope_digest: [u8; 32],
    objective_digest: [u8; 32],
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload_digest: [u8; 32],
    signature: Bounded<u8, 64>,
}

impl From<&SignedLearningEvidenceV1> for Evidence {
    fn from(v: &SignedLearningEvidenceV1) -> Self {
        let role = match v.role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            LearningEvidenceRoleV1::CreditAllocator => 3,
            LearningEvidenceRoleV1::UnlearningAuthority => 4,
            LearningEvidenceRoleV1::Selector => 5,
        };
        Self {
            evidence_id: v.evidence_id.to_string(),
            principal_id: v.principal_id.to_string(),
            role,
            trust_digest: *v.trust_digest.as_array(),
            scope_digest: *v.scope_digest.as_array(),
            objective_digest: *v.objective_digest.as_array(),
            authority_epoch: v.authority_epoch,
            issued_at: v.issued_at,
            expires_at: v.expires_at,
            payload_digest: *v.payload_digest.as_array(),
            signature: Bounded(v.signature.to_vec()),
        }
    }
}
impl TryFrom<Evidence> for SignedLearningEvidenceV1 {
    type Error = ProductionLedgerError;
    fn try_from(v: Evidence) -> Result<Self, Self::Error> {
        let role = match v.role {
            0 => LearningEvidenceRoleV1::Generator,
            1 => LearningEvidenceRoleV1::Observer,
            2 => LearningEvidenceRoleV1::Evaluator,
            3 => LearningEvidenceRoleV1::CreditAllocator,
            4 => LearningEvidenceRoleV1::UnlearningAuthority,
            5 => LearningEvidenceRoleV1::Selector,
            _ => return Err(invalid("retrieval history evidence role")),
        };
        Ok(Self {
            evidence_id: id(v.evidence_id)?,
            principal_id: id(v.principal_id)?,
            role,
            trust_digest: Digest32::from_array(v.trust_digest),
            scope_digest: Digest32::from_array(v.scope_digest),
            objective_digest: Digest32::from_array(v.objective_digest),
            authority_epoch: v.authority_epoch,
            issued_at: v.issued_at,
            expires_at: v.expires_at,
            payload_digest: Digest32::from_array(v.payload_digest),
            signature: v
                .signature
                .0
                .try_into()
                .map_err(|_| invalid("retrieval history signature length"))?,
        })
    }
}

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Outcome {
    record_id: String,
    outcome_id: String,
    episode_id: String,
    observer: Principal,
    observed_at: Option<u64>,
    value_raw: Option<i64>,
    unit_profile_digest: [u8; 32],
    support_digest: [u8; 32],
    latest_observable_at: u64,
    expected_delay_profile_digest: [u8; 32],
    terminality: u8,
    censoring_reason: Option<String>,
    correction_predecessor: Option<String>,
    finalized_at: Option<u64>,
}

impl From<&AuthenticatedOutcomeV1> for Outcome {
    fn from(v: &AuthenticatedOutcomeV1) -> Self {
        let terminality = match v.watermark.terminality {
            OutcomeTerminalityV1::Pending => 0,
            OutcomeTerminalityV1::Censored => 1,
            OutcomeTerminalityV1::Terminal => 2,
        };
        Self {
            record_id: v.record_id.to_string(),
            outcome_id: v.outcome_id.to_string(),
            episode_id: v.episode_id.to_string(),
            observer: Principal::from(&v.observer),
            observed_at: v.observed_at,
            value_raw: v.value.map(codex_hepta_types::FixedQ32::raw),
            unit_profile_digest: *v.unit_profile_digest.as_array(),
            support_digest: *v.support_digest.as_array(),
            latest_observable_at: v.watermark.latest_observable_at,
            expected_delay_profile_digest: *v.watermark.expected_delay_profile_digest.as_array(),
            terminality,
            censoring_reason: v
                .watermark
                .censoring_reason
                .as_ref()
                .map(ToString::to_string),
            correction_predecessor: v
                .watermark
                .correction_predecessor
                .as_ref()
                .map(ToString::to_string),
            finalized_at: v.watermark.finalized_at,
        }
    }
}
impl TryFrom<Outcome> for AuthenticatedOutcomeV1 {
    type Error = ProductionLedgerError;
    fn try_from(v: Outcome) -> Result<Self, Self::Error> {
        let terminality = match v.terminality {
            0 => OutcomeTerminalityV1::Pending,
            1 => OutcomeTerminalityV1::Censored,
            2 => OutcomeTerminalityV1::Terminal,
            _ => return Err(invalid("retrieval history Outcome terminality")),
        };
        Ok(Self {
            record_id: id(v.record_id)?,
            outcome_id: id(v.outcome_id)?,
            episode_id: id(v.episode_id)?,
            observer: v.observer.try_into()?,
            observed_at: v.observed_at,
            value: v.value_raw.map(FixedQ32::from_raw),
            unit_profile_digest: Digest32::from_array(v.unit_profile_digest),
            support_digest: Digest32::from_array(v.support_digest),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: v.latest_observable_at,
                expected_delay_profile_digest: Digest32::from_array(
                    v.expected_delay_profile_digest,
                ),
                terminality,
                censoring_reason: v.censoring_reason.map(id).transpose()?,
                correction_predecessor: v.correction_predecessor.map(id).transpose()?,
                finalized_at: v.finalized_at,
            },
        })
    }
}
