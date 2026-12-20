//! Opt-in acquisition from an independent feature issuer. Transport identity
//! and proposal validation are not signature verification or an effect claim.

use std::fmt;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::MAX_DENIAL_REASON_BYTES;
use super::UnixFinalUseAuthorizer;
use super::sync_revocations;
use crate::neuron_microbatch::NeuronFeatureGrantProposalV2;
use crate::neuron_microbatch::NeuronFeaturePlanV2;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronMicrobatchWorkerV1;

const SCHEMA: u32 = 2;
const OPERATION: &str = "neuron.feature.acquire.v2";

/// A distinct V2 protocol, with enough data for an independent issuer to
/// reconstruct the complete binding before applying its own admission policy.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFeatureGrantRequestV2 {
    pub schema_version: u32,
    pub operation: String,
    pub plan_digest: [u8; 32],
    pub binding: FinalUseBinding,
    pub proposal: NeuronFeatureGrantProposalV2,
}

impl NeuronFeatureGrantRequestV2 {
    pub fn from_plan(
        plan: &NeuronFeaturePlanV2,
    ) -> Result<Self, NeuronFeatureGrantAcquisitionErrorV2> {
        Ok(Self {
            schema_version: SCHEMA,
            operation: OPERATION.to_owned(),
            plan_digest: plan.digest().into_array(),
            binding: plan.final_use_binding(),
            proposal: NeuronFeatureGrantProposalV2::from_plan(plan)
                .map_err(|_| NeuronFeatureGrantAcquisitionErrorV2::InvalidProposal)?,
        })
    }

    /// This validates data, never authority or current owner/lease state.
    pub fn validate(&self) -> Result<NeuronFeaturePlanV2, NeuronFeatureGrantAcquisitionErrorV2> {
        let plan = self
            .proposal
            .freeze()
            .map_err(|_| NeuronFeatureGrantAcquisitionErrorV2::InvalidProposal)?;
        if self.schema_version != SCHEMA
            || self.operation != OPERATION
            || self.plan_digest != plan.digest().into_array()
            || self.binding != plan.final_use_binding()
        {
            return Err(NeuronFeatureGrantAcquisitionErrorV2::InvalidProposal);
        }
        Ok(plan)
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "outcome", rename_all = "snake_case", deny_unknown_fields)]
pub enum NeuronFeatureGrantOutcomeV2 {
    Granted { grant: Box<SignedFinalUseGrant> },
    Denied { reason: String },
    Unsupported { reason: String },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFeatureGrantResponseV2 {
    pub schema_version: u32,
    pub operation: String,
    pub plan_digest: [u8; 32],
    pub revocations: FinalUseRevocations,
    pub result: NeuronFeatureGrantOutcomeV2,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum NeuronFeatureGrantAcquisitionErrorV2 {
    InvalidProposal,
    InvalidResponse,
    Transport(String),
    Revocation(String),
    Denied(String),
    Unsupported(String),
}

impl fmt::Display for NeuronFeatureGrantAcquisitionErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for NeuronFeatureGrantAcquisitionErrorV2 {}

/// A wire grant not yet verified or claimed. It is not a VerifiedUseToken.
/// The existing worker must perform the sole claim and final effect fence.
pub struct UnclaimedNeuronFeatureGrantV2 {
    signed: SignedFinalUseGrant,
}

impl UnclaimedNeuronFeatureGrantV2 {
    pub fn signed(&self) -> &SignedFinalUseGrant {
        &self.signed
    }
}

impl UnixFinalUseAuthorizer {
    /// Bind an existing metrics owner and explicit worker identity to this
    /// verifier without exposing its claim/revocation API. Construction grants
    /// no admission; source, reservation and Cell/Circuit checks remain owned
    /// by their existing authorities. No new store or revocation head is made.
    pub fn new_neuron_feature_worker(
        &self,
        worker_id: StableId,
        generation: Generation,
        scope_digest: Digest32,
        metrics: NeuronMetricsGroupCommitWriterV1,
    ) -> Result<NeuronMicrobatchWorkerV1, NeuronMicrobatchErrorV1> {
        NeuronMicrobatchWorkerV1::new_authorized(
            worker_id,
            generation,
            scope_digest,
            metrics,
            self.authority.clone(),
        )
    }

    /// Make one bounded request for the exact V2 plan. No retry, turn_start
    /// fallback, signer, claim_exact, nonce consumption or inference occurs.
    pub async fn acquire_neuron_feature_v2(
        &self,
        plan: &NeuronFeaturePlanV2,
    ) -> Result<UnclaimedNeuronFeatureGrantV2, NeuronFeatureGrantAcquisitionErrorV2> {
        let request = NeuronFeatureGrantRequestV2::from_plan(plan)?;
        request.validate()?;
        let encoded = serde_json::to_vec(&request)
            .map_err(|_| NeuronFeatureGrantAcquisitionErrorV2::InvalidProposal)?;
        let response = self
            .exchange(&encoded)
            .await
            .map_err(|error| NeuronFeatureGrantAcquisitionErrorV2::Transport(error.to_string()))?;
        let response: NeuronFeatureGrantResponseV2 = serde_json::from_slice(&response)
            .map_err(|_| NeuronFeatureGrantAcquisitionErrorV2::InvalidResponse)?;
        if response.schema_version != SCHEMA
            || response.operation != OPERATION
            || response.plan_digest != request.plan_digest
        {
            return Err(NeuronFeatureGrantAcquisitionErrorV2::InvalidResponse);
        }
        sync_revocations(&self.authority, response.revocations)
            .map_err(|error| NeuronFeatureGrantAcquisitionErrorV2::Revocation(error.to_string()))?;
        match response.result {
            NeuronFeatureGrantOutcomeV2::Granted { grant } => {
                if grant.grant.binding != request.binding
                    || grant.grant.authority_epoch != request.proposal.authority_epoch
                    || grant.grant.expires_at_unix_ms > request.proposal.deadline_unix_ms
                    || grant.grant.signing_bytes().is_err()
                {
                    return Err(NeuronFeatureGrantAcquisitionErrorV2::InvalidResponse);
                }
                Ok(UnclaimedNeuronFeatureGrantV2 { signed: *grant })
            }
            NeuronFeatureGrantOutcomeV2::Denied { reason } => {
                if reason.is_empty() || reason.len() > MAX_DENIAL_REASON_BYTES {
                    return Err(NeuronFeatureGrantAcquisitionErrorV2::InvalidResponse);
                }
                Err(NeuronFeatureGrantAcquisitionErrorV2::Denied(reason))
            }
            NeuronFeatureGrantOutcomeV2::Unsupported { reason } => {
                if reason.is_empty() || reason.len() > MAX_DENIAL_REASON_BYTES {
                    return Err(NeuronFeatureGrantAcquisitionErrorV2::InvalidResponse);
                }
                Err(NeuronFeatureGrantAcquisitionErrorV2::Unsupported(reason))
            }
        }
    }
}

#[cfg(all(test, unix))]
#[path = "final_use_feature_grant_v2_tests.rs"]
mod tests;
