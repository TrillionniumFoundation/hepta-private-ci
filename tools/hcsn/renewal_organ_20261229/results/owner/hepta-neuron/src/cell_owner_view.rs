//! Read-only preview of the exact feature request, without a model call.
use crate::{CellKernelV1, PreparedCellStepV1};
use codex_hepta_infer_core::NeuronFeatureRequestV1;
impl<K: CellKernelV1> PreparedCellStepV1<K> {
    pub fn preview_inference_request(&self) -> NeuronFeatureRequestV1 {
        crate::cell_inference::feature_request(&self.model_request)
    }
}
