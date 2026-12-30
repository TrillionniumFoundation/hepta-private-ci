//! Exact final-use binding for durable prompt-factor relation registration.

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AdmissionError;
use crate::PromptFactorRelation;

const FINAL_USE_REGISTER_RELATION_DESTINATION: &str = "prompt.registry:register-relation";
const FINAL_USE_REGISTER_RELATION_REQUEST_DOMAIN: &[u8] =
    b"hepta.prompt-registry.final-use-register-relation.v1\0";

pub fn final_use_register_relation_binding(
    relation: &PromptFactorRelation,
    actor_id: &StableId,
    scope_digest: Digest32,
) -> Result<FinalUseBinding, AdmissionError> {
    if relation.evidence_digest.is_zero()
        || relation.left_factor_id >= relation.right_factor_id
        || scope_digest.is_zero()
    {
        return Err(AdmissionError::ScopeMismatch);
    }
    let mut request = FINAL_USE_REGISTER_RELATION_REQUEST_DOMAIN.to_vec();
    crate::push_relation(&mut request, relation);
    Ok(FinalUseBinding {
        subject_id: actor_id.to_string(),
        destination_id: FINAL_USE_REGISTER_RELATION_DESTINATION.to_owned(),
        request_sha256: Digest32::of_bytes(&request).into_array(),
        scope_sha256: scope_digest.into_array(),
        payload_sha256: relation.evidence_digest.into_array(),
    })
}
