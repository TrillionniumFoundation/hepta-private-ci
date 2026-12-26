//! Pure identity checks for the explicitly selected canonical Memory policy.
//! These checks do not select a model, classify a row or compute a value.

use codex_extension_api::HostedGenerationSelectionV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderRequestKind;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::invalid;
use crate::AgentdError;

/// Full metadata equality supplements the actual worker's independently pinned
/// manifest/asset verification. A digest or model name alone is insufficient.
pub(super) fn selected_identity(
    admitted: &HostedGenerationSelectionV1,
    requested: &GenerationTokenizerSelectionV1,
    profile: &ContextModelProfileV2,
) -> Result<ExactTokenizerIdentityV2, AgentdError> {
    profile.validate().map_err(invalid)?;
    let selected = &admitted.tokenizer;
    let identity = ExactTokenizerIdentityV2::new(
        selected.provider_id.clone(),
        selected.model.clone(),
        selected.tokenizer_version.clone(),
        selected
            .tokenizer_binary_sha256
            .as_str()
            .parse::<Digest32>()
            .map_err(invalid)?,
        selected
            .vocabulary_sha256
            .as_str()
            .parse::<Digest32>()
            .map_err(invalid)?,
        selected
            .normalization_policy_sha256
            .as_str()
            .parse::<Digest32>()
            .map_err(invalid)?,
    )
    .map_err(invalid)?;
    if admitted.provider_id != requested.provider_id
        || admitted.model != requested.model
        || admitted.revision != requested.revision
        || admitted.manifest_sha256.as_str() != requested.manifest_sha256.to_string()
        || admitted.counting_profile_sha256.as_str()
            != requested.counting_profile_sha256.to_string()
        || admitted.purpose != ModelProviderRequestKind::Turn
        || admitted.encoding != HostedModelRequestEncodingV1::ResponsesJson
        || admitted.model_profile_sha256.as_str() != profile.digest().to_string()
        || selected.identity_sha256.as_str() != identity.identity_digest().to_string()
        || profile.tokenizer_digest != identity.identity_digest()
        || identity.provider_id() != requested.provider_id
        || identity.model() != requested.model
        || profile.provider_id_digest != Digest32::of_bytes(requested.provider_id.as_bytes())
        || profile.provider_model_digest != Digest32::of_bytes(requested.model.as_bytes())
        || profile.serializer_digest != canonical_context_text_serializer_digest_v3()
        || profile.template_digest != canonical_context_text_template_digest_v3()
    {
        return Err(invalid(
            "explicit original generation selection and complete profile/identity differ",
        ));
    }
    Ok(identity)
}

pub(super) fn same_selection(
    left: &GenerationTokenizerSelectionV1,
    right: &GenerationTokenizerSelectionV1,
) -> bool {
    left.provider_id == right.provider_id
        && left.model == right.model
        && left.revision == right.revision
        && left.manifest_sha256 == right.manifest_sha256
        && left.counting_profile_sha256 == right.counting_profile_sha256
}

fn push_text(bytes: &mut Vec<u8>, value: &str) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value.as_bytes());
}

pub(super) fn compilation_id(
    run: &StableId,
    publication: Digest32,
    attempt: &StableId,
) -> Result<StableId, AgentdError> {
    let mut bytes = b"hepta.agentd.canonical-memory-compilation.v1\0".to_vec();
    push_text(&mut bytes, run.as_str());
    bytes.extend_from_slice(publication.as_array());
    push_text(&mut bytes, attempt.as_str());
    StableId::new(format!("memory-context:{}", Digest32::of_bytes(&bytes))).map_err(invalid)
}

pub(super) fn admission_id(
    run: &StableId,
    publication: Digest32,
    attempt: &StableId,
    item: &str,
    revision: u64,
    content: Digest32,
) -> Result<StableId, AgentdError> {
    if revision == 0 || publication.is_zero() || content.is_zero() {
        return Err(invalid(
            "canonical Memory admission has no exact original identity",
        ));
    }
    let mut bytes = b"hepta.agentd.canonical-memory-admission.v1\0".to_vec();
    push_text(&mut bytes, run.as_str());
    bytes.extend_from_slice(publication.as_array());
    push_text(&mut bytes, attempt.as_str());
    push_text(&mut bytes, item);
    bytes.extend_from_slice(&revision.to_be_bytes());
    bytes.extend_from_slice(content.as_array());
    StableId::new(format!("memory-admission:{}", Digest32::of_bytes(&bytes))).map_err(invalid)
}
