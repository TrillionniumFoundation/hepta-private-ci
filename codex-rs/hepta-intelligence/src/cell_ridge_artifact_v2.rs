//! Explicit source-row metadata on the existing ridge artifact owner path.
//!
//! These bindings are claims, not Memory Replay capabilities. The embedding
//! host must reconstruct the row manifest from owner-admitted source bytes and
//! revalidate the real source owners at fitting, publication, loading and use.

use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_neuron::CellHeadRidgeLearnerV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_types::Digest32;

use super::CellRidgeArtifactErrorV1;
use super::CellRidgeArtifactPinV1;
use super::CellRidgeArtifactV1;
use super::LoadedCellRidgeArtifactV1;
use super::owner;

const MAX_SOURCE_DATASETS: usize = 64;

/// Canonical metadata relating numerical rows to their original sources.
/// The manifest must bind source revisions, ledger membership, producer versions
/// and actual rows. A digest alone does not establish that relation or permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeRowSourcesV1 {
    numerical_snapshot_digest: Digest32,
    row_manifest_digest: Digest32,
    source_dataset_digests: Vec<Digest32>,
}

impl CellRidgeRowSourcesV1 {
    /// Canonicalize the bounded source list by sorting and deduplicating it.
    pub fn new(
        numerical_snapshot_digest: Digest32,
        row_manifest_digest: Digest32,
        mut source_dataset_digests: Vec<Digest32>,
    ) -> Result<Self, CellRidgeArtifactErrorV1> {
        if numerical_snapshot_digest.is_zero()
            || row_manifest_digest.is_zero()
            || source_dataset_digests.is_empty()
            || source_dataset_digests.len() > MAX_SOURCE_DATASETS
            || source_dataset_digests
                .iter()
                .copied()
                .any(Digest32::is_zero)
        {
            return Err(CellRidgeArtifactErrorV1::Binding("row source metadata"));
        }
        source_dataset_digests.sort_unstable();
        source_dataset_digests.dedup();
        Ok(Self {
            numerical_snapshot_digest,
            row_manifest_digest,
            source_dataset_digests,
        })
    }

    pub fn numerical_snapshot_digest(&self) -> Digest32 {
        self.numerical_snapshot_digest
    }

    pub fn row_manifest_digest(&self) -> Digest32 {
        self.row_manifest_digest
    }

    pub fn source_dataset_digests(&self) -> &[Digest32] {
        &self.source_dataset_digests
    }

    pub fn digest(&self) -> Digest32 {
        let mut sources = (self.source_dataset_digests.len() as u64)
            .to_be_bytes()
            .to_vec();
        for source in &self.source_dataset_digests {
            sources.extend_from_slice(source.as_array());
        }
        Digest32::of_parts(&[
            b"hepta.cell-ridge.row-sources.v1",
            self.numerical_snapshot_digest.as_array(),
            self.row_manifest_digest.as_array(),
            &sources,
        ])
    }
}

/// Expected V2 metadata for explicit cold readback; still not source authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeArtifactPinV2 {
    pub numerical: CellRidgeArtifactPinV1,
    pub row_sources: CellRidgeRowSourcesV1,
}

impl CellRidgeArtifactPinV2 {
    pub fn source_dataset_digests(&self) -> Vec<Digest32> {
        let mut sources = self.numerical.source_dataset_digests();
        sources.extend_from_slice(self.row_sources.source_dataset_digests());
        sources.sort_unstable();
        sources.dedup();
        sources
    }

    pub fn compatibility_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.cell-ridge.artifact-binding.v2",
            self.numerical.compatibility_digest().as_array(),
            self.row_sources.digest().as_array(),
        ])
    }

    pub fn schema_profile_digest(&self) -> Digest32 {
        self.numerical.schema_profile_digest()
    }

    pub fn lineage_digests(&self) -> Vec<Digest32> {
        let mut lineage = self.numerical.lineage_digests();
        lineage.extend([
            self.row_sources.row_manifest_digest(),
            self.row_sources.digest(),
            self.compatibility_digest(),
        ]);
        lineage.sort_unstable();
        lineage.dedup();
        lineage
    }

    fn expected_binding(&self) -> Result<owner::ExpectedManifestBinding, CellRidgeArtifactErrorV1> {
        if self.row_sources.numerical_snapshot_digest() != self.numerical.update.dataset_digest {
            return Err(CellRidgeArtifactErrorV1::Binding("row numerical snapshot"));
        }
        let source_dataset_digests = self.source_dataset_digests();
        if source_dataset_digests.len() > MAX_SOURCE_DATASETS
            || source_dataset_digests
                .iter()
                .copied()
                .any(Digest32::is_zero)
        {
            return Err(CellRidgeArtifactErrorV1::Binding("row source union"));
        }
        Ok(owner::ExpectedManifestBinding {
            source_dataset_digests,
            compatibility_digest: self.compatibility_digest(),
            lineage_digests: self.lineage_digests(),
        })
    }
}

pub struct CellRidgeArtifactV2 {
    pin: CellRidgeArtifactPinV2,
    payload: Vec<u8>,
}

impl CellRidgeArtifactV2 {
    /// Bind source-row metadata to the actual completed numerical candidate.
    /// The host must separately establish and refresh the claimed source relation.
    pub fn from_learner(
        learner: &CellHeadRidgeLearnerV1<'_>,
        update: &CellUpdateRequestV1,
        parent_manifest: ValidatedArtifactManifestV2,
        row_sources: CellRidgeRowSourcesV1,
    ) -> Result<Self, CellRidgeArtifactErrorV1> {
        let CellRidgeArtifactV1 { pin, payload } =
            CellRidgeArtifactV1::from_learner(learner, update, parent_manifest)?;
        let pin = CellRidgeArtifactPinV2 {
            numerical: pin,
            row_sources,
        };
        pin.expected_binding()?;
        Ok(Self { pin, payload })
    }

    pub fn pin(&self) -> &CellRidgeArtifactPinV2 {
        &self.pin
    }

    pub fn payload(&self) -> &[u8] {
        &self.payload
    }

    /// Return only an exact historical ACK after checking candidate/request bytes.
    /// A withdrawn source may retain this history without receiving a usable head.
    pub fn acknowledged_receipt(
        &self,
        owner: &LearningArtifactOwnerService,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, CellRidgeArtifactErrorV1> {
        owner::acknowledged_receipt(
            &self.pin.numerical,
            &self.payload,
            &self.pin.expected_binding()?,
            owner,
            request,
        )
    }
}

/// Explicit V2 publication through the original owner; grants no Replay/use.
pub fn publish_cell_ridge_artifact_v2(
    artifact: &CellRidgeArtifactV2,
    owner: &mut LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
) -> Result<ArtifactPublicationReceiptV1, CellRidgeArtifactErrorV1> {
    owner::publish(
        &artifact.pin.numerical,
        &artifact.payload,
        &artifact.pin.expected_binding()?,
        owner,
        request,
    )
}

/// Load V2 owner-published bytes after the host rebuilds the actual row binding.
/// This numerical/artifact layer does not revalidate a cloned Memory receipt.
pub fn load_cell_ridge_artifact_v2(
    pin: &CellRidgeArtifactPinV2,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    snapshot: File,
    payload: File,
    now: u64,
) -> Result<LoadedCellRidgeArtifactV2, CellRidgeArtifactErrorV1> {
    Ok(LoadedCellRidgeArtifactV2 {
        inner: owner::load(
            &pin.numerical,
            &pin.expected_binding()?,
            owner,
            request,
            snapshot,
            payload,
            now,
        )?,
    })
}

pub struct LoadedCellRidgeArtifactV2 {
    inner: LoadedCellRidgeArtifactV1,
}

impl LoadedCellRidgeArtifactV2 {
    /// Reuse the existing fail-closed current registry/withdrawal consumer.
    /// The embedding host must also refresh source permission before and after use.
    pub fn with_head<T>(
        &mut self,
        owner: &LearningArtifactOwnerService,
        now: u64,
        consume: impl FnOnce(&CellHeadV1) -> T,
    ) -> Result<T, CellRidgeArtifactErrorV1> {
        self.inner.with_head(owner, now, consume)
    }
}
