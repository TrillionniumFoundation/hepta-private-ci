//! Concrete publication and selected readback; no authority is manufactured.
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellHeadSemanticErrorV1 as E;
use super::record::Record;
use crate::LoadedPublishedCellHeadV1;

/// The named publisher explicitly declares existing, unchanged row meanings.
/// Capturing or publishing this record grants no training or use permission.
pub struct PreparedCellHeadSemanticRecordV1 {
    record: Record,
}

impl PreparedCellHeadSemanticRecordV1 {
    pub fn declare(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        publisher: StableId,
        ordered_action_ids: Vec<StableId>,
        lambda_q24: i64,
        now: u64,
    ) -> Result<Self, E> {
        Ok(Self {
            record: Record::capture(artifacts, bundles, head, publisher,
                ordered_action_ids, lambda_q24, now)?,
        })
    }

    pub fn payload(&self) -> &[u8] {
        &self.record.payload
    }

    pub fn contract(&self) -> &HeadLearningContractV1 {
        &self.record.contract
    }

    pub fn publisher_id(&self) -> &StableId {
        &self.record.publisher
    }

    pub fn source_dataset_digests(&self) -> &[Digest32] {
        &self.record.datasets
    }

    pub fn required_lineage_digests(&self) -> &[Digest32] {
        &self.record.lineage
    }

    /// The caller supplies the real writer admission and signed CURRENT request.
    /// All bindings are refreshed before append. On an uncertain write, retain
    /// the original request and query the owner's existing historical ACK API;
    /// a historical receipt is not current loading or training authorization.
    pub fn publish(
        &self,
        artifacts: &mut LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        mut request: LearningArtifactPublishRequestV1,
        now: u64,
    ) -> Result<ArtifactPublicationReceiptV1, E> {
        let record = self.record.refresh(artifacts, bundles, head, now)?;
        if request.payload != record.payload {
            return Err(E::Binding("publication bytes"));
        }
        record.validate_manifest(&request.admission.validated_manifest, now)?;
        request.now = now;
        Ok(artifacts.publish(request)?)
    }
}
