//! Exact host-declared anchor and retained-partition sources for campaign use.
//!
//! These records bind identities to the verified payload and signed manifest.
//! They are not credentials. The host authenticates the original anchor source,
//! each contribution source, semantic owner and current permissions separately.

use std::collections::BTreeMap;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::LoadedAnchoredCellHeadPayloadV1;
use codex_hepta_neuron::cell_head_campaign_payload_schema_v1;
use codex_hepta_types::StableId;

use crate::CellHeadPublicationErrorV1;
use crate::CellHeadPublicationSourceV1;

/// Actual anchor provenance plus the complete currently retained source map.
///
/// The host must establish that anchor describes the original numerical
/// anchor. Every partition key and binding is checked against the decoded
/// payload. Empty restoration retains anchor provenance and DatasetDerived;
/// removing observations never grants dataset-independent use.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadCampaignPublicationSourcesV1 {
    pub anchor: CellHeadPublicationSourceV1,
    pub partitions: BTreeMap<StableId, CellHeadPublicationSourceV1>,
}

pub(super) fn validate_campaign_binding(
    model: &LoadedAnchoredCellHeadPayloadV1,
    sources: &CellHeadCampaignPublicationSourcesV1,
    manifest: &ValidatedArtifactManifestV2,
    now: u64,
) -> Result<(), CellHeadPublicationErrorV1> {
    use CellHeadPublicationErrorV1 as E;
    if validate_artifact_manifest_v2(manifest.manifest.clone(), now)? != *manifest {
        return Err(E::Binding("manifest digest"));
    }
    if sources.partitions.len() != model.partition_source_bindings().len()
        || model.partition_source_bindings().any(|(id, expected)| {
            sources
                .partitions
                .get(id)
                .is_none_or(|source| source.binding_digest() != expected)
        })
    {
        return Err(E::Binding("campaign source coverage"));
    }
    let mut datasets = Vec::with_capacity(sources.partitions.len() + 1);
    for source in std::iter::once(&sources.anchor).chain(sources.partitions.values()) {
        if source.dataset_digest.is_zero() || source.source_use_digest.is_zero() {
            return Err(E::Binding("campaign source identity"));
        }
        datasets.push(source.dataset_digest);
    }
    datasets.sort_unstable();
    datasets.dedup();
    let declaration = model.declaration();
    let contract = &declaration.contract;
    let contract_digest = contract
        .digest()
        .map_err(|_| E::Binding("learning contract"))?;
    let value = &manifest.manifest;
    if value.kind != ArtifactKind::Policy
        || value.generation != model.head().generation()
        || value.provenance_mode != ProvenanceModeV1::DatasetDerived
        || value.source_dataset_digests != datasets
        || value.bytes_digest != model.payload_digest()
        || value.objective_class_digest != contract.objective_digest
        || value.compatibility_digest != contract_digest
        || value.schema_profile_digest != cell_head_campaign_payload_schema_v1()
        || value.normalization_digest != contract.normalization_digest
    {
        return Err(E::Binding("campaign manifest"));
    }
    if [
        model.campaign_digest(),
        model.parent_campaign_digest(),
        model.window_digest(),
        model.head().head_digest(),
        model.anchor_head().head_digest(),
        declaration.semantic_owner_record_digest,
        declaration.source_head_digest,
        contract.encoder_digest,
        contract_digest,
        sources.anchor.binding_digest(),
    ]
    .into_iter()
    .chain(model.statistics_digest())
    .chain(
        sources
            .partitions
            .values()
            .map(CellHeadPublicationSourceV1::binding_digest),
    )
    .any(|digest| !value.lineage_digests.contains(&digest))
    {
        return Err(E::Binding("campaign lineage"));
    }
    Ok(())
}
