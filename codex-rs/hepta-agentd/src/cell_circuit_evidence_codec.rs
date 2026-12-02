//! Bounded canonical data decoding; no reconstruction of runtime capabilities.

use super::*;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_types::IdProfileV1;
use codex_hepta_types::StableId;

#[path = "cell_circuit_evidence_failure.rs"]
mod failure_codes;
pub(crate) use failure_codes::failure;

const H: i64 = 8 * (1 << 24);
type Error = CellCircuitEvidenceErrorV1;

fn encode(value: &impl Serialize) -> Result<Vec<u8>, Error> {
    let bytes = serde_json::to_vec(value).map_err(|_| Error::Encoding)?;
    if bytes.len() > MAX_CELL_CIRCUIT_EVIDENCE_BYTES_V1 {
        return Err(Error::ByteLimit);
    }
    Ok(bytes)
}

macro_rules! codec {
    ($type:ty) => {
        impl $type {
            pub(super) fn seal(mut self) -> Result<Self, Error> {
                self.validate()?;
                self.semantic_digest = [0; 32];
                self.semantic_digest = Digest32::of_bytes(&encode(&self)?).into_array();
                encode(&self)?;
                Ok(self)
            }
            /// Stored content identity; public-field edits are checked by to_bytes.
            pub fn digest(&self) -> Digest32 {
                Digest32::from_array(self.semantic_digest)
            }
            pub fn to_bytes(&self) -> Result<Vec<u8>, Error> {
                self.validate()?;
                let mut body = self.clone();
                body.semantic_digest = [0; 32];
                if Digest32::of_bytes(&encode(&body)?) != self.digest() {
                    return Err(Error::Digest);
                }
                encode(self)
            }
            pub fn from_bytes(bytes: &[u8]) -> Result<Self, Error> {
                if bytes.len() > MAX_CELL_CIRCUIT_EVIDENCE_BYTES_V1 {
                    return Err(Error::ByteLimit);
                }
                let value: Self = serde_json::from_slice(bytes).map_err(|_| Error::Encoding)?;
                if value.to_bytes()? != bytes {
                    return Err(Error::NonCanonical);
                }
                Ok(value)
            }
        }
    };
}
codec!(CellCircuitObservationV1);
codec!(CellCircuitAttemptV1);

fn valid_ids(ids: &[&str]) -> bool {
    ids.iter()
        .all(|id| StableId::with_profile(id, IdProfileV1::Stable).is_ok())
}
fn nonzero(digests: &[[u8; 32]]) -> bool {
    digests.iter().all(|d| *d != [0; 32])
}

impl CellCircuitObservationV1 {
    fn validate(&self) -> Result<(), Error> {
        if self.profile != CELL_CIRCUIT_OBSERVATION_PROFILE_V1
            || self.authority != 0
            || !valid_ids(&[
                &self.agent_id,
                &self.cell_id,
                &self.run_id,
                &self.operation_id,
            ])
            || self.writer_epoch == 0
            || self.revision == 0
            || self.shared_frame_sequence == 0
            || self.checkpoint_sequence == 0
            || !(5..=256).contains(&self.activation_q24.len())
            || self.activation_q24.iter().any(|v| !(0..=H).contains(v))
            || !nonzero(&[
                self.principal_digest,
                self.definition_digest,
                self.source_frontier,
                self.journal_header_digest,
                self.shared_frame_digest,
                self.checkpoint_digest,
                self.semantic_request_digest,
                self.operation_digest,
                self.model_output_digest,
                self.bundle_digest,
                self.input_digest,
            ])
            || self.input_digest
                != canonical_shared_encoder_input_digest_v1(&self.activation_q24).into_array()
        {
            return Err(Error::Semantic);
        }
        Ok(())
    }
}

impl CellCircuitAttemptV1 {
    fn validate(&self) -> Result<(), Error> {
        let cost = &self.cost;
        if self.profile != CELL_CIRCUIT_ATTEMPT_PROFILE_V1
            || self.authority != 0
            || !valid_ids(&[&self.head_cell_id])
            || self.head_generation == 0
            || self.feature_generation != self.head_generation
            || !(5..=256).contains(&self.source_input_width)
            || !(1..=4096).contains(&self.feature_width)
            || !(1..=16).contains(&self.candidate_ids.len())
            || self
                .candidate_ids
                .iter()
                .enumerate()
                .any(|(i, id)| !valid_ids(&[id]) || self.candidate_ids[..i].contains(id))
            || !nonzero(&[
                self.head_binding_digest,
                self.head_artifact_digest,
                self.head_digest,
                self.source_profile_digest,
                self.feature_space_digest,
            ])
            || self.request_digest == Some([0; 32])
            || cost.encoder_owner_attempts > 1
            || cost.head_attempts > cost.encoder_owner_attempts
            || (cost.encoder_owner_attempts != 0 && self.request_digest.is_none())
            || self.features.is_some() != (cost.head_attempts == 1)
            || self.success.is_some() == self.failure.is_some()
        {
            return Err(Error::Semantic);
        }
        if let Some(f) = &self.features {
            if !(1..=4096).contains(&f.values_q24.len())
                || f.values_q24.iter().any(|v| !(-H..=H).contains(v))
                || f.feature_digest
                    != canonical_shared_encoder_feature_digest_v1(&f.values_q24).into_array()
            {
                return Err(Error::Semantic);
            }
        }
        if let Some(s) = &self.success {
            if cost.head_attempts != 1
                || s.action_logits_q24.len() != self.candidate_ids.len()
                || s.action_logits_q24.iter().any(|v| !(-H..=H).contains(v))
                || !(-H..=H).contains(&s.value_q24)
                || !(0..=H).contains(&s.uncertainty_q24)
                || s.action_digest == [0; 32]
                || self
                    .features
                    .as_ref()
                    .is_none_or(|f| f.values_q24.len() != self.feature_width)
            {
                return Err(Error::Semantic);
            }
        }
        if let Some(f) = &self.failure {
            if !matches!(
                (f.stage, f.code),
                (0, 0..=3) | (1, 0..=5) | (2, 0..=18) | (3, 0..=13)
            ) || f.detail.len() > 256
                || f.detail.contains('\0')
                || match f.stage {
                    0 => {
                        cost.encoder_owner_attempts != 0
                            || (f.code != 3 && self.request_digest.is_some())
                    }
                    1 => cost.encoder_owner_attempts != 0 || self.request_digest.is_some(),
                    2 => cost.encoder_owner_attempts != 1 || cost.head_attempts != 0,
                    3 => cost.encoder_owner_attempts != 1 || cost.head_attempts != 1,
                    _ => true,
                }
            {
                return Err(Error::Semantic);
            }
        }
        Ok(())
    }
}
