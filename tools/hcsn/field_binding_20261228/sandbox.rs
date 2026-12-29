//! Minimal offline shapes for fields inspected by the two original PFT modules.
//! No owner or publication receipt can be constructed. No signing or registry code.
use crate::{Digest32, Generation, StableId, VerifiedPftParameterShardsV1};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ArtifactKind {
    Model,
    Parameters,
    TestOnlyOther,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ProvenanceModeV1 {
    DatasetDerived,
    TestOnlyOther,
}

#[derive(Clone, Debug)]
pub struct Manifest {
    pub generation: Generation,
    pub kind: ArtifactKind,
    pub provenance_mode: ProvenanceModeV1,
    pub training_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub bytes_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub source_dataset_digests: Vec<Digest32>,
    pub lineage_digests: Vec<Digest32>,
}

#[derive(Clone, Debug)]
pub struct Envelope {
    pub manifest: Manifest,
}

#[derive(Clone, Debug)]
pub struct ShapeOnly {
    pub validated_manifest: Envelope,
}

#[derive(Clone, Debug)]
pub struct LearningArtifactPublishRequestV1 {
    pub operation_id: StableId,
    pub admission: ShapeOnly,
    pub payload: Vec<u8>,
}

// These are intentionally uninhabited. Only the original pre-publication checks run.
pub enum LearningArtifactOwnerService {}
pub enum ArtifactPublicationReceiptV1 {}
pub struct LearningArtifactOwnerServiceError;
pub struct PftParameterShardPayloadV1<'a>(pub &'a [u8]);

impl LearningArtifactOwnerService {
    pub fn publish_pft_shards<'a>(
        &mut self,
        _request: LearningArtifactPublishRequestV1,
        _verified: &'a VerifiedPftParameterShardsV1,
        _payloads: &'a [PftParameterShardPayloadV1<'a>],
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        Err(LearningArtifactOwnerServiceError)
    }

    pub fn publish(
        &mut self,
        _request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        Err(LearningArtifactOwnerServiceError)
    }
}
