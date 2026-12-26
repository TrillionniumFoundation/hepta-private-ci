//! Private bounded lookup descriptors. Decoding these values grants no use.
//! Actual owner ACK/signatures and original journal/Memory validate every read.
use super::operator_action_sample::OperatorResult;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::path::PathBuf;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ManifestRecordV1 {
    artifact_id: String,
    generation: u64,
    datasets: Vec<String>,
    lineage: Vec<String>,
    predecessors: Vec<String>,
    rollback_predecessor: Option<String>,
    bytes_digest: String,
    encoded_size_bytes: u64,
    training_code_digest: String,
    runtime_tuple_digest: String,
    device_profile_digest: String,
    objective_class_digest: String,
    compatibility_digest: String,
    schema_profile_digest: String,
    normalization_digest: String,
    producer_id: String,
    created_at: u64,
    expires_at: u64,
}
impl ManifestRecordV1 {
    pub(crate) fn encode(value: &LearningArtifactManifestV2) -> OperatorResult<Self> {
        if value.kind != ArtifactKind::Policy
            || value.provenance_mode != ProvenanceModeV1::DatasetDerived
        {
            return Err("operator publication descriptor requires dataset-derived Policy".into());
        }
        Ok(Self {
            artifact_id: value.artifact_id.to_string(),
            generation: value.generation.get(),
            datasets: value
                .source_dataset_digests
                .iter()
                .map(ToString::to_string)
                .collect(),
            lineage: value
                .lineage_digests
                .iter()
                .map(ToString::to_string)
                .collect(),
            predecessors: value
                .predecessor_ids
                .iter()
                .map(ToString::to_string)
                .collect(),
            rollback_predecessor: value.rollback_predecessor.as_ref().map(ToString::to_string),
            bytes_digest: value.bytes_digest.to_string(),
            encoded_size_bytes: value.encoded_size_bytes,
            training_code_digest: value.training_code_digest.to_string(),
            runtime_tuple_digest: value.runtime_tuple_digest.to_string(),
            device_profile_digest: value.device_profile_digest.to_string(),
            objective_class_digest: value.objective_class_digest.to_string(),
            compatibility_digest: value.compatibility_digest.to_string(),
            schema_profile_digest: value.schema_profile_digest.to_string(),
            normalization_digest: value.normalization_digest.to_string(),
            producer_id: value.producer_id.to_string(),
            created_at: value.created_at,
            expires_at: value.expires_at,
        })
    }
    pub(crate) fn decode(&self) -> OperatorResult<ValidatedArtifactManifestV2> {
        let digests = |values: &[String]| -> OperatorResult<Vec<Digest32>> {
            values
                .iter()
                .map(|v| v.parse().map_err(Into::into))
                .collect()
        };
        Ok(validate_artifact_manifest_v2(
            LearningArtifactManifestV2 {
                artifact_id: StableId::new(&self.artifact_id)?,
                kind: ArtifactKind::Policy,
                generation: Generation::new(self.generation)?,
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: digests(&self.datasets)?,
                lineage_digests: digests(&self.lineage)?,
                predecessor_ids: self
                    .predecessors
                    .iter()
                    .map(|v| StableId::new(v).map_err(Into::into))
                    .collect::<OperatorResult<Vec<_>>>()?,
                rollback_predecessor: self
                    .rollback_predecessor
                    .as_ref()
                    .map(StableId::new)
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
                producer_id: StableId::new(&self.producer_id)?,
                created_at: self.created_at,
                expires_at: self.expires_at,
            },
            self.created_at,
        )?)
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct HeadRecordV1 {
    pub generation: u64,
    pub head: String,
    predecessor: String,
    issued_at: u64,
    expires_at: u64,
    signature: Vec<u8>,
}
impl HeadRecordV1 {
    pub(crate) fn encode(value: &SignedCurrentArtifactHeadV1) -> Self {
        Self {
            generation: value.witness.generation.get(),
            head: value.witness.head_digest.to_string(),
            predecessor: value.witness.predecessor_head_digest.to_string(),
            issued_at: value.witness.issued_at,
            expires_at: value.witness.expires_at,
            signature: value.signature.to_vec(),
        }
    }
    pub(crate) fn decode(
        &self,
        authority: &AuthorityRecordV1,
    ) -> OperatorResult<SignedCurrentArtifactHeadV1> {
        Ok(SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: authority.withdrawal_scope.parse()?,
            binding: authority.storage_binding.parse()?,
            witness: RegistryHeadWitnessV1 {
                registry_id: StableId::new(&authority.registry_id)?,
                generation: Generation::new(self.generation)?,
                head_digest: self.head.parse()?,
                predecessor_head_digest: self.predecessor.parse()?,
                authority_epoch: 1,
                signer_id: StableId::new(&authority.issuer_id)?,
                signing_key_digest: Digest32::of_bytes(&authority.verifying_key),
                issued_at: self.issued_at,
                expires_at: self.expires_at,
            },
            signature: self
                .signature
                .clone()
                .try_into()
                .map_err(|_| "invalid original head signature length")?,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct AuthorityRecordV1 {
    pub schema: String,
    pub original_config_sha256: String,
    pub issuer_id: String,
    pub registry_id: String,
    pub producer_id: String,
    pub lease_id: String,
    pub withdrawal_scope: String,
    pub storage_binding: String,
    pub verifying_key: [u8; 32],
    pub issued_at: u64,
    pub expires_at: u64,
    pub writer_signature: Vec<u8>,
}
impl AuthorityRecordV1 {
    pub(crate) fn configuration(
        &self,
        root: PathBuf,
        withdrawal_registry: DatasetWithdrawalRegistry,
        required: Option<&HeadRecordV1>,
        now: u64,
    ) -> OperatorResult<LearningArtifactOwnerServiceConfigV1> {
        if self.schema != "hepta.operator.artifact-authority.same-user.v1"
            || self.issued_at >= self.expires_at
            || self.expires_at - self.issued_at > 300
            || self.verifying_key == [0; 32]
        {
            return Err("invalid original operator Artifact authority profile".into());
        }
        let signer = TrustedArtifactSignerV1 {
            signer_id: StableId::new(&self.issuer_id)?,
            verifying_key: self.verifying_key,
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: self.issued_at,
            expires_at: self.expires_at,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: StableId::new(&self.registry_id)?,
            withdrawal_scope_digest: self.withdrawal_scope.parse()?,
            minimum_registry_generation: Generation::new(1)?,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let lease = SignedArtifactWriterLeaseV1 {
            lease_id: StableId::new(&self.lease_id)?,
            producer_id: StableId::new(&self.producer_id)?,
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            signer_id: signer_id(self)?,
            signing_key_digest: Digest32::of_bytes(&self.verifying_key),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: self.issued_at,
            expires_at: self.expires_at,
            signature: self
                .writer_signature
                .clone()
                .try_into()
                .map_err(|_| "invalid original writer signature length")?,
        };
        Ok(LearningArtifactOwnerServiceConfigV1 {
            root,
            trust,
            writer_lease: lease,
            required_current_head: required.map(|v| v.decode(self)).transpose()?,
            withdrawal_registry,
            storage_binding: self.storage_binding.parse()?,
            now,
        })
    }
}
fn signer_id(value: &AuthorityRecordV1) -> OperatorResult<StableId> {
    Ok(StableId::new(&value.issuer_id)?)
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct WithdrawalReceiptRecordV1 {
    binding: String,
    scope: String,
    head: String,
    file: String,
    records: usize,
    bytes: usize,
}
impl WithdrawalReceiptRecordV1 {
    pub(crate) fn encode(value: DatasetWithdrawalSnapshotReceiptV1) -> Self {
        Self {
            binding: value.binding.to_string(),
            scope: value.scope_digest.to_string(),
            head: value.head_digest.to_string(),
            file: value.file_digest.to_string(),
            records: value.records,
            bytes: value.encoded_bytes,
        }
    }
    pub(crate) fn decode(&self) -> OperatorResult<DatasetWithdrawalSnapshotReceiptV1> {
        Ok(DatasetWithdrawalSnapshotReceiptV1 {
            binding: self.binding.parse()?,
            scope_digest: self.scope.parse()?,
            head_digest: self.head.parse()?,
            file_digest: self.file.parse()?,
            records: self.records,
            encoded_bytes: self.bytes,
        })
    }
    pub(crate) fn filename(&self) -> String {
        format!("withdrawal-{}.snapshot", self.records)
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct PublicationRecordV1 {
    pub schema: String,
    pub original_config_sha256: String,
    pub original_candidate_sha256: String,
    pub operation_id: String,
    pub manifest: ManifestRecordV1,
    pub ancestors: Vec<ManifestRecordV1>,
    pub withdrawal_scope: String,
    pub original_withdrawal_head: String,
    pub admitted_at: u64,
    pub admission_digest: String,
    pub head: HeadRecordV1,
    pub request_now: u64,
}
impl PublicationRecordV1 {
    pub(crate) fn encode(
        original_config: Digest32,
        request: &LearningArtifactPublishRequestV1,
        ancestors: &[ValidatedArtifactManifestV2],
    ) -> OperatorResult<Self> {
        Ok(Self {
            schema: "hepta.operator.original-artifact-publication.v1".into(),
            original_config_sha256: original_config.to_string(),
            original_candidate_sha256: Digest32::of_bytes(&request.payload).to_string(),
            operation_id: request.operation_id.to_string(),
            manifest: ManifestRecordV1::encode(&request.admission.validated_manifest.manifest)?,
            ancestors: ancestors
                .iter()
                .map(|m| ManifestRecordV1::encode(&m.manifest))
                .collect::<OperatorResult<Vec<_>>>()?,
            withdrawal_scope: request.admission.withdrawal_scope_digest.to_string(),
            original_withdrawal_head: request.admission.withdrawal_head_digest.to_string(),
            admitted_at: request.admission.admitted_at,
            admission_digest: request.admission.admission_digest.to_string(),
            head: HeadRecordV1::encode(&request.signed_current_head),
            request_now: request.now,
        })
    }
    pub(crate) fn decode(
        &self,
        authority: &AuthorityRecordV1,
        payload: Vec<u8>,
    ) -> OperatorResult<LearningArtifactPublishRequestV1> {
        if self.schema != "hepta.operator.original-artifact-publication.v1"
            || self.ancestors.is_empty()
            || self.ancestors.len() > 64
            || self.original_candidate_sha256 != Digest32::of_bytes(&payload).to_string()
        {
            return Err("invalid bounded original Artifact publication descriptor".into());
        }
        let admission = WithdrawalBoundArtifactAdmissionV3 {
            validated_manifest: self.manifest.decode()?,
            withdrawal_scope_digest: self.withdrawal_scope.parse()?,
            withdrawal_head_digest: self.original_withdrawal_head.parse()?,
            admitted_at: self.admitted_at,
            admission_digest: self.admission_digest.parse()?,
            authority: AuthorityPosture::DENY_ALL,
        };
        verify_artifact_admission_v3(
            &admission,
            admission.withdrawal_head_digest,
            admission.admitted_at,
        )?;
        let head = self.head.decode(authority)?;
        Ok(LearningArtifactPublishRequestV1 {
            operation_id: StableId::new(&self.operation_id)?,
            admission,
            payload,
            expected_registry_predecessor_head: head.witness.predecessor_head_digest,
            signed_current_head: head,
            now: self.request_now,
        })
    }
}
