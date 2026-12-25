//! Explicit Source16d serialization profile with a verified segment map.
//!
//! The shared compiler still validates admission, realized bytes, profile identity,
//! exact token counts and the complete payload. This adapter records the segment
//! map returned by that same serializer invocation; it never synthesizes a map
//! from a receipt or accepts a caller's claimed token count.

use std::collections::BTreeSet;
use std::fmt;
use std::sync::Mutex;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CompiledContextV2;
use crate::ContextAttachmentV2;
use crate::ContextCompilerV2Error;
use crate::ContextDeliveryPreparationV2;
use crate::ContextModelProfileV2;
use crate::ContextRealizedItemV2;
use crate::ContextRoleV2;
use crate::ContextSerializationReceiptV2;
use crate::ExactTokenizerV2;
use crate::VerifiedAdmissionSnapshotV2;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ContextSerializationSegmentKindV2 {
    Framing,
    Item,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextSerializationSegmentV2 {
    pub kind: ContextSerializationSegmentKindV2,
    pub item_id: Option<StableId>,
    pub role: Option<ContextRoleV2>,
    pub start_offset: u64,
    pub end_offset: u64,
    pub bytes_digest: Digest32,
}

#[derive(Clone, Eq, PartialEq)]
pub struct ContextSerializationOutputV2 {
    payload: Vec<u8>,
    segments: Vec<ContextSerializationSegmentV2>,
}

impl fmt::Debug for ContextSerializationOutputV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ContextSerializationOutputV2")
            .field("payload_bytes", &self.payload.len())
            .field("segment_count", &self.segments.len())
            .finish()
    }
}

impl ContextSerializationOutputV2 {
    pub fn new(
        payload: Vec<u8>,
        segments: Vec<ContextSerializationSegmentV2>,
    ) -> Result<Self, ContextCompilerV2Error> {
        validate_segments(&payload, &segments)?;
        Ok(Self { payload, segments })
    }

    #[must_use]
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }

    #[must_use]
    pub fn segments(&self) -> &[ContextSerializationSegmentV2] {
        &self.segments
    }

    fn validate_for_items(
        &self,
        items: &[ContextRealizedItemV2],
    ) -> Result<(), ContextCompilerV2Error> {
        validate_segments(&self.payload, &self.segments)?;
        let mut selected = self
            .segments
            .iter()
            .filter(|segment| segment.kind == ContextSerializationSegmentKindV2::Item);
        for item in items {
            let segment = selected
                .next()
                .ok_or(ContextCompilerV2Error::SerializationMismatch)?;
            if segment.item_id.as_ref() != Some(&item.item_id)
                || segment.role != Some(item.role)
                || segment_bytes(&self.payload, segment)? != item.content
            {
                return Err(ContextCompilerV2Error::SerializationMismatch);
            }
        }
        if selected.next().is_some() {
            return Err(ContextCompilerV2Error::SerializationMismatch);
        }
        Ok(())
    }
}

/// The Source16d producer returns actual bytes and their complete typed partition.
pub trait ContextSerializerV2 {
    fn serializer_digest(&self) -> Digest32;

    fn template_digest(&self) -> Digest32;

    fn tool_schema_digest(&self) -> Digest32;

    fn serialize(
        &self,
        items: &[ContextRealizedItemV2],
    ) -> Result<ContextSerializationOutputV2, ContextCompilerV2Error>;
}

/// A distinct Source16d value. There is no implicit conversion to the shared
/// serialization type and no public constructor for a claimed receipt.
#[derive(Clone, Eq, PartialEq)]
pub struct SerializedContextV2 {
    verified: crate::SerializedContextV2,
    segments: Vec<ContextSerializationSegmentV2>,
}

impl fmt::Debug for SerializedContextV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("Source16dSerializedContextV2")
            .field("verified", &self.verified)
            .field("segment_count", &self.segments.len())
            .finish()
    }
}

impl SerializedContextV2 {
    #[must_use]
    pub const fn receipt(&self) -> &ContextSerializationReceiptV2 {
        self.verified.receipt()
    }

    #[must_use]
    pub fn payload(&self) -> &[u8] {
        self.verified.payload()
    }

    #[must_use]
    pub fn segments(&self) -> &[ContextSerializationSegmentV2] {
        &self.segments
    }

    pub fn validate_for(
        &self,
        compiled: &CompiledContextV2,
        profile: &ContextModelProfileV2,
    ) -> Result<(), ContextCompilerV2Error> {
        self.verified.validate_for(compiled, profile)?;
        validate_segments(self.payload(), &self.segments)?;
        let mut selected = self
            .segments
            .iter()
            .filter(|segment| segment.kind == ContextSerializationSegmentKindV2::Item);
        for candidate in compiled.selected_candidates() {
            let segment = selected
                .next()
                .ok_or(ContextCompilerV2Error::SerializationMismatch)?;
            if segment.item_id.as_ref() != Some(&candidate.item_id)
                || segment.role != Some(candidate.role)
                || segment.bytes_digest != candidate.content_digest
            {
                return Err(ContextCompilerV2Error::SerializationMismatch);
            }
        }
        if selected.next().is_some() {
            return Err(ContextCompilerV2Error::SerializationMismatch);
        }
        Ok(())
    }

    pub fn validate_attachment(
        &self,
        attachment: &ContextAttachmentV2,
        compiled: &CompiledContextV2,
        profile: &ContextModelProfileV2,
    ) -> Result<(), ContextCompilerV2Error> {
        self.validate_for(compiled, profile)?;
        attachment.validate_for(compiled, &self.verified, profile)
    }
}

struct SerializerBridge<'a, S: ?Sized> {
    serializer: &'a S,
    output: Mutex<Option<ContextSerializationOutputV2>>,
}

impl<S: ContextSerializerV2 + ?Sized> crate::ContextSerializerV2 for SerializerBridge<'_, S> {
    fn serializer_digest(&self) -> Digest32 {
        self.serializer.serializer_digest()
    }

    fn template_digest(&self) -> Digest32 {
        self.serializer.template_digest()
    }

    fn tool_schema_digest(&self) -> Digest32 {
        self.serializer.tool_schema_digest()
    }

    fn serialize(
        &self,
        items: &[ContextRealizedItemV2],
    ) -> Result<Vec<u8>, ContextCompilerV2Error> {
        let output = self.serializer.serialize(items)?;
        output.validate_for_items(items)?;
        let mut retained = self
            .output
            .lock()
            .map_err(|_| ContextCompilerV2Error::SerializationMismatch)?;
        if retained.is_some() {
            return Err(ContextCompilerV2Error::SerializationMismatch);
        }
        let payload = output.payload.clone();
        *retained = Some(output);
        Ok(payload)
    }
}

pub fn record_serialization(
    compiled: &CompiledContextV2,
    profile: &ContextModelProfileV2,
    serialization_id: StableId,
    realizations: Vec<ContextRealizedItemV2>,
    serializer: &(impl ContextSerializerV2 + ?Sized),
    tokenizer: &impl ExactTokenizerV2,
) -> Result<SerializedContextV2, ContextCompilerV2Error> {
    let bridge = SerializerBridge {
        serializer,
        output: Mutex::new(None),
    };
    let verified = crate::record_serialization(
        compiled,
        profile,
        serialization_id,
        realizations,
        &bridge,
        tokenizer,
    )?;
    let output = bridge
        .output
        .into_inner()
        .map_err(|_| ContextCompilerV2Error::SerializationMismatch)?
        .ok_or(ContextCompilerV2Error::SerializationMismatch)?;
    if output.payload != verified.payload() {
        return Err(ContextCompilerV2Error::SerializationMismatch);
    }
    let result = SerializedContextV2 {
        verified,
        segments: output.segments,
    };
    result.validate_for(compiled, profile)?;
    Ok(result)
}

pub fn build_attachment(
    compiled: &CompiledContextV2,
    serialization: &SerializedContextV2,
    profile: &ContextModelProfileV2,
    snapshot: &VerifiedAdmissionSnapshotV2,
    attachment_id: StableId,
) -> Result<ContextAttachmentV2, ContextCompilerV2Error> {
    serialization.validate_for(compiled, profile)?;
    crate::build_attachment(
        compiled,
        &serialization.verified,
        profile,
        snapshot,
        attachment_id,
    )
}

pub fn prepare_delivery_v2(
    compiled: &CompiledContextV2,
    serialization: &SerializedContextV2,
    attachment: &ContextAttachmentV2,
    profile: &ContextModelProfileV2,
    snapshot: &VerifiedAdmissionSnapshotV2,
    preparation_id: StableId,
) -> Result<ContextDeliveryPreparationV2, ContextCompilerV2Error> {
    serialization.validate_attachment(attachment, compiled, profile)?;
    crate::prepare_delivery_v2(
        compiled,
        &serialization.verified,
        attachment,
        profile,
        snapshot,
        preparation_id,
    )
}

fn segment_bytes<'a>(
    payload: &'a [u8],
    segment: &ContextSerializationSegmentV2,
) -> Result<&'a [u8], ContextCompilerV2Error> {
    let start = usize::try_from(segment.start_offset)
        .map_err(|_| ContextCompilerV2Error::SerializationMismatch)?;
    let end = usize::try_from(segment.end_offset)
        .map_err(|_| ContextCompilerV2Error::SerializationMismatch)?;
    payload
        .get(start..end)
        .ok_or(ContextCompilerV2Error::SerializationMismatch)
}

fn validate_segments(
    payload: &[u8],
    segments: &[ContextSerializationSegmentV2],
) -> Result<(), ContextCompilerV2Error> {
    if payload.is_empty() {
        return Err(ContextCompilerV2Error::EmptySerializedPayload);
    }
    if segments.is_empty() {
        return Err(ContextCompilerV2Error::SerializationMismatch);
    }
    let mut next = 0_u64;
    let mut items = BTreeSet::new();
    for segment in segments {
        if segment.start_offset != next
            || segment.bytes_digest != Digest32::of_bytes(segment_bytes(payload, segment)?)
        {
            return Err(ContextCompilerV2Error::SerializationMismatch);
        }
        match segment.kind {
            ContextSerializationSegmentKindV2::Framing => {
                if segment.item_id.is_some() || segment.role.is_some() {
                    return Err(ContextCompilerV2Error::SerializationMismatch);
                }
            }
            ContextSerializationSegmentKindV2::Item => {
                let item_id = segment
                    .item_id
                    .as_ref()
                    .ok_or(ContextCompilerV2Error::SerializationMismatch)?;
                if segment.role.is_none() || !items.insert(item_id) {
                    return Err(ContextCompilerV2Error::SerializationMismatch);
                }
            }
        }
        next = segment.end_offset;
    }
    if usize::try_from(next).ok() != Some(payload.len()) {
        return Err(ContextCompilerV2Error::SerializationMismatch);
    }
    Ok(())
}

#[cfg(test)]
#[path = "source16d_serialization_tests.rs"]
mod tests;
