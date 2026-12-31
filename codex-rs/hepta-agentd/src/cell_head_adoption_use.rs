//! Current use of an actually adopted head; a historical receipt is insufficient.
use codex_hepta_learning_artifacts::{ArtifactSelectionVerifierV1, CellParameterBundleOwnerV1,
    LearningArtifactOwnerService, SignedArtifactSelectionV1};
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::{CellHeadOutputV1, CellPartitionOwnerV1, CellScopeV1, CellStateOwnerV1,
    MAX_SHARED_ENCODER_FEATURES_V1, SharedEncoderRequestV1, SharedFeatureBatchV1,
    canonical_shared_encoder_input_digest_v1};
use crate::{CellHeadPublicationErrorV1, LoadedPublishedCellHeadV1};
use super::{CellHeadAdoptionErrorV1 as E, CellHeadAdoptionReceiptV1, binding, now_ms};

/// Holds the same actual local owners across source-owner waits. No Memory or
/// external artifact lock, source right or effect grant is created.
pub struct CurrentAdoptedCellHeadV1<'a> {
    receipt: &'a CellHeadAdoptionReceiptV1,
    owners: (&'a LearningArtifactOwnerService, &'a CellParameterBundleOwnerV1, &'a CellPartitionOwnerV1),
    head: &'a mut LoadedPublishedCellHeadV1,
    selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
}
impl CellHeadAdoptionReceiptV1 {
    pub fn current_use<'a>(
        &'a self,
        owners: (&'a LearningArtifactOwnerService, &'a CellParameterBundleOwnerV1, &'a CellPartitionOwnerV1),
        head: &'a mut LoadedPublishedCellHeadV1,
        selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
    ) -> CurrentAdoptedCellHeadV1<'a> {
        CurrentAdoptedCellHeadV1 { receipt: self, owners, head, selection }
    }
}

impl CurrentAdoptedCellHeadV1<'_> {
    pub fn receipt(&self) -> &CellHeadAdoptionReceiptV1 { self.receipt }
    pub fn scope(&self) -> &CellScopeV1 { self.receipt.state_receipt.scope() }
    /// Consume the original request-bound batch through the current numeric
    /// head. The Native source adapter must revalidate its opaque Replay before
    /// and after this call; this method cannot infer source permission from bytes.
    /// It returns an advisory head readout, not a committed Cell policy/effect.
    pub fn predict(
        &mut self,
        request: &SharedEncoderRequestV1,
        features: &SharedFeatureBatchV1,
    ) -> Result<CellHeadOutputV1, E> {
        self.predict_with_source_windows(request, features, &[])
    }

    /// Source adapters first perform actual owner permission reads. These
    /// retained opaque capabilities then close the expiry window between
    /// current-artifact I/O and the numeric head call; they are not DB rechecks.
    pub fn predict_with_source_windows(
        &mut self,
        request: &SharedEncoderRequestV1,
        features: &SharedFeatureBatchV1,
        sources: &[&SharedExperienceUseV1],
    ) -> Result<CellHeadOutputV1, E> {
        if !(1..=MAX_SHARED_ENCODER_FEATURES_V1).contains(&request.input_features_q24.len())
            || canonical_shared_encoder_input_digest_v1(&request.input_features_q24) != request.input_digest
            || request.generation != self.receipt.binding.successor.generation()
            || request.encoder_digest != self.receipt.binding.successor.encoder_digest()
            || features.request_id() != &request.request_id
            || features.input_digest() != request.input_digest
            || features.generation() != request.generation
            || features.encoder_digest() != request.encoder_digest
        {
            return Err(E::Binding("exact next request and actual new-generation batch"));
        }
        let retained = self.read_current()?;
        let artifacts = self.owners.0;
        let selection = self.selection;
        let output = self.head.with_current_head(artifacts, now_ms()?, |head, _, _| {
            let now = now_ms()?;
            retained.revalidate(artifacts, selection, now)?;
            let seconds = i64::try_from(now / 1000).map_err(|_| E::Clock)?;
            for source in sources {
                source.revalidate_time_window(seconds)?;
            }
            head.evaluate(features).map_err(CellHeadPublicationErrorV1::from).map_err(E::from)
        })??;
        self.revalidate()?;
        Ok(output)
    }

    /// Also used after a source-owner wait. This rereads actual CURRENT and
    /// checks the real current state/epoch; it is not merely receipt validation.
    pub fn revalidate(&mut self) -> Result<(), E> {
        self.read_current().map(|_| ())
    }

    fn read_current(&mut self) -> Result<binding::Readback, E> {
        let (artifacts, bundles, state) = self.owners;
        let receipt = &self.receipt.state_receipt;
        state.require_writable(receipt.scope())?;
        if state.acknowledged_definition_adoption(receipt.scope(), receipt.operation_id(),
            receipt.request_digest())?.as_ref() != Some(receipt)
        {
            return Err(E::Binding("original state-owner adoption history"));
        }
        let snapshot = state.snapshot(receipt.scope())?;
        if snapshot.definition_digest != receipt.successor_definition()
            || snapshot.writer_epoch != receipt.writer_epoch()
            || snapshot.revision < receipt.revision()
            || snapshot.source_frontier != receipt.source_frontier()
            || bundles.current() != Some(&self.receipt.bundle)
            || bundles.head_digest() != self.receipt.bundle_receipt.head_digest
            || self.selection.0.trust_digest() != self.receipt.binding.selection_trust
        {
            return Err(E::Binding("active state/bundle/selector changed"));
        }
        bundles.replay_receipt(&self.receipt.bundle_receipt)?;
        let (actual_head, manifest) = self.head.with_current_head(artifacts, now_ms()?,
            |head, _, manifest| (head.clone(), manifest.clone()))?;
        if actual_head != self.receipt.binding.successor || manifest != self.receipt.binding.successor_manifest {
            return Err(E::Binding("actual cold-loaded adopted head"));
        }
        let (readback, _) = binding::current_components(artifacts, &self.receipt.bundle,
            &manifest, self.selection, now_ms()?)?;
        if readback.registry.trust_digest() != self.receipt.binding.owner_trust
            || readback.registry.receipt().binding != self.receipt.binding.storage_binding
        {
            return Err(E::Binding("artifact-owner identity changed"));
        }
        readback.revalidate(artifacts, self.selection, now_ms()?)?;
        Ok(readback)
    }
}
