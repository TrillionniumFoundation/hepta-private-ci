//! Original reception claims only. Decoding is not signature or source authority.
use crate::SemanticPredictionResultV1 as Result;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

pub(super) const OUTER: &str = "hepta.native-received-external-observation.v1";
pub(super) const RECEPTION: &str = "hepta.external-source-reception.v1";

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Evidence {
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
    pub(super) fn original(e: &SignedLearningEvidenceV1) -> Result<Self> {
        if e.role != LearningEvidenceRoleV1::Observer {
            return Err("reception requires the original Observer role".into());
        }
        Ok(Self {
            evidence_id: e.evidence_id.to_string(),
            principal_id: e.principal_id.to_string(),
            role: "observer".into(),
            trust_digest: e.trust_digest.to_string(),
            scope_digest: e.scope_digest.to_string(),
            objective_digest: e.objective_digest.to_string(),
            authority_epoch: e.authority_epoch,
            issued_at: e.issued_at,
            expires_at: e.expires_at,
            payload_digest: e.payload_digest.to_string(),
            signature: e.signature.to_vec(),
        })
    }
    pub(super) fn claimed(&self) -> Result<SignedLearningEvidenceV1> {
        if self.role != "observer" {
            return Err("imported source Observer role changed".into());
        }
        Ok(SignedLearningEvidenceV1 {
            evidence_id: StableId::new(&self.evidence_id)?,
            principal_id: StableId::new(&self.principal_id)?,
            role: LearningEvidenceRoleV1::Observer,
            trust_digest: self.trust_digest.parse()?,
            scope_digest: self.scope_digest.parse()?,
            objective_digest: self.objective_digest.parse()?,
            authority_epoch: self.authority_epoch,
            issued_at: self.issued_at,
            expires_at: self.expires_at,
            payload_digest: self.payload_digest.parse()?,
            signature: self.signature.as_slice().try_into()?,
        })
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Envelope {
    pub schema: String,
    pub source_body: String,
    pub reception_payload: String,
    pub observer_evidence: Evidence,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Reception {
    pub schema: String,
    pub fact: String,
    pub import_id: String,
    pub memory_owner: String,
    pub memory_binding_sha256: String,
    pub memory_cut_before_sha256: String,
    pub source_body_sha256: String,
    pub source_kind: String,
    pub external_operation_sha256: String,
    pub received_at_unix_ms: u64,
    pub trust_distribution_sha256: String,
    pub trust_generation: u64,
    pub native_execution_custody: bool,
}

pub(super) fn decode(
    bytes: &[u8],
) -> Result<(Envelope, Reception, super::ImportedExternalSourceV1)> {
    if bytes.is_empty() || bytes.len() > 65536 {
        return Err("bounded complete native reception body required".into());
    }
    let envelope: Envelope = serde_json::from_slice(bytes)?;
    let reception: Reception = serde_json::from_str(&envelope.reception_payload)?;
    let source = super::ImportedExternalSourceV1::read_body(&envelope.source_body)?;
    if envelope.schema != OUTER
        || reception.schema != RECEPTION
        || reception.fact != "received-and-checked-external-originals"
        || reception.native_execution_custody
        || reception.source_body_sha256
            != Digest32::of_bytes(envelope.source_body.as_bytes()).to_string()
        || reception.source_kind != source.kind()
        || reception.external_operation_sha256 != source.operation.to_string()
        || reception.received_at_unix_ms == 0
        || reception.trust_generation == 0
    {
        return Err("native reception cannot attest historical execution custody".into());
    }
    StableId::new(&reception.import_id)?;
    for value in [
        &reception.memory_binding_sha256,
        &reception.memory_cut_before_sha256,
        &reception.trust_distribution_sha256,
    ] {
        if value.parse::<Digest32>()?.is_zero() {
            return Err("nonzero original reception binding required".into());
        }
    }
    Ok((envelope, reception, source))
}
