//! Explicit V2 fields for current typed contradiction evidence.
//!
//! The common V1 scalar, graph and receipt codecs retain their existing tags.
//! Only current Recall values use these fields and the V2 magic; a legacy
//! digest-only group never supplies a polarity through this module.

use super::Codec;
use super::MemoryCheckpointCodecErrorV1;
use super::Reader;
use super::Result;
use super::Writer;
use crate::ContradictionEvidenceV1;
use crate::ContradictionPolarityV1;
use crate::GeneratedRecallV1;
use crate::RecallPacketV1;
use crate::RecallSelectionV1;

macro_rules! fields {
    ($type:ident { $($field:ident),+ $(,)? }) => {
        impl Codec for $type {
            fn write(&self, writer: &mut Writer) -> Result<()> {
                $(self.$field.write(writer)?;)+
                Ok(())
            }
            fn read(reader: &mut Reader<'_>) -> Result<Self> {
                Ok(Self { $($field: Codec::read(reader)?,)+ })
            }
        }
    };
}

impl Codec for ContradictionPolarityV1 {
    fn write(&self, writer: &mut Writer) -> Result<()> {
        match self {
            Self::Supports => 1_u8.write(writer),
            Self::Opposes => 2_u8.write(writer),
        }
    }

    fn read(reader: &mut Reader<'_>) -> Result<Self> {
        match u8::read(reader)? {
            1 => Ok(Self::Supports),
            2 => Ok(Self::Opposes),
            _ => Err(MemoryCheckpointCodecErrorV1::InvalidValue(
                "contradiction polarity",
            )),
        }
    }
}

fields!(ContradictionEvidenceV1 {
    proposition_digest,
    polarity
});
fields!(RecallSelectionV1 {
    record_id,
    record_revision,
    record_digest,
    weighted_score,
    maximum_ood,
    channels,
    support_digests,
    contradiction_evidence,
});
fields!(RecallPacketV1 {
    cue_digest,
    policy_digest,
    candidate_union_digest,
    generation_vector_digest,
    disposition,
    selections,
    omitted_count,
    distinct_channels,
    engram,
    packet_digest,
    authority,
});
fields!(GeneratedRecallV1 {
    packet,
    generator_receipts,
    source_completeness_digest,
    receipt_digest,
    authority,
});
