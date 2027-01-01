//! Native text framing and UTF-8 validation with the original per-item ABI cap.
//! The host retains typed segments, allocation and the complete payload budget.

use super::CanonicalContextSegmentKindV2;
use super::CanonicalContextSegmentV2;
use super::ContextCompilerV2Error;
use super::ContextRealizedItemV2;
use super::ContextRoleV2;
use super::Digest32;
use super::MAX_CONTEXT_ITEM_BYTES_V2;
use super::MAX_SERIALIZED_PAYLOAD_BYTES_V2;
use super::ProviderRequestProofErrorV2;
use super::StableId;
use super::append_framing_segment;

fn boundary(detail: &str) -> ProviderRequestProofErrorV2 {
    ContextCompilerV2Error::NativeBoundary(detail.to_owned()).into()
}

fn frame(
    operation: u64,
    value: u64,
    content_bytes: u64,
    item_id: &[u8],
) -> Result<Vec<u8>, ProviderRequestProofErrorV2> {
    let mut source = Vec::with_capacity(32 + item_id.len());
    for word in [1, operation, value, content_bytes] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    source.extend_from_slice(item_id);
    let mut output = [0_u8; 224];
    let written = codex_utils_hia_native::context_text_framing(&source, &mut output, &mut [])
        .map_err(|error| boundary(&format!("native Context text framing failed: {error}")))?
        as usize;
    if written == 0 || written > output.len() {
        return Err(boundary("invalid native Context framing reply length"));
    }
    Ok(output[..written].to_vec())
}

fn validate_utf8(content: &[u8]) -> Result<(), ProviderRequestProofErrorV2> {
    let mut output = [0_u8; 32];
    let written = codex_utils_hia_native::context_text_utf8(content, &mut output, &mut [])
        .map_err(|error| boundary(&format!("native Context UTF-8 validation failed: {error}")))?;
    if written != 32 {
        return Err(boundary("invalid native Context UTF-8 reply length"));
    }
    let words = output
        .chunks_exact(8)
        .map(|bytes| {
            <[u8; 8]>::try_from(bytes)
                .map(u64::from_le_bytes)
                .map_err(|_| boundary("truncated native Context UTF-8 reply"))
        })
        .collect::<Result<Vec<_>, _>>()?;
    let [version, kind, valid_up_to, error_len] = words.as_slice() else {
        return Err(boundary("invalid native Context UTF-8 field count"));
    };
    let length =
        u64::try_from(content.len()).map_err(|_| ProviderRequestProofErrorV2::Arithmetic)?;
    if *version != 1 {
        return Err(boundary("invalid native Context UTF-8 version"));
    }
    match *kind {
        0 if *valid_up_to == length && *error_len == 0 => Ok(()),
        1 if *valid_up_to < length
            && (1..=3).contains(error_len)
            && valid_up_to
                .checked_add(*error_len)
                .is_some_and(|end| end <= length) =>
        {
            Err(ProviderRequestProofErrorV2::InvalidText("context_item"))
        }
        2 if *valid_up_to < length && length - valid_up_to <= 3 && *error_len == 0 => {
            Err(ProviderRequestProofErrorV2::InvalidText("context_item"))
        }
        _ => Err(boundary("invalid native Context UTF-8 classification")),
    }
}

pub(super) fn build_text_bundle(
    realizations: &[ContextRealizedItemV2],
) -> Result<(Vec<u8>, Vec<CanonicalContextSegmentV2>), ProviderRequestProofErrorV2> {
    let count =
        u64::try_from(realizations.len()).map_err(|_| ProviderRequestProofErrorV2::Arithmetic)?;
    let header = frame(/*operation*/ 0, count, /*content_bytes*/ 0, &[])?;
    let mut payload = Vec::new();
    let mut segments = Vec::new();
    append_framing_segment(
        &mut payload,
        &mut segments,
        StableId::new("context-text-v3-header")
            .map_err(|_| ProviderRequestProofErrorV2::InvalidSegment)?,
        |bytes| bytes.extend_from_slice(&header),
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
        validate_utf8(&item.content)?;
        let role = match item.role {
            ContextRoleV2::TrustedInstruction => 0,
            ContextRoleV2::Schema => 1,
            ContextRoleV2::UntrustedEvidence => 2,
        };
        let content_bytes = u64::try_from(item.content.len())
            .map_err(|_| ProviderRequestProofErrorV2::Arithmetic)?;
        let item_header = frame(
            /*operation*/ 1,
            role,
            content_bytes,
            item.item_id.as_str().as_bytes(),
        )?;
        let end = payload
            .len()
            .checked_add(item_header.len())
            .and_then(|length| length.checked_add(item.content.len()))
            .ok_or(ProviderRequestProofErrorV2::Arithmetic)?;
        if end > MAX_SERIALIZED_PAYLOAD_BYTES_V2 {
            return Err(ContextCompilerV2Error::SerializedPayloadTooLarge.into());
        }
        append_framing_segment(
            &mut payload,
            &mut segments,
            StableId::new("context-text-v3-item-header")
                .map_err(|_| ProviderRequestProofErrorV2::InvalidSegment)?,
            |bytes| bytes.extend_from_slice(&item_header),
        )?;
        let offset =
            u64::try_from(payload.len()).map_err(|_| ProviderRequestProofErrorV2::Arithmetic)?;
        payload.extend_from_slice(&item.content);
        let content_digest = Digest32::of_bytes(&item.content);
        segments.push(CanonicalContextSegmentV2 {
            offset,
            length: content_bytes,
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
