//! Exact source-to-encoded-byte coverage for Core's quoted Memory user slot.
//! Offsets come from the actual body and compositional JSON string encoding.
//! Other request domains remain independently owned host canonical material.

use std::collections::BTreeMap;
use std::ops::Range;

use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::MAX_PROVIDER_FINAL_REQUEST_BYTES_V2;
use codex_hepta_context_compiler::ProviderRequestSegmentKindV2;
use codex_hepta_context_compiler::ProviderRequestSegmentV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_protocol::models::ContentItem;
use codex_protocol::models::ResponseItem;
use serde_json::Value;

use crate::AgentdError;

use super::AgentdCompiledMemoryContextV1;
use super::invalid;

const QUOTED_PREFIX: &str = "<hepta_memory_reference schema=\"1\">\n{\"trust\":\"quoted_untrusted_reference\",\"summary\":\"";
const QUOTED_SUFFIX: &str = "\"}\n</hepta_memory_reference>";

pub(super) struct MemoryPayload {
    pub(super) content: String,
    pieces: Vec<MemoryPiece>,
}

struct MemoryPiece {
    id: StableId,
    source_digest: Digest32,
    range: Range<usize>,
}

impl MemoryPayload {
    pub(super) fn from_memory(
        context: &AgentdCompiledMemoryContextV1,
    ) -> Result<Self, AgentdError> {
        let mut content = String::new();
        let mut pieces = Vec::new();
        for item in context.memory_realizations() {
            if item.role != ContextRoleV2::UntrustedEvidence || item.content.is_empty() {
                return Err(invalid(
                    "physical Memory accepts only nonempty untrusted evidence",
                ));
            }
            content.push_str(&format!("[memory:{}]\n", item.item_id));
            let start = content.len();
            content.push_str(std::str::from_utf8(&item.content).map_err(invalid)?);
            pieces.push(MemoryPiece {
                id: item.item_id.clone(),
                source_digest: Digest32::of_bytes(&item.content),
                range: start..content.len(),
            });
            content.push('\n');
        }
        Ok(Self { content, pieces })
    }

    pub(super) fn selected_items(&self) -> BTreeMap<StableId, Digest32> {
        self.pieces
            .iter()
            .map(|piece| (piece.id.clone(), piece.source_digest))
            .collect()
    }

    pub(super) fn segments(
        &self,
        body: &[u8],
        binding: &EphemeralModelInputFinalUseBinding,
    ) -> Result<Vec<ProviderRequestSegmentV2>, AgentdError> {
        if body.is_empty() || body.len() > MAX_PROVIDER_FINAL_REQUEST_BYTES_V2 {
            return Err(invalid("actual final request byte bounds"));
        }
        let request: Value = serde_json::from_slice(body).map_err(invalid)?;
        if request.get("model").and_then(Value::as_str) != Some(binding.model.as_str())
            || request.get("store") != Some(&Value::Bool(false))
            || request
                .get("prompt_cache_key")
                .is_some_and(|value| !value.is_null())
            || request
                .get("previous_response_id")
                .is_some_and(|value| !value.is_null())
        {
            return Err(invalid(
                "actual Memory request model, storage or history binding differs",
            ));
        }
        let text = format!(
            "{QUOTED_PREFIX}{}{QUOTED_SUFFIX}",
            escape_summary(&self.content)?
        );
        let item = ResponseItem::Message {
            id: None,
            role: "user".to_string(),
            content: vec![ContentItem::InputText { text: text.clone() }],
            phase: None,
            internal_chat_message_metadata_passthrough: None,
        };
        let item = serde_json::to_value(item).map_err(invalid)?;
        let actual = request
            .get("input")
            .and_then(Value::as_array)
            .and_then(|items| items.last());
        if actual != Some(&item) {
            return Err(invalid(
                "actual final user item differs from Core's exact Memory wrapper",
            ));
        }
        let canonical_item = canonicalize(Value::Array(vec![item]));
        let item_digest =
            Digest32::of_bytes(&serde_json::to_vec(&canonical_item).map_err(invalid)?).to_string();
        if binding
            .ephemeral_input_sha256
            .as_ref()
            .map(codex_extension_api::ModelProviderSha256Digest::as_str)
            != Some(item_digest.as_str())
        {
            return Err(invalid(
                "host rendered Memory digest differs from the finalized invocation",
            ));
        }
        let encoded_text = serde_json::to_vec(&text).map_err(invalid)?;
        let text_range = unique_json_string(body, &encoded_text)?;
        let mut spans = Vec::new();
        for piece in &self.pieces {
            let prefix = format!(
                "{QUOTED_PREFIX}{}",
                escape_summary(&self.content[..piece.range.start])?
            );
            let offset = text_range.start + 1 + escape_json(&prefix)?.len();
            let encoded = escape_json(&escape_summary(&self.content[piece.range.clone()])?)?;
            let end = offset
                .checked_add(encoded.len())
                .ok_or_else(|| invalid("Memory span overflow"))?;
            if encoded.is_empty()
                || end > text_range.end
                || body.get(offset..end) != Some(encoded.as_bytes())
            {
                return Err(invalid("actual Memory byte transformation differs"));
            }
            spans.push((offset..end, piece));
        }
        let framing_digest = Digest32::of_bytes(
            b"hepta.memory-id-lines.v1+codex.quoted-untrusted-reference.v1+serde-json-string.v1",
        );
        let mut segments = Vec::new();
        append_host(&mut segments, body, 0..text_range.start, "request-prefix")?;
        let mut cursor = text_range.start;
        for (span, piece) in spans {
            if span.start < cursor {
                return Err(invalid("overlapping Memory source spans"));
            }
            append_segment(
                &mut segments,
                body,
                cursor..span.start,
                ProviderRequestSegmentKindV2::TypedFraming {
                    framing_type: StableId::new("quoted-memory-framing").map_err(invalid)?,
                    framing_policy_digest: framing_digest,
                },
            )?;
            append_segment(
                &mut segments,
                body,
                span.clone(),
                ProviderRequestSegmentKindV2::SelectedContextItem {
                    item_id: piece.id.clone(),
                    source_content_digest: piece.source_digest,
                },
            )?;
            cursor = span.end;
        }
        append_segment(
            &mut segments,
            body,
            cursor..text_range.end,
            ProviderRequestSegmentKindV2::TypedFraming {
                framing_type: StableId::new("quoted-memory-framing").map_err(invalid)?,
                framing_policy_digest: framing_digest,
            },
        )?;
        append_host(
            &mut segments,
            body,
            text_range.end..body.len(),
            "request-suffix",
        )?;
        Ok(segments)
    }
}

fn escape_json(value: &str) -> Result<String, AgentdError> {
    let encoded = serde_json::to_string(value).map_err(invalid)?;
    Ok(encoded[1..encoded.len() - 1].to_owned())
}

fn escape_summary(value: &str) -> Result<String, AgentdError> {
    Ok(escape_json(value)?
        .replace('&', "\\u0026")
        .replace('<', "\\u003c")
        .replace('>', "\\u003e"))
}

fn unique_json_string(body: &[u8], expected: &[u8]) -> Result<Range<usize>, AgentdError> {
    let mut cursor = 0;
    let mut found = None;
    while cursor < body.len() {
        if body[cursor] != b'"' {
            cursor += 1;
            continue;
        }
        let start = cursor;
        cursor += 1;
        while cursor < body.len() {
            match body[cursor] {
                b'\\' => cursor += 2,
                b'"' => {
                    cursor += 1;
                    break;
                }
                _ => cursor += 1,
            }
        }
        if body.get(start..cursor) == Some(expected) {
            if found.is_some() {
                return Err(invalid("ambiguous repeated encoded Memory reference"));
            }
            found = Some(start..cursor);
        }
    }
    found.ok_or_else(|| invalid("the exact encoded Memory string is absent"))
}

fn append_host(
    segments: &mut Vec<ProviderRequestSegmentV2>,
    body: &[u8],
    span: Range<usize>,
    kind: &str,
) -> Result<(), AgentdError> {
    if span.is_empty() {
        return Ok(());
    }
    let semantic_digest = Digest32::of_bytes(
        body.get(span.clone())
            .ok_or_else(|| invalid("host span bounds"))?,
    );
    append_segment(
        segments,
        body,
        span,
        ProviderRequestSegmentKindV2::HostCanonicalMaterial {
            material_type: StableId::new(kind).map_err(invalid)?,
            semantic_digest,
        },
    )
}

fn append_segment(
    segments: &mut Vec<ProviderRequestSegmentV2>,
    body: &[u8],
    span: Range<usize>,
    kind: ProviderRequestSegmentKindV2,
) -> Result<(), AgentdError> {
    if span.is_empty() {
        return Ok(());
    }
    let bytes = body
        .get(span.clone())
        .ok_or_else(|| invalid("segment bounds"))?;
    segments.push(ProviderRequestSegmentV2 {
        offset: span.start as u64,
        length: bytes.len() as u64,
        encoded_digest: Digest32::of_bytes(bytes),
        kind,
    });
    Ok(())
}

fn canonicalize(value: Value) -> Value {
    match value {
        Value::Array(values) => Value::Array(values.into_iter().map(canonicalize).collect()),
        Value::Object(values) => {
            let mut entries: Vec<_> = values.into_iter().collect();
            entries.sort_by(|left, right| left.0.cmp(&right.0));
            Value::Object(
                entries
                    .into_iter()
                    .map(|(key, value)| (key, canonicalize(value)))
                    .collect(),
            )
        }
        scalar => scalar,
    }
}
