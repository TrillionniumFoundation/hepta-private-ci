//! Pure bias materialization for an explicitly pinned SequenceCellHeadV3.
//!
//! This adapter neither admits proposals nor reads CURRENT, publishes artifacts,
//! selects a candidate, or grants final use. Only the selected coordinate is
//! materialized; the original verifier checks the complete proposal envelope.

use codex_hepta_agentd::ParameterMaterializationErrorV1;
use codex_hepta_agentd::ParameterMaterializationInputV1;
use codex_hepta_agentd::ParameterMaterializerV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::model_worker::SequenceCellHeadV3;
use crate::model_worker::SequenceHeadBiasErrorV1;

pub const SEQUENCE_HEAD_BIAS_PROFILE_V1: &str = "hepta.sequence-head.bias-q32-materialization.v1";
pub const SEQUENCE_HEAD_BIAS_LAYER_V1: &str = "sequence-head-v3";
pub const SEQUENCE_HEAD_BIAS_PARAMETER_V1: &str = "sequence-head-v3.bias";

// Exact maximum of the existing canonical V3 preimage: 128-byte ID, width 512.
const MAX_CANONICAL_BYTES: usize = 16_764;

/// The host pins a cell ID when installing the adapter. A request cannot change
/// that ID or the fixed whole-head layer and bias coordinate profile.
#[derive(Clone, Debug)]
pub struct SequenceHeadBiasMaterializerV1 {
    expected_cell_id: StableId,
}

impl SequenceHeadBiasMaterializerV1 {
    pub fn new(expected_cell_id: StableId) -> Self {
        Self { expected_cell_id }
    }
}

impl ParameterMaterializerV1 for SequenceHeadBiasMaterializerV1 {
    fn profile_digest(&self) -> Digest32 {
        Digest32::of_bytes(SEQUENCE_HEAD_BIAS_PROFILE_V1.as_bytes())
    }

    fn maximum_payload_bytes(&self) -> usize {
        MAX_CANONICAL_BYTES
    }

    fn materialize_bytes(
        &self,
        input: &ParameterMaterializationInputV1<'_>,
    ) -> Result<Vec<u8>, ParameterMaterializationErrorV1> {
        use ParameterMaterializationErrorV1 as Error;

        let baseline = input.baseline_bytes();
        if baseline.len() > MAX_CANONICAL_BYTES {
            return Err(Error::InputLimit);
        }
        let head = SequenceCellHeadV3::from_canonical_bytes_v1(baseline)
            .map_err(|_| Error::InvalidPayload)?;
        if head.cell_id() != &self.expected_cell_id {
            return Err(Error::CellMismatch);
        }
        if head.digest() != input.proposal().selected_artifact_digest {
            return Err(Error::BaselineMismatch);
        }
        let actual_norm = head
            .whole_head_squared_l2_raw_q64_v1()
            .map_err(|_| Error::Arithmetic)?;
        let profile = &input.proposal().norm_profile;
        let [layer] = profile.layers.as_slice() else {
            return Err(Error::NormMismatch);
        };
        if actual_norm == 0
            || layer.layer_id.as_str() != SEQUENCE_HEAD_BIAS_LAYER_V1
            || layer.baseline_squared_l2_raw_q64 != actual_norm
            || profile.global_baseline_squared_l2_raw_q64 != actual_norm
        {
            return Err(Error::NormMismatch);
        }
        if input.is_no_change() {
            return Ok(baseline.to_vec());
        }
        let [delta] = input.candidate().parameter_deltas.as_slice() else {
            return Err(Error::UnsupportedCoordinate);
        };
        if delta.layer_id.as_str() != SEQUENCE_HEAD_BIAS_LAYER_V1
            || delta.parameter_id.as_str() != SEQUENCE_HEAD_BIAS_PARAMETER_V1
        {
            return Err(Error::UnsupportedCoordinate);
        }
        let updated =
            head.materialize_bias_delta_q32_v1(delta.delta)
                .map_err(|error| match error {
                    SequenceHeadBiasErrorV1::ZeroDelta => Error::ZeroDelta,
                    SequenceHeadBiasErrorV1::InexactQ32Delta => Error::InexactDelta,
                    SequenceHeadBiasErrorV1::BiasOutOfRange => Error::ParameterBound,
                    SequenceHeadBiasErrorV1::Arithmetic => Error::Arithmetic,
                    SequenceHeadBiasErrorV1::InvalidHead(_) => Error::InvalidPayload,
                })?;
        let payload = updated.to_canonical_bytes_v1();
        let bias_offset = baseline
            .len()
            .checked_sub(/*rhs*/ 8)
            .ok_or(Error::InvalidPayload)?;
        if payload.len() != baseline.len()
            || payload[..bias_offset] != baseline[..bias_offset]
            || payload.as_slice() == baseline
            || Digest32::of_bytes(&payload) != updated.digest()
        {
            return Err(Error::OutputMismatch);
        }
        Ok(payload)
    }
}
