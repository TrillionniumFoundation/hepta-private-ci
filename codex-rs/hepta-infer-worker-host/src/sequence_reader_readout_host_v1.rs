//! Source-bound use of the existing, declared scalar-axis Reader model.
//! This uses the original feature authority/control/worker journals and does
//! not create a Cell operation, admit a population or publish a checkpoint.

use std::fs::File;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;

use super::NeuronHostResourceSampleV1;
use super::SequenceReaderHostErrorV2;
use super::SequenceReaderHostOutcomeV2;
use super::SequenceReaderHostV2;
use super::SequenceReaderPlanContextV1;
use super::recover_neuron_feature_v2;
use crate::CellSequenceReaderV1;

impl SequenceReaderHostV2 {
    /// Execute the readout profile frozen before issuance. The existing source
    /// owner, Assigned reservation and independent issuer remain mandatory.
    /// No scalar receipt is relabelled: the declared model executes inside the
    /// same FinalUse worker, which creates its full-width numerical receipt.
    pub async fn run_existing_readout(
        &mut self,
        reader: &CellSequenceReaderV1<'_>,
        context: &SequenceReaderPlanContextV1,
        control: &mut DurableInferenceControl,
        attempt_file: File,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<SequenceReaderHostOutcomeV2, SequenceReaderHostErrorV2> {
        let request = reader.source_request(context.request_id.clone());
        let mut material = reader.bind_request(request, || Ok(()));
        self.run_existing_material(&mut material, context, control, attempt_file, resources)
            .await
    }

    /// Exact historical lookup in both original journals. Missing/uncertain
    /// facts are not permission to contact the issuer or compute again. This
    /// deliberately performs no Cell clock sampling or checkpoint recovery.
    pub fn recover_existing_readout(
        &self,
        reader: &CellSequenceReaderV1<'_>,
        context: &SequenceReaderPlanContextV1,
        control: &DurableInferenceControl,
    ) -> Result<Option<NeuronFeatureReceiptV1>, SequenceReaderHostErrorV2> {
        let request = reader.source_request(context.request_id.clone());
        let plan = reader
            .freeze_cell_plan(&request, context)
            .map_err(SequenceReaderHostErrorV2::Provider)?;
        recover_neuron_feature_v2(control, &self.worker, &plan)
            .map_err(SequenceReaderHostErrorV2::Control)
    }
}
