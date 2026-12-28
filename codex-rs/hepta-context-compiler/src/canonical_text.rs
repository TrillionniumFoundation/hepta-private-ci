//! Explicit UTF-8 framing for a new Context serialization profile.
//!
//! This profile preserves each selected item's exact UTF-8 bytes and counts the
//! complete framed payload with the supplied model tokenizer. Its identities
//! describe serialization only; they do not admit a tokenizer, model or provider.
//! The existing binary V2 format and all original validation remain unchanged.

#[cfg(test)]
#[path = "canonical_text_caps_tests.rs"]
mod caps_tests;

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CanonicalContextSegmentKindV2;
use super::CanonicalContextSegmentV2;
use super::CanonicalContextSerializerV2;
use super::CanonicalSerializedContextV2;
use super::ProviderRequestProofErrorV2;
use super::append_framing_segment;
use super::compute_canonical_coverage_digest;
use crate::CompiledContextV2;
use crate::ContextCompilerV2Error;
use crate::ContextModelProfileV2;
use crate::ContextRealizedItemV2;
use crate::ContextRoleV2;
use crate::ExactTokenizerV2;
use crate::MAX_CONTEXT_ITEM_BYTES_V2;
use crate::MAX_SERIALIZED_PAYLOAD_BYTES_V2;
use crate::record_serialization;

#[cfg(feature = "hia-native")]
#[path = "canonical_text_native.rs"]
mod native;
#[cfg(feature = "hia-native")]
use native::build_text_bundle;

/// Identity of this exact text serializer, independent of any model authority.
#[must_use]
pub fn canonical_context_text_serializer_digest_v3() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.context-canonical-text-serializer.v3\0ascii-decimal-byte-lengths\0utf8-content-verbatim\0selected-order\0complete-payload-tokenization",
    )
}

/// Identity of the explicit text framing grammar, including role spellings.
#[must_use]
pub fn canonical_context_text_template_digest_v3() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.context-canonical-text-template.v3\0hepta.context-canonical-text.v3\nitems {count}\n\0\nitem {id_bytes} {role} {content_bytes}\n{id}\n{content}\0trusted-instruction,schema,untrusted-evidence",
    )
}

/// Serialize one selected Context using this explicitly admitted text profile.
///
/// The host must bind both exported serializer/template identities in its model
/// profile before compilation. Item bytes are never decoded with replacement,
/// normalized, escaped or truncated. Byte lengths delimit arbitrary embedded
/// newlines; all framing belongs to the original full-payload token budget.
pub fn record_canonical_text_serialization_v3(
    compiled: &CompiledContextV2,
    profile: &ContextModelProfileV2,
    serialization_id: StableId,
    realizations: Vec<ContextRealizedItemV2>,
    tokenizer: &impl ExactTokenizerV2,
) -> Result<CanonicalSerializedContextV2, ProviderRequestProofErrorV2> {
    compiled.validate()?;
    profile.validate()?;
    if profile.serializer_digest != canonical_context_text_serializer_digest_v3()
        || profile.template_digest != canonical_context_text_template_digest_v3()
    {
        return Err(ContextCompilerV2Error::SerializerProfileMismatch.into());
    }
    if profile.digest() != compiled.receipt().model_profile_digest() {
        return Err(ContextCompilerV2Error::ModelProfileMismatch.into());
    }
    let selected = compiled.receipt().selected_item_ids();
    if realizations.len() != selected.len() {
        return Err(ProviderRequestProofErrorV2::SelectedSetMismatch);
    }
    let mut by_id = BTreeMap::new();
    for realization in realizations {
        if by_id
            .insert(realization.item_id.clone(), realization)
            .is_some()
        {
            return Err(ProviderRequestProofErrorV2::SelectedSetMismatch);
        }
    }
    let ordered = selected
        .iter()
        .map(|item_id| {
            by_id
                .remove(item_id)
                .ok_or(ProviderRequestProofErrorV2::SelectedSetMismatch)
        })
        .collect::<Result<Vec<_>, _>>()?;
    let (payload, segments) = build_text_bundle(&ordered)?;
    let serializer = CanonicalContextSerializerV2 {
        serializer_digest: canonical_context_text_serializer_digest_v3(),
        template_digest: canonical_context_text_template_digest_v3(),
        tool_schema_digest: profile.tool_schema_digest,
        payload,
    };
    let serialized_context = record_serialization(
        compiled,
        profile,
        serialization_id,
        ordered,
        &serializer,
        tokenizer,
    )?;
    let output = CanonicalSerializedContextV2 {
        serialized_context,
        coverage_digest: compute_canonical_coverage_digest(&segments),
        segments,
    };
    output.validate_for(compiled, profile)?;
    Ok(output)
}

#[cfg(not(feature = "hia-native"))]
fn build_text_bundle(
    realizations: &[ContextRealizedItemV2],
) -> Result<(Vec<u8>, Vec<CanonicalContextSegmentV2>), ProviderRequestProofErrorV2> {
    let mut payload = Vec::new();
    let mut segments = Vec::new();
    let count = realizations.len();
    let header = format!("hepta.context-canonical-text.v3\nitems {count}\n");
    append_framing_segment(
        &mut payload,
        &mut segments,
        StableId::new("context-text-v3-header")
            .map_err(|_| ProviderRequestProofErrorV2::InvalidSegment)?,
        |bytes| bytes.extend_from_slice(header.as_bytes()),
    )?;
    for item in realizations {
        if item.content.len() > MAX_CONTEXT_ITEM_BYTES_V2 {
            return Err(
                ContextCompilerV2Error::RealizedContentTooLarge(item.item_id.to_string()).into(),
            );
        }
        if item.content.is_empty() {
            return Err(ProviderRequestProofErrorV2::InvalidSegment);
        }
        std::str::from_utf8(&item.content)
            .map_err(|_| ProviderRequestProofErrorV2::InvalidText("context_item"))?;
        let item_id = item.item_id.as_str();
        let id_bytes = item_id.len();
        let content_bytes = item.content.len();
        let role = match item.role {
            ContextRoleV2::TrustedInstruction => "trusted-instruction",
            ContextRoleV2::Schema => "schema",
            ContextRoleV2::UntrustedEvidence => "untrusted-evidence",
        };
        let frame = format!("\nitem {id_bytes} {role} {content_bytes}\n{item_id}\n");
        let end = payload
            .len()
            .checked_add(frame.len())
            .and_then(|length| length.checked_add(content_bytes))
            .ok_or(ProviderRequestProofErrorV2::Arithmetic)?;
        if end > MAX_SERIALIZED_PAYLOAD_BYTES_V2 {
            return Err(ContextCompilerV2Error::SerializedPayloadTooLarge.into());
        }
        append_framing_segment(
            &mut payload,
            &mut segments,
            StableId::new("context-text-v3-item-header")
                .map_err(|_| ProviderRequestProofErrorV2::InvalidSegment)?,
            |bytes| bytes.extend_from_slice(frame.as_bytes()),
        )?;
        let offset =
            u64::try_from(payload.len()).map_err(|_| ProviderRequestProofErrorV2::Arithmetic)?;
        payload.extend_from_slice(&item.content);
        let content_digest = Digest32::of_bytes(&item.content);
        segments.push(CanonicalContextSegmentV2 {
            offset,
            length: u64::try_from(content_bytes)
                .map_err(|_| ProviderRequestProofErrorV2::Arithmetic)?,
            encoded_digest: content_digest,
            kind: CanonicalContextSegmentKindV2::SelectedItem {
                item_id: item.item_id.clone(),
                role: item.role,
                content_digest,
            },
        });
    }
    Ok((payload, segments))
}
