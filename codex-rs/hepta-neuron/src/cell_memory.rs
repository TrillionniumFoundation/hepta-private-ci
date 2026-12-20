//! Built-in memory qualification through the existing durable Cell owner.

use crate::MemoryCellModelPortV1;
use crate::NeuronModelPort;
use crate::cell_inference::admission_for_step;
use crate::cell_types::*;
use crate::runtime_types::validate_model_output;
use codex_hepta_infer_core::NeuronFeatureRequestViewV1;
use codex_hepta_infer_core::neuron_feature_request_view_digest_v1;

/// Execute the concrete built-in memory model after durable admission.
///
/// The compiled model feature selects Rust-reference or HIA-native arithmetic.
/// This qualification entry grants no serving/effect authority and accepts no
/// arbitrary model callback. It does not acquire a shared compute permit or
/// validate an enclosing Circuit lease. Product dispatch continues to use the
/// inference-control entry points. This API is compiled only with the explicit
/// `memory-cell-qualification` feature and is not a production recovery path.
/// An interrupted model call leaves durable pending
/// admission; it never permits re-dispatch. Once `commit_cell_step` publishes a
/// complete Cell frame, the original representation and model cost can be read
/// back through the existing owner without another model call.
pub fn qualify_cell_builtin_memory_with_clock(
    prepared: PreparedCellStepV1,
    owner: &mut impl CellStateOwnerV1,
    model: &mut MemoryCellModelPortV1,
    mut clock_micros: impl FnMut() -> u64,
) -> Result<InferredCellStepV1, CellExecutionError> {
    let model_request = &prepared.model_request;
    let request = NeuronFeatureRequestViewV1 {
        request_id: &model_request.request_id,
        generation: model_request.generation,
        model_id: &model_request.model_id,
        encoder_digest: model_request.encoder_digest,
        head_digest: model_request.head_digest,
        weights_digest: model_request.weights_digest,
        input_digest: model_request.input_digest,
        feature_vector_q24: &model_request.feature_vector_q24,
        expected_output_width: model_request.expected_output_width,
    };
    let request_digest = neuron_feature_request_view_digest_v1(&request)
        .map_err(|_| CellExecutionError::InvalidInput)?;
    let admitted_at_micros = clock_micros();
    let mut admission = admission_for_step(&prepared, admitted_at_micros)?;
    admission.host_queue_age_micros = None;
    owner.admit_inference(admission)?;
    let dispatch_at_micros = clock_micros();
    let host_queue_age_micros = dispatch_at_micros
        .checked_sub(admitted_at_micros)
        .filter(|age| *age <= prepared.definition.max_queue_age_micros)
        .ok_or(CellExecutionError::DeadlineExceeded)?;
    if dispatch_at_micros >= prepared.input.deadline_micros {
        return Err(CellExecutionError::DeadlineExceeded);
    }
    let result = model.execute(model_request);
    owner.record_host_queue_age(
        &prepared.input.scope,
        &prepared.input.operation_id,
        request_digest,
        host_queue_age_micros,
    )?;
    let mut output = result.map_err(CellExecutionError::Backend)?;
    let pending = owner
        .pending_inference(&prepared.input.scope)?
        .ok_or(CellExecutionError::InferenceNotAdmitted)?;
    if pending.operation_id != prepared.input.operation_id
        || pending.model_request != prepared.model_request
        || pending.host_queue_age_micros != Some(host_queue_age_micros)
    {
        return Err(CellExecutionError::OperationConflict);
    }
    validate_model_output(&prepared.definition.runtime, &output)
        .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
    output.queue_age_micros = output
        .queue_age_micros
        .checked_add(host_queue_age_micros)
        .ok_or(CellExecutionError::CapacityExceeded)?;
    Ok(InferredCellStepV1 {
        prepared,
        output,
        not_before_micros: dispatch_at_micros,
    })
}
