//! Independent shared-forward evidence; one cost owner, marginal member costs.
//! Decoding data never recreates a numerical owner, batch, or admission ticket.

use codex_hepta_automation::MAX_CIRCUIT_SHARED_BYTES_V2;
use codex_hepta_neuron::CELL_ACTION_HEAD_BATCH_PROFILE_V1;
use codex_hepta_neuron::CellActionHeadBatchAttemptV1;
use codex_hepta_neuron::CellActionHeadBatchBindingV1;
use codex_hepta_neuron::CellActionHeadErrorV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use crate::cell_circuit_evidence::CellCircuitEvidenceErrorV1;
use crate::cell_circuit_evidence::CellCircuitFailureV1;
use crate::cell_circuit_evidence::CellCircuitFeaturesV1;
use crate::cell_circuit_evidence::CellCircuitSuccessV1;
use crate::cell_circuit_evidence::failure;

const PROFILE: &str = "agentd-cell-shared-forward-evidence-v1";
type Error = CellCircuitEvidenceErrorV1;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SharedCost {
    pub encoder_owner_attempts: u64,
    pub head_attempts: u64,
    pub head_products_bound: u64,
    /// Numerical execute window only, not SQLite/source/cold-load wall time.
    pub elapsed_nanos: u128,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SharedMember {
    pub binding_digest: [u8; 32],
    pub shared_work_digest: [u8; 32],
    pub success: Option<CellCircuitSuccessV1>,
    pub failure: Option<CellCircuitFailureV1>,
    pub head_attempts: u64,
    pub head_products_bound: u64,
    pub elapsed_nanos: u128,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SharedAttempt {
    pub profile: String,
    pub binding_digest: [u8; 32],
    /// Digest of the full durable group request, including ordered Circuit
    /// members. The inner numerical request has its own preserved commitment.
    pub shared_work_digest: [u8; 32],
    pub numerical_request_digest: [u8; 32],
    pub features: Option<CellCircuitFeaturesV1>,
    pub members: Vec<SharedMember>,
    pub failure: Option<CellCircuitFailureV1>,
    pub cost: SharedCost,
    pub authority: u8,
}

impl SharedAttempt {
    pub(super) fn capture(
        binding: &CellActionHeadBatchBindingV1,
        work: Digest32,
        numerical: Digest32,
        attempt: &CellActionHeadBatchAttemptV1,
    ) -> Result<Self, Error> {
        if attempt.profile != CELL_ACTION_HEAD_BATCH_PROFILE_V1
            || attempt.binding_digest != binding.binding_digest
            || attempt.request_digest != Some(numerical)
        {
            return Err(Error::Semantic);
        }
        let mut members = Vec::new();
        let failure = match &attempt.outcome {
            Ok(results) => {
                if results.len() != binding.heads.len() {
                    return Err(Error::Semantic);
                }
                for (result, head) in results.iter().zip(&binding.heads) {
                    if result.binding_digest != head.binding_digest
                        || result.shared_work_digest != numerical
                    {
                        return Err(Error::Semantic);
                    }
                    let (success, failure) = match &result.outcome {
                        Ok(output) => {
                            if output.cell_id != head.head_cell_id
                                || output.head_digest != head.head_digest
                            {
                                return Err(Error::Semantic);
                            }
                            (
                                Some(CellCircuitSuccessV1 {
                                    action_logits_q24: output.action_logits_q24.to_vec(),
                                    value_q24: output.value_q24,
                                    uncertainty_q24: output.uncertainty_q24,
                                    abstain: output.abstain,
                                    action_digest: output.action_digest.into_array(),
                                }),
                                None,
                            )
                        }
                        Err(error) => (
                            None,
                            Some(failure(&CellActionHeadErrorV1::Head(error.clone()))?),
                        ),
                    };
                    members.push(SharedMember {
                        binding_digest: result.binding_digest.into_array(),
                        shared_work_digest: work.into_array(),
                        success,
                        failure,
                        head_attempts: result.head_attempts,
                        head_products_bound: result.head_products_bound,
                        elapsed_nanos: result.elapsed_nanos,
                    });
                }
                None
            }
            Err(error) => Some(failure(error)?),
        };
        let value = Self {
            profile: PROFILE.into(),
            binding_digest: binding.binding_digest.into_array(),
            shared_work_digest: work.into_array(),
            numerical_request_digest: numerical.into_array(),
            features: attempt.features.as_ref().map(|f| CellCircuitFeaturesV1 {
                feature_digest: f.feature_digest.into_array(),
                values_q24: f.values_q24.to_vec(),
            }),
            members,
            failure,
            cost: SharedCost {
                encoder_owner_attempts: attempt.cost.encoder_owner_attempts,
                head_attempts: attempt.cost.head_attempts,
                head_products_bound: attempt.cost.head_products_bound,
                elapsed_nanos: attempt.cost.elapsed_nanos,
            },
            authority: attempt.authority.flags().wire_mask(),
        };
        value.to_bytes(binding, work, numerical)?;
        Ok(value)
    }

    pub(super) fn unresolved(&self) -> bool {
        self.failure
            .as_ref()
            .is_some_and(|f| matches!((f.stage, f.code), (2, 18) | (0, 3)))
    }

    pub(super) fn to_bytes(
        &self,
        binding: &CellActionHeadBatchBindingV1,
        work: Digest32,
        numerical: Digest32,
    ) -> Result<Vec<u8>, Error> {
        self.validate(binding, work, numerical)?;
        let bytes = serde_json::to_vec(self).map_err(|_| Error::Encoding)?;
        if bytes.len() > MAX_CIRCUIT_SHARED_BYTES_V2 {
            return Err(Error::ByteLimit);
        }
        Ok(bytes)
    }

    pub(super) fn from_bytes(
        bytes: &[u8],
        binding: &CellActionHeadBatchBindingV1,
        work: Digest32,
        numerical: Digest32,
    ) -> Result<Self, Error> {
        if bytes.len() > MAX_CIRCUIT_SHARED_BYTES_V2 {
            return Err(Error::ByteLimit);
        }
        let value: Self = serde_json::from_slice(bytes).map_err(|_| Error::Encoding)?;
        if value.to_bytes(binding, work, numerical)? != bytes {
            return Err(Error::NonCanonical);
        }
        Ok(value)
    }

    fn validate(
        &self,
        binding: &CellActionHeadBatchBindingV1,
        work: Digest32,
        numerical: Digest32,
    ) -> Result<(), Error> {
        const H: i64 = 8 * (1 << 24);
        if self.profile != PROFILE
            || self.authority != 0
            || work.is_zero()
            || numerical.is_zero()
            || self.binding_digest != binding.binding_digest.into_array()
            || self.shared_work_digest != work.into_array()
            || self.numerical_request_digest != numerical.into_array()
            || self.cost.encoder_owner_attempts > 1
            || self.members.len() > 32
        {
            return Err(Error::Semantic);
        }
        if let Some(failure) = &self.failure {
            let owner_calls = match (failure.stage, failure.code) {
                (0, 0..=3) | (1, 0..=5) => 0,
                (2, 0..=18) => 1,
                _ => return Err(Error::Semantic),
            };
            if !self.members.is_empty()
                || self.features.is_some()
                || self.cost.head_attempts != 0
                || self.cost.head_products_bound != 0
                || self.cost.encoder_owner_attempts != owner_calls
                || failure.detail.len() > 256
                || failure.detail.contains('\0')
            {
                return Err(Error::Semantic);
            }
            return Ok(());
        }
        let features = self.features.as_ref().ok_or(Error::Semantic)?;
        let first = binding.heads.first().ok_or(Error::Semantic)?;
        if self.members.len() != binding.heads.len()
            || self.cost.encoder_owner_attempts != 1
            || self.cost.head_attempts != self.members.len() as u64
            || features.values_q24.len() != first.feature_width
            || features.values_q24.iter().any(|v| !(-H..=H).contains(v))
            || features.feature_digest
                != canonical_shared_encoder_feature_digest_v1(&features.values_q24).into_array()
        {
            return Err(Error::Semantic);
        }
        let mut products = 0u64;
        for (member, head) in self.members.iter().zip(&binding.heads) {
            let bound = (head.feature_width * (head.spec.candidate_ids.len() + 2)) as u64;
            products = products.checked_add(bound).ok_or(Error::Semantic)?;
            if member.binding_digest != head.binding_digest.into_array()
                || member.shared_work_digest != work.into_array()
                || member.head_attempts != 1
                || member.head_products_bound != bound
                || member.success.is_some() == member.failure.is_some()
            {
                return Err(Error::Semantic);
            }
            if let Some(s) = &member.success {
                if s.action_logits_q24.len() != head.spec.candidate_ids.len()
                    || s.action_logits_q24.iter().any(|v| !(-H..=H).contains(v))
                    || !(-H..=H).contains(&s.value_q24)
                    || !(0..=H).contains(&s.uncertainty_q24)
                    || s.action_digest == [0; 32]
                {
                    return Err(Error::Semantic);
                }
            }
            if let Some(f) = &member.failure {
                if f.stage != 3 || f.code > 13 || f.detail.len() > 256 || f.detail.contains('\0') {
                    return Err(Error::Semantic);
                }
            }
        }
        if products != self.cost.head_products_bound || products > binding.budget.max_head_products
        {
            return Err(Error::Semantic);
        }
        Ok(())
    }
}
