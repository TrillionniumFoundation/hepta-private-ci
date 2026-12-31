//! Complete caller-owned intent document. Decoding is not authority.
//! No key material, signature creation or inferred DatasetSnapshot is accepted.
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::RegistryHeadWitnessV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_learning_artifacts::WithdrawalBoundArtifactAdmissionV3;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;

use crate::HcsnAuthoredStoppingIntentV1;
use crate::decode_hcsn_lattice_manifest_v1;
use crate::decode_native_terminal_decision_v1;
use crate::encode_hcsn_lattice_manifest_v1;
use crate::encode_native_terminal_decision_v1;
use crate::hcsn_authored_stopping_intent_digest_v1;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const SCHEMA: &str = "hepta.hcsn-authored-stopping-intent.v1";
const MAX_BYTES: usize = 524_288;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Document {
    schema: String,
    expected_ledger_binding: String,
    original_decision: Value,
    baseline_manifest: Value,
    candidate_manifest: Value,
    operation_id: String,
    withdrawal_scope_digest: String,
    withdrawal_head_digest: String,
    admitted_at: u64,
    admission_digest: String,
    signed_current_head: Current,
    expected_registry_predecessor_head: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Current {
    withdrawal_scope_digest: String,
    binding: String,
    witness: Witness,
    signature: Vec<u8>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Witness {
    registry_id: String,
    generation: u64,
    head_digest: String,
    predecessor_head_digest: String,
    authority_epoch: u64,
    signer_id: String,
    signing_key_digest: String,
    issued_at: u64,
    expires_at: u64,
}
impl Current {
    fn from_signed(s: &SignedCurrentArtifactHeadV1) -> Self {
        let w = &s.witness;
        Self {
            withdrawal_scope_digest: s.withdrawal_scope_digest.to_string(),
            binding: s.binding.to_string(),
            witness: Witness {
                registry_id: w.registry_id.to_string(),
                generation: w.generation.get(),
                head_digest: w.head_digest.to_string(),
                predecessor_head_digest: w.predecessor_head_digest.to_string(),
                authority_epoch: w.authority_epoch,
                signer_id: w.signer_id.to_string(),
                signing_key_digest: w.signing_key_digest.to_string(),
                issued_at: w.issued_at,
                expires_at: w.expires_at,
            },
            signature: s.signature.to_vec(),
        }
    }
    fn into_signed(self) -> Result<SignedCurrentArtifactHeadV1> {
        let w = self.witness;
        Ok(SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: self.withdrawal_scope_digest.parse()?,
            binding: self.binding.parse()?,
            witness: RegistryHeadWitnessV1 {
                registry_id: StableId::new(w.registry_id)?,
                generation: Generation::new(w.generation)?,
                head_digest: w.head_digest.parse()?,
                predecessor_head_digest: w.predecessor_head_digest.parse()?,
                authority_epoch: w.authority_epoch,
                signer_id: StableId::new(w.signer_id)?,
                signing_key_digest: w.signing_key_digest.parse()?,
                issued_at: w.issued_at,
                expires_at: w.expires_at,
            },
            signature: self
                .signature
                .try_into()
                .map_err(|_| "CURRENT signature length")?,
        })
    }
}

pub fn encode_hcsn_authored_stopping_intent_v1(
    intent: &HcsnAuthoredStoppingIntentV1,
) -> Result<Vec<u8>> {
    hcsn_authored_stopping_intent_digest_v1(intent)?;
    let p = &intent.publication;
    let a = &p.admission;
    let bytes = serde_json::to_vec(&Document {
        schema: SCHEMA.into(),
        expected_ledger_binding: intent.expected_ledger_binding.to_string(),
        original_decision: serde_json::from_slice(&encode_native_terminal_decision_v1(
            &intent.original_decision,
        )?)?,
        baseline_manifest: serde_json::from_slice(&encode_hcsn_lattice_manifest_v1(
            &intent.baseline_manifest,
        )?)?,
        candidate_manifest: serde_json::from_slice(&encode_hcsn_lattice_manifest_v1(
            &a.validated_manifest.manifest,
        )?)?,
        operation_id: p.operation_id.to_string(),
        withdrawal_scope_digest: a.withdrawal_scope_digest.to_string(),
        withdrawal_head_digest: a.withdrawal_head_digest.to_string(),
        admitted_at: a.admitted_at,
        admission_digest: a.admission_digest.to_string(),
        signed_current_head: Current::from_signed(&p.signed_current_head),
        expected_registry_predecessor_head: p.expected_registry_predecessor_head.to_string(),
    })?;
    if bytes.len() > MAX_BYTES {
        return Err("authored intent document bounds".into());
    }
    Ok(bytes)
}

pub fn decode_hcsn_authored_stopping_intent_v1(
    bytes: &[u8],
    payload: Vec<u8>,
) -> Result<HcsnAuthoredStoppingIntentV1> {
    if bytes.len() > MAX_BYTES || !(1..=16_384).contains(&payload.len()) {
        return Err("authored intent document or payload bounds".into());
    }
    let d: Document = serde_json::from_slice(bytes)?;
    if d.schema != SCHEMA {
        return Err("authored intent schema".into());
    }
    let candidate = decode_hcsn_lattice_manifest_v1(&serde_json::to_vec(&d.candidate_manifest)?)?;
    let validated_manifest = validate_artifact_manifest_v2(candidate, d.admitted_at)?;
    let intent = HcsnAuthoredStoppingIntentV1 {
        expected_ledger_binding: d.expected_ledger_binding.parse::<Digest32>()?,
        original_decision: decode_native_terminal_decision_v1(&serde_json::to_vec(
            &d.original_decision,
        )?)?,
        baseline_manifest: decode_hcsn_lattice_manifest_v1(&serde_json::to_vec(
            &d.baseline_manifest,
        )?)?,
        publication: LearningArtifactPublishRequestV1 {
            operation_id: StableId::new(d.operation_id)?,
            admission: WithdrawalBoundArtifactAdmissionV3 {
                validated_manifest,
                withdrawal_scope_digest: d.withdrawal_scope_digest.parse()?,
                withdrawal_head_digest: d.withdrawal_head_digest.parse()?,
                admitted_at: d.admitted_at,
                admission_digest: d.admission_digest.parse()?,
                authority: AuthorityPosture::DENY_ALL,
            },
            payload,
            signed_current_head: d.signed_current_head.into_signed()?,
            expected_registry_predecessor_head: d.expected_registry_predecessor_head.parse()?,
            now: d.admitted_at,
        },
    };
    hcsn_authored_stopping_intent_digest_v1(&intent)?;
    Ok(intent)
}
