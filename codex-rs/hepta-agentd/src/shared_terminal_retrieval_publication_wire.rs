//! Private historical wire mirrors. These carry claims, not verified owners.
//! Unknown fields (including authority, CURRENT floors, leases and model slots)
//! are rejected. The configured original owners reverify every decoded claim.

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RegistryHeadWitnessV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_learning_artifacts::WithdrawalBoundArtifactAdmissionV3;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::DecisionReplayBindingV1;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;

const SCHEMA: &str = "hepta.agentd.retrieval-publication-history.v1";

fn malformed() -> SharedTerminalCellError {
    SharedTerminalCellError::Binding("historical publication metadata")
}
fn digest(value: &str) -> Result<Digest32, SharedTerminalCellError> {
    value.parse().map_err(|_| malformed())
}
fn id(value: &str) -> Result<StableId, SharedTerminalCellError> {
    StableId::new(value).map_err(|_| malformed())
}
fn agent(value: &str) -> Result<AgentId, SharedTerminalCellError> {
    AgentId::parse(value).map_err(|_| malformed())
}
fn generation(value: u64) -> Result<Generation, SharedTerminalCellError> {
    Generation::new(value).map_err(|_| malformed())
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Profile {
    artifact_id: String,
    producer_id: String,
    generation: u64,
    sensor_id: String,
    objective_digest: String,
    run_snapshot_digest: String,
    unit_profile_digest: String,
    action_ids: Vec<String>,
    minimum_samples_per_action: usize,
}
impl Profile {
    fn from_value(value: &TerminalCellProfileV1) -> Self {
        Self {
            artifact_id: value.artifact_id.to_string(),
            producer_id: value.producer_id.to_string(),
            generation: value.generation.get(),
            sensor_id: value.sensor_id.to_string(),
            objective_digest: value.objective_digest.to_string(),
            run_snapshot_digest: value.run_snapshot_digest.to_string(),
            unit_profile_digest: value.unit_profile_digest.to_string(),
            action_ids: value.action_ids.iter().map(ToString::to_string).collect(),
            minimum_samples_per_action: value.minimum_samples_per_action,
        }
    }
    fn into_value(self) -> Result<TerminalCellProfileV1, SharedTerminalCellError> {
        if !(1..=128).contains(&self.action_ids.len())
            || !(1..=4096).contains(&self.minimum_samples_per_action)
        {
            return Err(malformed());
        }
        Ok(TerminalCellProfileV1 {
            artifact_id: id(&self.artifact_id)?,
            producer_id: id(&self.producer_id)?,
            generation: generation(self.generation)?,
            sensor_id: id(&self.sensor_id)?,
            objective_digest: digest(&self.objective_digest)?,
            run_snapshot_digest: digest(&self.run_snapshot_digest)?,
            unit_profile_digest: digest(&self.unit_profile_digest)?,
            action_ids: self
                .action_ids
                .iter()
                .map(|value| id(value))
                .collect::<Result<_, _>>()?,
            minimum_samples_per_action: self.minimum_samples_per_action,
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Evidence {
    evidence_id: String,
    principal_id: String,
    role: String,
    trust_digest: String,
    scope_digest: String,
    objective_digest: String,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload_digest: String,
    signature: Vec<u8>,
}
impl Evidence {
    fn from_value(value: &SignedLearningEvidenceV1) -> Result<Self, SharedTerminalCellError> {
        if value.role != LearningEvidenceRoleV1::Generator {
            return Err(malformed());
        }
        Ok(Self {
            evidence_id: value.evidence_id.to_string(),
            principal_id: value.principal_id.to_string(),
            role: "generator".into(),
            trust_digest: value.trust_digest.to_string(),
            scope_digest: value.scope_digest.to_string(),
            objective_digest: value.objective_digest.to_string(),
            authority_epoch: value.authority_epoch,
            issued_at: value.issued_at,
            expires_at: value.expires_at,
            payload_digest: value.payload_digest.to_string(),
            signature: value.signature.to_vec(),
        })
    }
    fn into_value(self) -> Result<SignedLearningEvidenceV1, SharedTerminalCellError> {
        if self.role != "generator" {
            return Err(malformed());
        }
        Ok(SignedLearningEvidenceV1 {
            evidence_id: id(&self.evidence_id)?,
            principal_id: id(&self.principal_id)?,
            role: LearningEvidenceRoleV1::Generator,
            trust_digest: digest(&self.trust_digest)?,
            scope_digest: digest(&self.scope_digest)?,
            objective_digest: digest(&self.objective_digest)?,
            authority_epoch: self.authority_epoch,
            issued_at: self.issued_at,
            expires_at: self.expires_at,
            payload_digest: digest(&self.payload_digest)?,
            signature: self.signature.try_into().map_err(|_| malformed())?,
        })
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Binding {
    dataset_digest: String,
    decision_record_id: String,
    decision_event_digest: String,
    decision_support_digest: String,
    source_owner: String,
    source_policy_id: String,
    source_policy_revision: u64,
    source_support_digest: String,
    consumer: String,
    consumer_workspace_digest: String,
    parameter_scope: String,
    artifact_consumer: String,
    evidence: Evidence,
}
impl Binding {
    fn from_value(value: &SignedDecisionReplayBindingV1) -> Result<Self, SharedTerminalCellError> {
        let b = &value.binding;
        Ok(Self {
            dataset_digest: b.dataset_digest.to_string(),
            decision_record_id: b.decision_record_id.to_string(),
            decision_event_digest: b.decision_event_digest.to_string(),
            decision_support_digest: b.decision_support_digest.to_string(),
            source_owner: b.source_owner.to_string(),
            source_policy_id: b.source_policy_id.to_string(),
            source_policy_revision: b.source_policy_revision,
            source_support_digest: b.source_support_digest.to_string(),
            consumer: b.consumer.to_string(),
            consumer_workspace_digest: b.consumer_workspace_digest.to_string(),
            parameter_scope: b.parameter_scope.clone(),
            artifact_consumer: b.artifact_consumer.to_string(),
            evidence: Evidence::from_value(&value.evidence)?,
        })
    }
    fn into_value(self) -> Result<SignedDecisionReplayBindingV1, SharedTerminalCellError> {
        let value = SignedDecisionReplayBindingV1 {
            binding: DecisionReplayBindingV1 {
                dataset_digest: digest(&self.dataset_digest)?,
                decision_record_id: id(&self.decision_record_id)?,
                decision_event_digest: digest(&self.decision_event_digest)?,
                decision_support_digest: digest(&self.decision_support_digest)?,
                source_owner: agent(&self.source_owner)?,
                source_policy_id: digest(&self.source_policy_id)?,
                source_policy_revision: self.source_policy_revision,
                source_support_digest: digest(&self.source_support_digest)?,
                consumer: agent(&self.consumer)?,
                consumer_workspace_digest: digest(&self.consumer_workspace_digest)?,
                parameter_scope: self.parameter_scope,
                artifact_consumer: agent(&self.artifact_consumer)?,
            },
            evidence: self.evidence.into_value()?,
        };
        crate::decision_replay_binding_payload_v1(&value.binding)?;
        Ok(value)
    }
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    artifact_id: String,
    kind: String,
    generation: u64,
    provenance_mode: String,
    source_dataset_digests: Vec<String>,
    lineage_digests: Vec<String>,
    predecessor_ids: Vec<String>,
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
impl Manifest {
    fn from_value(v: &LearningArtifactManifestV2) -> Result<Self, SharedTerminalCellError> {
        if v.kind != ArtifactKind::Policy || v.provenance_mode != ProvenanceModeV1::DatasetDerived {
            return Err(malformed());
        }
        Ok(Self {
            artifact_id: v.artifact_id.to_string(),
            kind: "policy".into(),
            generation: v.generation.get(),
            provenance_mode: "dataset-derived".into(),
            source_dataset_digests: v
                .source_dataset_digests
                .iter()
                .map(ToString::to_string)
                .collect(),
            lineage_digests: v.lineage_digests.iter().map(ToString::to_string).collect(),
            predecessor_ids: v.predecessor_ids.iter().map(ToString::to_string).collect(),
            rollback_predecessor: v.rollback_predecessor.as_ref().map(ToString::to_string),
            bytes_digest: v.bytes_digest.to_string(),
            encoded_size_bytes: v.encoded_size_bytes,
            training_code_digest: v.training_code_digest.to_string(),
            runtime_tuple_digest: v.runtime_tuple_digest.to_string(),
            device_profile_digest: v.device_profile_digest.to_string(),
            objective_class_digest: v.objective_class_digest.to_string(),
            compatibility_digest: v.compatibility_digest.to_string(),
            schema_profile_digest: v.schema_profile_digest.to_string(),
            normalization_digest: v.normalization_digest.to_string(),
            producer_id: v.producer_id.to_string(),
            created_at: v.created_at,
            expires_at: v.expires_at,
        })
    }
    fn into_value(self) -> Result<LearningArtifactManifestV2, SharedTerminalCellError> {
        if self.kind != "policy"
            || self.provenance_mode != "dataset-derived"
            || self.source_dataset_digests.len() > 64
            || self.lineage_digests.len() > 1024
            || self.predecessor_ids.len() > 64
        {
            return Err(malformed());
        }
        Ok(LearningArtifactManifestV2 {
            artifact_id: id(&self.artifact_id)?,
            kind: ArtifactKind::Policy,
            generation: generation(self.generation)?,
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: self
                .source_dataset_digests
                .iter()
                .map(|v| digest(v))
                .collect::<Result<_, _>>()?,
            lineage_digests: self
                .lineage_digests
                .iter()
                .map(|v| digest(v))
                .collect::<Result<_, _>>()?,
            predecessor_ids: self
                .predecessor_ids
                .iter()
                .map(|v| id(v))
                .collect::<Result<_, _>>()?,
            rollback_predecessor: self.rollback_predecessor.as_deref().map(id).transpose()?,
            bytes_digest: digest(&self.bytes_digest)?,
            encoded_size_bytes: self.encoded_size_bytes,
            training_code_digest: digest(&self.training_code_digest)?,
            runtime_tuple_digest: digest(&self.runtime_tuple_digest)?,
            device_profile_digest: digest(&self.device_profile_digest)?,
            objective_class_digest: digest(&self.objective_class_digest)?,
            compatibility_digest: digest(&self.compatibility_digest)?,
            schema_profile_digest: digest(&self.schema_profile_digest)?,
            normalization_digest: digest(&self.normalization_digest)?,
            producer_id: id(&self.producer_id)?,
            created_at: self.created_at,
            expires_at: self.expires_at,
        })
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Admission {
    manifest: Manifest,
    manifest_digest: String,
    withdrawal_scope_digest: String,
    withdrawal_head_digest: String,
    admitted_at: u64,
    admission_digest: String,
}
impl Admission {
    fn from_value(v: &WithdrawalBoundArtifactAdmissionV3) -> Result<Self, SharedTerminalCellError> {
        if v.authority != AuthorityPosture::DENY_ALL
            || v.validated_manifest.authority != AuthorityPosture::DENY_ALL
        {
            return Err(malformed());
        }
        Ok(Self {
            manifest: Manifest::from_value(&v.validated_manifest.manifest)?,
            manifest_digest: v.validated_manifest.manifest_digest.to_string(),
            withdrawal_scope_digest: v.withdrawal_scope_digest.to_string(),
            withdrawal_head_digest: v.withdrawal_head_digest.to_string(),
            admitted_at: v.admitted_at,
            admission_digest: v.admission_digest.to_string(),
        })
    }
    fn into_value(self) -> Result<WithdrawalBoundArtifactAdmissionV3, SharedTerminalCellError> {
        let original = self.manifest.into_value()?;
        let validated_manifest = validate_artifact_manifest_v2(original.clone(), self.admitted_at)
            .map_err(|_| malformed())?;
        if validated_manifest.manifest != original
            || validated_manifest.manifest_digest != digest(&self.manifest_digest)?
        {
            return Err(malformed());
        }
        Ok(WithdrawalBoundArtifactAdmissionV3 {
            validated_manifest,
            withdrawal_scope_digest: digest(&self.withdrawal_scope_digest)?,
            withdrawal_head_digest: digest(&self.withdrawal_head_digest)?,
            admitted_at: self.admitted_at,
            admission_digest: digest(&self.admission_digest)?,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Head {
    withdrawal_scope_digest: String,
    binding: String,
    registry_id: String,
    generation: u64,
    head_digest: String,
    predecessor_head_digest: String,
    authority_epoch: u64,
    signer_id: String,
    signing_key_digest: String,
    issued_at: u64,
    expires_at: u64,
    signature: Vec<u8>,
}
impl Head {
    fn from_value(v: &SignedCurrentArtifactHeadV1) -> Self {
        let w = &v.witness;
        Self {
            withdrawal_scope_digest: v.withdrawal_scope_digest.to_string(),
            binding: v.binding.to_string(),
            registry_id: w.registry_id.to_string(),
            generation: w.generation.get(),
            head_digest: w.head_digest.to_string(),
            predecessor_head_digest: w.predecessor_head_digest.to_string(),
            authority_epoch: w.authority_epoch,
            signer_id: w.signer_id.to_string(),
            signing_key_digest: w.signing_key_digest.to_string(),
            issued_at: w.issued_at,
            expires_at: w.expires_at,
            signature: v.signature.to_vec(),
        }
    }
    fn into_value(self) -> Result<SignedCurrentArtifactHeadV1, SharedTerminalCellError> {
        Ok(SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: digest(&self.withdrawal_scope_digest)?,
            binding: digest(&self.binding)?,
            witness: RegistryHeadWitnessV1 {
                registry_id: id(&self.registry_id)?,
                generation: generation(self.generation)?,
                head_digest: digest(&self.head_digest)?,
                predecessor_head_digest: digest(&self.predecessor_head_digest)?,
                authority_epoch: self.authority_epoch,
                signer_id: id(&self.signer_id)?,
                signing_key_digest: digest(&self.signing_key_digest)?,
                issued_at: self.issued_at,
                expires_at: self.expires_at,
            },
            signature: self.signature.try_into().map_err(|_| malformed())?,
        })
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    operation_id: String,
    admission: Admission,
    signed_current_head: Head,
    expected_registry_predecessor_head: String,
    now: u64,
}
impl Request {
    fn from_value(v: &LearningArtifactPublishRequestV1) -> Result<Self, SharedTerminalCellError> {
        Ok(Self {
            operation_id: v.operation_id.to_string(),
            admission: Admission::from_value(&v.admission)?,
            signed_current_head: Head::from_value(&v.signed_current_head),
            expected_registry_predecessor_head: v.expected_registry_predecessor_head.to_string(),
            now: v.now,
        })
    }
    fn into_value(
        self,
        payload: Vec<u8>,
    ) -> Result<LearningArtifactPublishRequestV1, SharedTerminalCellError> {
        let admission = self.admission.into_value()?;
        if admission.validated_manifest.manifest.encoded_size_bytes != payload.len() as u64
            || admission.validated_manifest.manifest.bytes_digest != Digest32::of_bytes(&payload)
        {
            return Err(malformed());
        }
        Ok(LearningArtifactPublishRequestV1 {
            operation_id: id(&self.operation_id)?,
            admission,
            payload,
            signed_current_head: self.signed_current_head.into_value()?,
            expected_registry_predecessor_head: digest(&self.expected_registry_predecessor_head)?,
            now: self.now,
        })
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Metadata {
    schema: String,
    profile: Profile,
    source_bindings: Vec<Binding>,
    request: Request,
    source_use_digest: String,
}
pub(super) struct Decoded {
    pub(super) profile: TerminalCellProfileV1,
    pub(super) source_bindings: Vec<SignedDecisionReplayBindingV1>,
    pub(super) request: LearningArtifactPublishRequestV1,
    pub(super) source_use_digest: Digest32,
}
pub(super) fn encode(
    profile: &TerminalCellProfileV1,
    source_bindings: &[SignedDecisionReplayBindingV1],
    request: &LearningArtifactPublishRequestV1,
    source_use_digest: Digest32,
) -> Result<Vec<u8>, SharedTerminalCellError> {
    let metadata = Metadata {
        schema: SCHEMA.into(),
        profile: Profile::from_value(profile),
        source_bindings: source_bindings
            .iter()
            .map(Binding::from_value)
            .collect::<Result<_, _>>()?,
        request: Request::from_value(request)?,
        source_use_digest: source_use_digest.to_string(),
    };
    serde_json::to_vec(&metadata).map_err(|_| malformed())
}
pub(super) fn decode(bytes: &[u8], payload: Vec<u8>) -> Result<Decoded, SharedTerminalCellError> {
    let metadata: Metadata = serde_json::from_slice(bytes).map_err(|_| malformed())?;
    if metadata.schema != SCHEMA || !(1..=128).contains(&metadata.source_bindings.len()) {
        return Err(malformed());
    }
    Ok(Decoded {
        profile: metadata.profile.into_value()?,
        source_bindings: metadata
            .source_bindings
            .into_iter()
            .map(Binding::into_value)
            .collect::<Result<_, _>>()?,
        request: metadata.request.into_value(payload)?,
        source_use_digest: digest(&metadata.source_use_digest)?,
    })
}
