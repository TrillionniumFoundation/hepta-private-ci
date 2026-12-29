//! Explicit archive/current format separation using the original V1 wire fixture
//! and the actual current MemoryCell producer. No legacy-to-current conversion.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use crate::ContradictionEvidenceV1;
use crate::ContradictionPolarityV1;
use crate::GeneratedCandidateInputV1;
use crate::LegacyGeneratedRecallV1;
use crate::LegacyRecallPacketV1;
use crate::LegacyRecallSelectionV1;
use crate::MemoryCheckpointCodecErrorV1;
use crate::RecallDispositionV1;
use crate::RetrievalChannelV1;
use crate::RetrievalGeneratorOwnerV1;
use crate::RetrievalGeneratorReceiptV1;
use crate::RetrievalSourceCompletenessV1;
use crate::decode_recall_checkpoint_v1;
use crate::decode_recall_checkpoint_v2;
use crate::encode_recall_checkpoint_v1;
use crate::encode_recall_checkpoint_v2;

// Direct original V1 field/tag order, independent of the codec implementation.
// One Lexical record, one digest-only contradiction group and no engram.
const ORIGINAL_RECALL_V1: &[u8] = &[
    0x48, 0x45, 0x50, 0x54, 0x41, 0x2d, 0x52, 0x45, 0x43, 0x41, 0x4c, 0x4c, 0x2d, 0x43, 0x48, 0x45,
    0x43, 0x4b, 0x50, 0x4f, 0x49, 0x4e, 0x54, 0x2d, 0x56, 0x31, 0x00, 0x01, 0x01, 0x01, 0x01, 0x01,
    0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01,
    0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x02, 0x02, 0x02, 0x02, 0x02,
    0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02,
    0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x02, 0x03, 0x03, 0x03, 0x03, 0x03,
    0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03,
    0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x04, 0x04, 0x04, 0x04, 0x04,
    0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04,
    0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x01, 0x00, 0x00, 0x00, 0x01,
    0x00, 0x00, 0x00, 0x0e, 0x61, 0x72, 0x63, 0x68, 0x69, 0x76, 0x65, 0x3a, 0x72, 0x65, 0x63, 0x6f,
    0x72, 0x64, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05,
    0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05,
    0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x05, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x01, 0x00,
    0x00, 0x00, 0x01, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06,
    0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06, 0x06,
    0x06, 0x06, 0x06, 0x00, 0x00, 0x00, 0x01, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07,
    0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07,
    0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x07, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00,
    0x14, 0xec, 0x69, 0x56, 0x3a, 0x5d, 0x5a, 0x68, 0x0c, 0x3a, 0xd0, 0xb8, 0x48, 0xf7, 0xcc, 0x91,
    0x15, 0xdc, 0xef, 0x90, 0x07, 0x82, 0xb8, 0xcd, 0xb0, 0x70, 0x2e, 0x0a, 0x95, 0x2b, 0xba, 0x9a,
    0x00, 0x00, 0x00, 0x00, 0x01, 0x01, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04,
    0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04,
    0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x00, 0x00, 0x00, 0x01, 0x01, 0xd5, 0x4f, 0x73, 0xbd, 0x69,
    0xce, 0xdf, 0xea, 0x2f, 0x1a, 0x83, 0x85, 0x13, 0xa8, 0x8c, 0x4e, 0xd3, 0xa7, 0x90, 0x7f, 0xcc,
    0x2b, 0xe5, 0xf8, 0x5b, 0x4d, 0xb7, 0xc1, 0x12, 0x52, 0x50, 0x9d, 0x00, 0x8f, 0x3c, 0x2b, 0x1a,
    0x16, 0x0e, 0xa3, 0xc1, 0x01, 0x57, 0xe9, 0xa1, 0x6b, 0xa3, 0xc0, 0xe0, 0x04, 0x2b, 0xf2, 0x9e,
    0x03, 0x37, 0x10, 0x6c, 0x89, 0x82, 0xcf, 0x9f, 0x48, 0xea, 0xc6, 0xce, 0x53, 0x80, 0x0a, 0x81,
    0x70, 0xef, 0x72, 0xa9, 0x33, 0x1a, 0x43, 0x1a, 0xd1, 0x85, 0xe5, 0x1a, 0x6e, 0xf4, 0x69, 0x41,
    0x36, 0xc7, 0x36, 0x0d, 0x47, 0x98, 0xcb, 0x68, 0x2d, 0x1a, 0x03, 0x35, 0x00,
];

fn original_archive() -> LegacyGeneratedRecallV1 {
    let generator = RetrievalGeneratorReceiptV1::new(
        RetrievalGeneratorOwnerV1::CognitiveLexical,
        Digest32::from_array([4; 32]),
        Digest32::from_array([8; 32]),
        /*candidate_count*/ 1,
        RetrievalSourceCompletenessV1::Exhausted,
    )
    .unwrap_or_else(|error| panic!("original generator: {error:?}"));
    let mut packet = LegacyRecallPacketV1 {
        cue_digest: Digest32::from_array([1; 32]),
        policy_digest: Digest32::from_array([2; 32]),
        candidate_union_digest: Digest32::from_array([3; 32]),
        generation_vector_digest: Digest32::from_array([4; 32]),
        disposition: RecallDispositionV1::Recalled,
        selections: vec![LegacyRecallSelectionV1 {
            record_id: StableId::new("archive:record")
                .unwrap_or_else(|error| panic!("archive id: {error:?}")),
            record_revision: Revision::new(/*value*/ 1)
                .unwrap_or_else(|error| panic!("archive revision: {error:?}")),
            record_digest: Digest32::from_array([5; 32]),
            weighted_score: FixedQ32::ONE,
            maximum_ood: ProbabilityQ32::ZERO,
            channels: vec![RetrievalChannelV1::Lexical],
            support_digests: vec![Digest32::from_array([6; 32])],
            contradiction_group_digests: vec![Digest32::from_array([7; 32])],
        }],
        omitted_count: 0,
        distinct_channels: 1,
        engram: None,
        packet_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    packet.packet_digest = packet.compute_packet_digest();
    let mut value = LegacyGeneratedRecallV1 {
        packet,
        generator_receipts: vec![generator],
        source_completeness_digest:
            "8f3c2b1a160ea3c10157e9a16ba3c0e0042bf29e0337106c8982cf9f48eac6ce"
                .parse()
                .unwrap_or_else(|error| panic!("original completeness: {error:?}")),
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    value.receipt_digest = value.compute_receipt_digest();
    value
}

#[test]
fn original_v1_archive_roundtrips_exact_bytes_without_typed_upgrade() {
    let original = original_archive();
    let encoded = encode_recall_checkpoint_v1(&original)
        .unwrap_or_else(|error| panic!("encode original: {error:?}"));
    assert_eq!(encoded, ORIGINAL_RECALL_V1);
    let recovered =
        decode_recall_checkpoint_v1(ORIGINAL_RECALL_V1, Digest32::of_bytes(ORIGINAL_RECALL_V1))
            .unwrap_or_else(|error| panic!("decode original: {error:?}"));
    assert_eq!(recovered, original);
    assert_eq!(
        recovered.packet.selections[0].contradiction_group_digests,
        vec![Digest32::from_array([7; 32])]
    );
    assert_eq!(
        encode_recall_checkpoint_v1(&recovered)
            .unwrap_or_else(|error| panic!("re-encode original: {error:?}")),
        ORIGINAL_RECALL_V1
    );
    assert_eq!(
        decode_recall_checkpoint_v2(ORIGINAL_RECALL_V1, Digest32::of_bytes(ORIGINAL_RECALL_V1)),
        Err(MemoryCheckpointCodecErrorV1::InvalidValue("schema"))
    );
    for end in 0..ORIGINAL_RECALL_V1.len() {
        let truncated = &ORIGINAL_RECALL_V1[..end];
        assert!(decode_recall_checkpoint_v1(truncated, Digest32::of_bytes(truncated)).is_err());
    }
}

#[test]
fn current_v2_preserves_both_polarities_from_actual_tick_without_v1_fallback() {
    let proposition = Digest32::of_bytes(b"checkpoint-typed-proposition");
    let mut encodings = Vec::new();
    for polarity in [
        ContradictionPolarityV1::Supports,
        ContradictionPolarityV1::Opposes,
    ] {
        let mut fixture = super::shadow_fixture(/*with_candidate*/ true);
        let evidence = ContradictionEvidenceV1 {
            proposition_digest: proposition,
            polarity,
        };
        let mut batches = fixture.generated.batches.clone();
        batches[0].candidates[0].contradiction_evidence = Some(evidence);
        fixture.generated = GeneratedCandidateInputV1::new(batches)
            .unwrap_or_else(|error| panic!("typed generated input: {error:?}"));
        let tick = super::execute(&fixture).unwrap_or_else(|error| panic!("typed tick: {error:?}"));
        assert_eq!(
            tick.recall.packet.selections[0].contradiction_evidence,
            vec![evidence]
        );
        let bytes = encode_recall_checkpoint_v2(&tick.recall)
            .unwrap_or_else(|error| panic!("encode current: {error:?}"));
        let recovered = decode_recall_checkpoint_v2(&bytes, Digest32::of_bytes(&bytes))
            .unwrap_or_else(|error| panic!("decode current: {error:?}"));
        assert_eq!(recovered, tick.recall);
        assert_eq!(
            encode_recall_checkpoint_v2(&recovered)
                .unwrap_or_else(|error| panic!("re-encode current: {error:?}")),
            bytes
        );
        assert_eq!(
            decode_recall_checkpoint_v1(&bytes, Digest32::of_bytes(&bytes)),
            Err(MemoryCheckpointCodecErrorV1::InvalidValue("schema"))
        );
        encodings.push(bytes);
    }
    assert_ne!(encodings[0], encodings[1]);
}

#[test]
fn legacy_archive_validation_does_not_replace_current_engram_rules() {
    let fixture = super::shadow_fixture(/*with_candidate*/ true);
    let mut tick =
        super::execute(&fixture).unwrap_or_else(|error| panic!("current tick: {error:?}"));
    let engram = tick
        .recall
        .packet
        .engram
        .as_mut()
        .unwrap_or_else(|| panic!("actual fixture engram"));
    engram.active_nodes[0].activation = FixedQ32::ZERO;
    engram.receipt_digest = engram.compute_receipt_digest();
    tick.recall.packet.packet_digest = tick.recall.packet.compute_packet_digest();
    tick.recall.receipt_digest = tick.recall.compute_receipt_digest();
    assert!(encode_recall_checkpoint_v2(&tick.recall).is_err());

    // Construct an historical value explicitly in this fixture. There is no
    // production conversion function and no invented typed polarity.
    let mut packet = LegacyRecallPacketV1 {
        cue_digest: tick.recall.packet.cue_digest,
        policy_digest: tick.recall.packet.policy_digest,
        candidate_union_digest: tick.recall.packet.candidate_union_digest,
        generation_vector_digest: tick.recall.packet.generation_vector_digest,
        disposition: tick.recall.packet.disposition,
        selections: tick
            .recall
            .packet
            .selections
            .iter()
            .map(|selection| LegacyRecallSelectionV1 {
                record_id: selection.record_id.clone(),
                record_revision: selection.record_revision,
                record_digest: selection.record_digest,
                weighted_score: selection.weighted_score,
                maximum_ood: selection.maximum_ood,
                channels: selection.channels.clone(),
                support_digests: selection.support_digests.clone(),
                contradiction_group_digests: Vec::new(),
            })
            .collect(),
        omitted_count: tick.recall.packet.omitted_count,
        distinct_channels: tick.recall.packet.distinct_channels,
        engram: tick.recall.packet.engram,
        packet_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    packet.packet_digest = packet.compute_packet_digest();
    let mut archive = LegacyGeneratedRecallV1 {
        packet,
        generator_receipts: tick.recall.generator_receipts,
        source_completeness_digest: tick.recall.source_completeness_digest,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    archive.receipt_digest = archive.compute_receipt_digest();
    let bytes = encode_recall_checkpoint_v1(&archive)
        .unwrap_or_else(|error| panic!("original archive validation: {error:?}"));
    let recovered = decode_recall_checkpoint_v1(&bytes, Digest32::of_bytes(&bytes))
        .unwrap_or_else(|error| panic!("original archive recovery: {error:?}"));
    assert_eq!(recovered, archive);
    assert_eq!(recovered.authority, AuthorityPosture::DENY_ALL);
    assert!(
        recovered
            .packet
            .engram
            .as_ref()
            .unwrap_or_else(|| panic!("archived engram"))
            .validate()
            .is_err()
    );
}
