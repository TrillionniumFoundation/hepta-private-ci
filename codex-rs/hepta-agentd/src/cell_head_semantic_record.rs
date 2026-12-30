//! Bounded canonical record and exact live bundle/component binding.
use std::collections::BTreeSet;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::CasArtifactRefV1;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellHeadLearningDeclarationV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::CellHeadSemanticErrorV1 as E;
use super::MAX_BYTES;
use super::SCHEMA;
use super::cell_head_direct_q24_contract_v1;
use super::cell_head_semantic_record_schema_v1;
use crate::LoadedPublishedCellHeadV1;

/// Private wire data never becomes an observed/authorized capability by parsing.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Wire {
    schema: String,
    publisher_id: String,
    bundle_id: String,
    bundle_digest: String,
    bundle_scope_digest: String,
    bundle_owner_head_digest: String,
    bundle_generation: u64,
    cell_id: String,
    head_artifact_id: String,
    head_content_digest: String,
    head_manifest_digest: String,
    head_digest: String,
    head_generation: u64,
    encoder_digest: String,
    feature_width: u64,
    ordered_action_ids: Vec<String>,
    lambda_q24: i64,
    contract_digest: String,
}

pub(super) struct Record {
    wire: Wire,
    pub payload: Vec<u8>,
    pub contract: HeadLearningContractV1,
    pub publisher: StableId,
    pub datasets: Vec<Digest32>,
    pub lineage: Vec<Digest32>,
    source_head_digest: Digest32,
    cell_id: StableId,
}

impl Wire {
    pub fn decode(bytes: &[u8]) -> Result<Self, E> {
        if bytes.is_empty() || bytes.len() > MAX_BYTES {
            return Err(E::Binding("record byte bound"));
        }
        let wire: Self = serde_json::from_slice(bytes)?;
        if wire.schema != SCHEMA || serde_json::to_vec(&wire)? != bytes {
            return Err(E::Binding("canonical record"));
        }
        Ok(wire)
    }

    pub fn capture_current(
        &self,
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        published_head: &mut LoadedPublishedCellHeadV1,
        now: u64,
    ) -> Result<Record, E> {
        let publisher = StableId::new(self.publisher_id.clone())
            .map_err(|_| E::Binding("publisher identifier"))?;
        if !(1..=16).contains(&self.ordered_action_ids.len()) {
            return Err(E::Binding("action bound"));
        }
        let actions = self.ordered_action_ids.iter()
            .map(|value| StableId::new(value.clone()).map_err(|_| E::Binding("action identifier")))
            .collect::<Result<Vec<_>, _>>()?;
        let record = Record::capture(artifacts, bundles, published_head, publisher, actions,
            self.lambda_q24, now)?;
        if record.wire != *self {
            return Err(E::Binding("current record differs"));
        }
        Ok(record)
    }
}

impl Record {
    pub fn capture(
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        published_head: &mut LoadedPublishedCellHeadV1,
        publisher: StableId,
        actions: Vec<StableId>,
        lambda_q24: i64,
        now: u64,
    ) -> Result<Self, E> {
        let (head, previous, manifest) = published_head.with_current_head(
            artifacts, now, |head, declaration, manifest| {
                (head.clone(), declaration.clone(), manifest.clone())
            })?;
        let bundle = bundles.current().ok_or(E::Binding("empty bundle owner"))?;
        bundle.validate()?;
        if bundle.identity.scope_digest != bundles.scope_digest()
            || bundle.identity.cell_id != *head.cell_id()
            || !matches_reference(&bundle.head.artifact, &manifest)
        {
            return Err(E::Binding("current bundle and head"));
        }
        let contract = cell_head_direct_q24_contract_v1(&head, actions, lambda_q24)?;
        let old = &previous.contract;
        if old.encoder_digest != contract.encoder_digest
            || old.feature_schema_digest != contract.feature_schema_digest
            || old.normalization_digest != contract.normalization_digest
            || old.target_units_digest != contract.target_units_digest
            || old.objective_digest != contract.objective_digest
            || old.feature_width != contract.feature_width
            || old.action_ids != contract.action_ids
        {
            return Err(E::Binding("published head has different declared semantics"));
        }
        // Bundle and head generations are distinct counters. Only the numeric
        // current head supplies the next learning contract's generation/prior.
        let mut datasets = BTreeSet::new();
        let mut lineage = BTreeSet::from([
            bundle.bundle_digest, bundles.head_digest(), head.head_digest(),
            manifest.manifest_digest, contract.digest()?,
        ]);
        for component in &bundle.artifact_manifest.entries {
            let current = artifacts.current_artifact_view_v2(&component.artifact_id, now)?;
            if !matches_reference(component, current.manifest()) {
                return Err(E::Binding("bundle component readback"));
            }
            datasets.extend(current.manifest().manifest.source_dataset_digests.iter().copied());
            lineage.insert(current.manifest().manifest_digest);
            artifacts.revalidate_current_artifact_view_v2(&current, now)?;
        }
        let wire = Wire {
            schema: SCHEMA.to_owned(),
            publisher_id: publisher.to_string(),
            bundle_id: bundle.bundle_id.to_string(),
            bundle_digest: bundle.bundle_digest.to_string(),
            bundle_scope_digest: bundles.scope_digest().to_string(),
            bundle_owner_head_digest: bundles.head_digest().to_string(),
            bundle_generation: bundle.identity.generation.get(),
            cell_id: head.cell_id().to_string(),
            head_artifact_id: manifest.manifest.artifact_id.to_string(),
            head_content_digest: manifest.manifest.bytes_digest.to_string(),
            head_manifest_digest: manifest.manifest_digest.to_string(),
            head_digest: head.head_digest().to_string(),
            head_generation: head.generation().get(),
            encoder_digest: head.encoder_digest().to_string(),
            feature_width: head.input_width() as u64,
            ordered_action_ids: contract.action_ids.iter().map(ToString::to_string).collect(),
            lambda_q24,
            contract_digest: contract.digest()?.to_string(),
        };
        let payload = serde_json::to_vec(&wire)?;
        if payload.len() > MAX_BYTES {
            return Err(E::Binding("record byte bound"));
        }
        Ok(Self {
            wire, payload, contract, publisher,
            datasets: datasets.into_iter().collect(),
            lineage: lineage.into_iter().collect(),
            source_head_digest: head.head_digest(),
            cell_id: head.cell_id().clone(),
        })
    }

    pub fn refresh(
        &self,
        artifacts: &LearningArtifactOwnerService,
        bundles: &CellParameterBundleOwnerV1,
        head: &mut LoadedPublishedCellHeadV1,
        now: u64,
    ) -> Result<Self, E> {
        self.wire.capture_current(artifacts, bundles, head, now)
    }

    pub fn validate_manifest(&self, manifest: &ValidatedArtifactManifestV2, now: u64) -> Result<(), E> {
        if validate_artifact_manifest_v2(manifest.manifest.clone(), now)? != *manifest {
            return Err(E::Binding("semantic manifest seal"));
        }
        let value = &manifest.manifest;
        let provenance = if self.datasets.is_empty() {
            ProvenanceModeV1::DatasetIndependent
        } else {
            ProvenanceModeV1::DatasetDerived
        };
        // These are metadata Parameters. Existing predecessor edges mean
        // same-kind version ancestry, not heterogeneous bundle dependencies.
        if value.kind != ArtifactKind::Parameters
            || value.generation != self.contract.generation
            || value.producer_id != self.publisher
            || value.provenance_mode != provenance
            || value.source_dataset_digests != self.datasets
            || !value.predecessor_ids.is_empty()
            || value.rollback_predecessor.is_some()
            || value.bytes_digest != Digest32::of_bytes(&self.payload)
            || value.encoded_size_bytes != self.payload.len() as u64
            || value.objective_class_digest != self.contract.objective_digest
            || value.compatibility_digest != self.contract.digest()?
            || value.normalization_digest != self.contract.normalization_digest
            || value.schema_profile_digest != cell_head_semantic_record_schema_v1()
            || self.lineage.iter().any(|digest| !value.lineage_digests.contains(digest))
        {
            return Err(E::Binding("semantic manifest binding"));
        }
        Ok(())
    }

    pub fn declaration_for_features(&self, features: &SharedFeatureBatchV1) -> Result<CellHeadLearningDeclarationV1, E> {
        if features.encoder_digest() != self.contract.encoder_digest
            || features.generation() != self.contract.generation
            || features.features_for_cell(&self.cell_id).map(|values| values.len())
                != Some(self.contract.feature_width)
        {
            return Err(E::Binding("actual feature projection"));
        }
        Ok(CellHeadLearningDeclarationV1 {
            semantic_owner_record_digest: Digest32::of_bytes(&self.payload),
            source_head_digest: self.source_head_digest,
            contract: self.contract.clone(),
        })
    }
}

fn matches_reference(reference: &CasArtifactRefV1, actual: &ValidatedArtifactManifestV2) -> bool {
    reference.artifact_id == actual.manifest.artifact_id
        && reference.content_digest == actual.manifest.bytes_digest
        && reference.manifest_digest == actual.manifest_digest
        && reference.compatibility_digest == actual.manifest.compatibility_digest
        && reference.encoded_size_bytes == actual.manifest.encoded_size_bytes
}
