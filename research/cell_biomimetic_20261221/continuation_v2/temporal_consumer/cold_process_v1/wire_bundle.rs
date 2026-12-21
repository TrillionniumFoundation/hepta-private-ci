//! Trusted-host restoration of the original volatile CAS view, not a durable owner.
//! Complete immutable records and original receipt fields are retained. No seal
//! operation repairs a cold record, and no Artifact publication is performed.
use super::*;
use serde::{Deserialize, Serialize};
use wire::{Hash, generation, hash, require, stable};

#[derive(Clone, Serialize, Deserialize)]
struct RefWire(String, [Hash; 3], u64);
impl RefWire {
    fn capture(v: &CasArtifactRefV1) -> Self {
        Self(v.artifact_id.to_string(), [v.content_digest, v.manifest_digest, v.compatibility_digest].map(Digest32::into_array), v.encoded_size_bytes)
    }
    fn restore(&self) -> PipelineResult<CasArtifactRefV1> {
        Ok(CasArtifactRefV1 { artifact_id: stable(&self.0)?, content_digest: hash(self.1[0]),
            manifest_digest: hash(self.1[1]), compatibility_digest: hash(self.1[2]), encoded_size_bytes: self.2 })
    }
}
#[derive(Clone, Serialize, Deserialize)]
struct ComponentWire(String, bool, RefWire, Option<Hash>, Hash);
impl ComponentWire {
    fn capture(v: &CellComponentRefV1) -> Self {
        Self(v.component_id.to_string(), v.mode == CellComponentModeV1::Cloned, RefWire::capture(&v.artifact),
            v.source_artifact_digest.map(Digest32::into_array), v.compatibility_digest.into_array())
    }
    fn restore(&self) -> PipelineResult<CellComponentRefV1> {
        Ok(CellComponentRefV1 { component_id: stable(&self.0)?,
            mode: if self.1 { CellComponentModeV1::Cloned } else { CellComponentModeV1::Reinitialized },
            artifact: self.2.restore()?, source_artifact_digest: self.3.map(hash), compatibility_digest: hash(self.4) })
    }
}
#[derive(Clone, Serialize, Deserialize)]
struct PredecessorWire(String, Hash, u64, Hash);
impl PredecessorWire {
    fn capture(v: &CellBundlePredecessorV1) -> Self {
        Self(v.bundle_id.to_string(), v.bundle_digest.into_array(), v.generation.get(), v.lineage_digest.into_array())
    }
    fn restore(&self) -> PipelineResult<CellBundlePredecessorV1> {
        Ok(CellBundlePredecessorV1 { bundle_id: stable(&self.0)?, bundle_digest: hash(self.1),
            generation: generation(self.2)?, lineage_digest: hash(self.3) })
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct BundleWire {
    ids: [String; 4], // bundle, cell, child, manifest
    generation: u64,
    hashes: [Hash; 7], // scope, lineage, state schema, optimizer, bundle, CAS root, manifest
    parent: Option<PredecessorWire>, rollback: Option<PredecessorWire>,
    base: RefWire, components: [ComponentWire; 2], entries: Vec<RefWire>,
}
impl BundleWire {
    fn capture(v: &CellParameterBundleV1) -> Self {
        Self { ids: [v.bundle_id.to_string(), v.identity.cell_id.to_string(), v.identity.child_id.to_string(), v.artifact_manifest.manifest_id.to_string()],
            generation: v.identity.generation.get(), hashes: [v.identity.scope_digest, v.identity.lineage_digest,
                v.state_schema_digest, v.optimizer_lineage_digest, v.bundle_digest, v.artifact_manifest.cas_root_digest,
                v.artifact_manifest.manifest_digest].map(Digest32::into_array),
            parent: v.parent_predecessor.as_ref().map(PredecessorWire::capture), rollback: v.rollback_target.as_ref().map(PredecessorWire::capture),
            base: RefWire::capture(&v.shared_base), components: [ComponentWire::capture(&v.adapter), ComponentWire::capture(&v.head)],
            entries: v.artifact_manifest.entries.iter().map(RefWire::capture).collect() }
    }
    fn restore(&self) -> PipelineResult<CellParameterBundleV1> {
        require(self.entries.len() == 3, "exact three component references")?;
        let value = CellParameterBundleV1 { bundle_id: stable(&self.ids[0])?,
            identity: CellIdentityV1 { cell_id: stable(&self.ids[1])?, child_id: stable(&self.ids[2])?,
                generation: generation(self.generation)?, scope_digest: hash(self.hashes[0]), lineage_digest: hash(self.hashes[1]) },
            parent_predecessor: self.parent.as_ref().map(PredecessorWire::restore).transpose()?,
            rollback_target: self.rollback.as_ref().map(PredecessorWire::restore).transpose()?,
            shared_base: self.base.restore()?, adapter: self.components[0].restore()?, head: self.components[1].restore()?,
            state_schema_digest: hash(self.hashes[2]), optimizer_lineage_digest: hash(self.hashes[3]), bundle_digest: hash(self.hashes[4]),
            artifact_manifest: CellArtifactManifestV1 { manifest_id: stable(&self.ids[3])?, cas_root_digest: hash(self.hashes[5]),
                manifest_digest: hash(self.hashes[6]), entries: self.entries.iter().map(RefWire::restore).collect::<PipelineResult<_>>()? } };
        value.validate()?;
        Ok(value)
    }
}
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
struct ReceiptWire([String; 2], u64, [Hash; 3]);
impl ReceiptWire {
    fn capture(v: &CellParameterBundleReceiptV1) -> PipelineResult<Self> {
        require(!v.authority.grants_any(), "bundle receipt has no authority")?;
        Ok(Self([v.operation_id.to_string(), v.bundle_id.to_string()], v.sequence,
            [v.bundle_digest, v.predecessor_head_digest, v.head_digest].map(Digest32::into_array)))
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct BundleOwnerWire { scope: Hash, head: Hash, records: Vec<(BundleWire, ReceiptWire)> }
impl BundleOwnerWire {
    pub fn capture(owner: &CellParameterBundleOwnerV1) -> PipelineResult<Self> {
        require(!owner.records().is_empty() && owner.records().len() <= 64, "bounded original bundle view")?;
        let mut clone = owner.clone();
        let mut predecessor = Digest32::ZERO;
        let mut records = Vec::new();
        for record in owner.records() {
            // Confirm the original fixture really used bundle-id append operations.
            // Only this in-memory clone receives an idempotent receipt lookup.
            let receipt = clone.append(predecessor, record.clone())?;
            require(receipt.disposition == CellParameterBundleAppendDispositionV1::IdempotentReplay, "original append operation exists")?;
            owner.replay_receipt(&receipt)?;
            predecessor = receipt.head_digest;
            records.push((BundleWire::capture(record), ReceiptWire::capture(&receipt)?));
        }
        require(predecessor == owner.head_digest(), "complete original bundle chain")?;
        Ok(Self { scope: owner.scope_digest().into_array(), head: predecessor.into_array(), records })
    }
    pub fn restore(&self, material: &FrozenScalarCreditMaterialV1) -> PipelineResult<CellParameterBundleOwnerV1> {
        require(!self.records.is_empty() && self.records.len() <= 64 && hash(self.scope) == material.request().scope.digest(), "original bundle scope")?;
        let mut view = CellParameterBundleOwnerV1::new(hash(self.scope))?;
        for (record, expected) in &self.records {
            let receipt = view.append(view.head_digest(), record.restore()?)?;
            require(&ReceiptWire::capture(&receipt)? == expected, "all original immutable CAS receipt fields")?;
        }
        require(view.head_digest() == hash(self.head) && view.head_digest() == material.source_receipt().bundle_owner_head
            && view.current().is_some_and(|b| b.bundle_digest == material.request().base_bundle_digest), "original trained bundle owner head")?;
        Ok(view)
    }
}
