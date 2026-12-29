//! Local development profile only. Actual remote or worker-specific plans
//! need their own host's readback port and independent worker evidence.
use super::api::*;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::fs::File;

pub const CONTROL: &str = "local-cell.control";
pub const LOCAL_WORKER: &str = "local-cell-development-v2";

// The only supported development encoder is the original single-byte V2
// trace profile. Recovery additionally requires the complete encoded request
// to equal the witnessed admission, including the original before-state.
pub struct TraceInput;
impl CellInputEncoderV1<CellRoleKernelV1<CellMixedKernelV1>> for TraceInput {
    fn encode(
        &self,
        q: &CellEncodingRequestV1<'_, CellRoleKernelV1<CellMixedKernelV1>>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let Some(CellMixedCheckpointV1::TemporalV2(trace)) = q.checkpoint else {
            return Err(CellExecutionError::EncodingMismatch);
        };
        let [byte] = q.observation else {
            return Err(CellExecutionError::InvalidInput);
        };
        if *byte > 8 || q.encoder_digest != Digest32::of_bytes(b"trace-v2-input") {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: q.encoder_digest,
            feature_vector_q24: vec![
                i64::from(*byte) << 24,
                trace
                    .trace_q24()
                    .next()
                    .ok_or(CellExecutionError::EncodingMismatch)?,
            ],
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

pub struct LocalReadback {
    pub control_pin: Digest32,
    pub principal: Digest32,
    pub semantic: Digest32,
    pub epoch: u64,
    pub read_request: Option<Digest32>,
    pub read_receipt: Option<Digest32>,
}

impl CellInferenceReadbackPortV1 for LocalReadback {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        let unavailable = NeuronModelError::Unavailable;
        let invalid = NeuronModelError::Rejected;
        let identity = neuron_feature_request_digest_v1(request).map_err(|_| invalid)?;
        if self.read_request.replace(identity).is_some() {
            return Err(invalid);
        }
        let metadata = std::fs::symlink_metadata(CONTROL).map_err(|_| unavailable)?;
        if !metadata.is_file() || metadata.len() == 0 {
            return Err(invalid);
        }
        // The existing control owner holds the original lock during inspection.
        // Use only a caller-owned, exclusive, stable-path, single-request copy.
        let control = DurableInferenceControl::open(CONTROL, 1).map_err(|_| unavailable)?;
        let file = File::open(CONTROL).map_err(|_| unavailable)?;
        if Digest32::of_reader(file, 64 * 1024 * 1024).map_err(|_| unavailable)? != self.control_pin
        {
            return Err(invalid);
        }
        let owner = control.get(request.request_id.as_str()).ok_or(invalid)?;
        let reservation = owner.reservation.as_ref().ok_or(invalid)?;
        let assigned = owner.assignment.as_ref().ok_or(invalid)?;
        if owner.state != RequestState::Assigned
            || owner.request.semantic_digest != self.semantic.to_string()
            || owner.request.payload_digest != identity.to_string()
            || owner.request.principal_id != self.principal.to_string()
            || reservation.authority_epoch != self.epoch
            || reservation.valid_until_ms < owner.request.deadline_ms
            || assigned.worker_id != LOCAL_WORKER
            || assigned.worker_generation != request.generation.get()
            || assigned.assignment_digest != identity.to_string()
        {
            return Err(invalid);
        }
        let Some(record) = control
            .neuron_feature_record(request)
            .map_err(|_| invalid)?
        else {
            return Ok(None);
        };
        if let Some(terminal) = &record.receipt {
            if terminal.authority != AuthorityPosture::DENY_ALL
                || terminal.request_digest != identity
            {
                return Err(invalid);
            }
            self.read_receipt = Some(terminal.receipt_digest);
        }
        Ok(record.receipt.clone())
    }
}
