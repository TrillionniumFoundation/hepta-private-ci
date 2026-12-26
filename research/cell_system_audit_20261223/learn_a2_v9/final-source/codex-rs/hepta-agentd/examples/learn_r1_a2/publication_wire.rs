//! Exact research serialization of the original owner structures, not a new
//! authority format. Actual owner/view validation remains mandatory on read.
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    pub artifact_id: String,
    pub kind: String,
    pub generation: u64,
    pub provenance: String,
    pub source_dataset_digests: Vec<String>,
    pub lineage_digests: Vec<String>,
    pub predecessor_ids: Vec<String>,
    pub rollback_predecessor: Option<String>,
    pub bytes_digest: String,
    pub encoded_size_bytes: u64,
    pub training_code_digest: String,
    pub runtime_tuple_digest: String,
    pub device_profile_digest: String,
    pub objective_class_digest: String,
    pub compatibility_digest: String,
    pub schema_profile_digest: String,
    pub normalization_digest: String,
    pub producer_id: String,
    pub created_at: u64,
    pub expires_at: u64,
}
impl Manifest {
    pub fn from_actual(m: &LearningArtifactManifestV2) -> Self {
        Self {
            artifact_id: m.artifact_id.to_string(),
            kind: "parameters".into(),
            generation: m.generation.get(),
            provenance: "dataset_derived".into(),
            source_dataset_digests: m
                .source_dataset_digests
                .iter()
                .map(ToString::to_string)
                .collect(),
            lineage_digests: m.lineage_digests.iter().map(ToString::to_string).collect(),
            predecessor_ids: m.predecessor_ids.iter().map(ToString::to_string).collect(),
            rollback_predecessor: m.rollback_predecessor.as_ref().map(ToString::to_string),
            bytes_digest: m.bytes_digest.to_string(),
            encoded_size_bytes: m.encoded_size_bytes,
            training_code_digest: m.training_code_digest.to_string(),
            runtime_tuple_digest: m.runtime_tuple_digest.to_string(),
            device_profile_digest: m.device_profile_digest.to_string(),
            objective_class_digest: m.objective_class_digest.to_string(),
            compatibility_digest: m.compatibility_digest.to_string(),
            schema_profile_digest: m.schema_profile_digest.to_string(),
            normalization_digest: m.normalization_digest.to_string(),
            producer_id: m.producer_id.to_string(),
            created_at: m.created_at,
            expires_at: m.expires_at,
        }
    }
    pub fn actual(&self) -> Result<LearningArtifactManifestV2> {
        ensure!(
            self.kind == "parameters" && self.provenance == "dataset_derived",
            "fixed original manifest profile"
        );
        let digests = |values: &[String]| -> Result<Vec<Digest32>> {
            values.iter().map(|s| Ok(s.parse()?)).collect()
        };
        Ok(LearningArtifactManifestV2 {
            artifact_id: StableId::new(self.artifact_id.clone())?,
            kind: ArtifactKind::Parameters,
            generation: Generation::new(self.generation)?,
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: digests(&self.source_dataset_digests)?,
            lineage_digests: digests(&self.lineage_digests)?,
            predecessor_ids: self
                .predecessor_ids
                .iter()
                .map(|s| StableId::new(s.clone()))
                .collect::<std::result::Result<_, _>>()?,
            rollback_predecessor: self
                .rollback_predecessor
                .as_ref()
                .map(|s| StableId::new(s.clone()))
                .transpose()?,
            bytes_digest: self.bytes_digest.parse()?,
            encoded_size_bytes: self.encoded_size_bytes,
            training_code_digest: self.training_code_digest.parse()?,
            runtime_tuple_digest: self.runtime_tuple_digest.parse()?,
            device_profile_digest: self.device_profile_digest.parse()?,
            objective_class_digest: self.objective_class_digest.parse()?,
            compatibility_digest: self.compatibility_digest.parse()?,
            schema_profile_digest: self.schema_profile_digest.parse()?,
            normalization_digest: self.normalization_digest.parse()?,
            producer_id: StableId::new(self.producer_id.clone())?,
            created_at: self.created_at,
            expires_at: self.expires_at,
        })
    }
}
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Anchor {
    pub withdrawal_scope_digest: String,
    pub binding: String,
    pub registry_id: String,
    pub generation: u64,
    pub head_digest: String,
    pub predecessor_head_digest: String,
    pub authority_epoch: u64,
    pub signer_id: String,
    pub signing_key_digest: String,
    pub issued_at: u64,
    pub expires_at: u64,
    pub signature: Vec<u8>,
}
impl Anchor {
    pub fn from_actual(value: &SignedCurrentArtifactHeadV1) -> Self {
        let w = &value.witness;
        Self {
            withdrawal_scope_digest: value.withdrawal_scope_digest.to_string(),
            binding: value.binding.to_string(),
            registry_id: w.registry_id.to_string(),
            generation: w.generation.get(),
            head_digest: w.head_digest.to_string(),
            predecessor_head_digest: w.predecessor_head_digest.to_string(),
            authority_epoch: w.authority_epoch,
            signer_id: w.signer_id.to_string(),
            signing_key_digest: w.signing_key_digest.to_string(),
            issued_at: w.issued_at,
            expires_at: w.expires_at,
            signature: value.signature.to_vec(),
        }
    }
    pub fn actual(&self) -> Result<SignedCurrentArtifactHeadV1> {
        Ok(SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.withdrawal_scope_digest.parse()?,
            binding: self.binding.parse()?,
            witness: RegistryHeadWitnessV1 {
                registry_id: StableId::new(self.registry_id.clone())?,
                generation: Generation::new(self.generation)?,
                head_digest: self.head_digest.parse()?,
                predecessor_head_digest: self.predecessor_head_digest.parse()?,
                authority_epoch: self.authority_epoch,
                signer_id: StableId::new(self.signer_id.clone())?,
                signing_key_digest: self.signing_key_digest.parse()?,
                issued_at: self.issued_at,
                expires_at: self.expires_at,
            },
            signature: self.signature.as_slice().try_into()?,
        })
    }
}
