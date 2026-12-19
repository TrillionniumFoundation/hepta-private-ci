use std::fmt::Debug;

use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::*;
use crate::ModalityProjectorV1;
use crate::canonical_modality_projector_digest_v1;

const Q: i64 = 1 << 24;
const IDS: [&str; 4] = ["modality:text", "modality:image", "modality:audio", "modality:video"];

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn profile(first_weights: [i64; 4], biases: [i64; 4]) -> F32WordStemProfileV1 {
    let generation = must(Generation::new(1));
    let projectors = IDS.iter().enumerate().map(|(index, id)| {
        let id = must(StableId::new(*id));
        let mut weights = vec![0; 4 * 768];
        weights[0] = first_weights[index];
        let bias = vec![biases[index]; 4];
        let digest = canonical_modality_projector_digest_v1(
            &id, generation, /*input_width*/ 768, /*output_width*/ 4, &weights, &bias,
        );
        must(ModalityProjectorV1::new(
            id, generation, digest, /*input_width*/ 768, /*output_width*/ 4, weights, bias,
        ))
    }).collect();
    must(F32WordStemProfileV1::new(must(MultimodalStemProjectionV1::new(generation, projectors))))
}

fn present(index: usize, first_word: u32) -> F32WordSlotV1 {
    let mut words = [0; 768];
    words[0] = first_word;
    F32WordSlotV1::Present {
        modality_id: must(StableId::new(IDS[index])),
        kind: F32WordKindV1::Raw,
        source_digest: Digest32::of_bytes(b"fixture source bytes"),
        producer_digest: Digest32::of_bytes(b"fixture declared producer"),
        words: Arc::new(words),
    }
}

fn only_text(word: u32) -> [F32WordSlotV1; 4] {
    [present(/*index*/ 0, word), F32WordSlotV1::Missing, F32WordSlotV1::Missing, F32WordSlotV1::Missing]
}

#[test]
fn exact_word_rounding_keeps_halfway_even_signs_and_boundaries() {
    // Analytical dyadic oracles: 2^-25 is half a Q24 unit, not a float estimate.
    let cases = [
        (0, 0), (0x8000_0000, 0), (1, 0), (0x8000_0001, 0),
        (0x32ff_ffff, 0), (0x3300_0000, 0), (0x3300_0001, 1),
        (0xb2ff_ffff, 0), (0xb300_0000, 0), (0xb300_0001, -1),
        (0x33c0_0000, 2), (0xb3c0_0000, -2), // +/-1.5 raw units.
        (0x3420_0000, 2), (0xb420_0000, -2), // +/-2.5 raw units.
        (0x3440_0000, 3), (0x3f80_0000, Q), (0xbf80_0000, -Q),
        (0x40ff_ffff, 8 * Q - 8), (0x4100_0000, 8 * Q), (0xc100_0000, -8 * Q),
    ];
    for (word, expected) in cases {
        assert_eq!(quantize_f32_word_q24_v1(word), Ok(expected), "word={word:08x}");
    }
}

#[test]
fn invalid_words_reject_before_any_rounding_or_clamping() {
    for word in [0x7f80_0000, 0xff80_0000, 0x7fc0_0000, 0xff80_0001] {
        assert_eq!(quantize_f32_word_q24_v1(word), Err(F32WordStemErrorV1::NonFiniteWord(word)));
    }
    for word in [0x4100_0001, 0xc100_0001, 0x7f7f_ffff, 0xff7f_ffff] {
        assert_eq!(quantize_f32_word_q24_v1(word), Err(F32WordStemErrorV1::WordOutOfRange(word)));
    }
    let frozen = profile(/*first_weights*/ [0; 4], /*biases*/ [0; 4]);
    let source = only_text(0x7fc0_0000);
    let original = source.clone();
    assert_eq!(frozen.project(&source), Err(F32WordStemErrorV1::NonFiniteWord(0x7fc0_0000)));
    assert_eq!(source, original); // A zero weight does not excuse invalid source words.
}

#[test]
fn actual_stem_truncates_negative_dot_product_and_omits_missing_bias() {
    let frozen = profile(/*first_weights*/ [-Q / 2, Q, Q, Q], /*biases*/ [0, Q, Q / 4, -Q]);
    let source = [
        present(/*index*/ 0, /*first_word*/ 0x3440_0000),
        F32WordSlotV1::Missing,
        present(/*index*/ 2, /*first_word*/ 0x3f80_0000),
        F32WordSlotV1::Missing,
    ];
    let output = must(frozen.project(&source));
    assert_eq!(output.stem_output().feature_vector_q24(), &[
        -1, 0, 0, 0, 0, 0, 0, 0,
        5 * Q / 4, Q / 4, Q / 4, Q / 4, 0, 0, 0, 0,
        0, Q, 0, Q,
    ]);
    assert_eq!(
        (output.stem_output().missing_mask(), output.slots(), output.profile(), output.authority()),
        (0b1010, &source, &frozen, AuthorityPosture::DENY_ALL),
    );
    assert_eq!(must(frozen.project(&source)), output);
}

#[test]
fn original_words_kind_and_declared_identities_survive_equal_quantization() {
    let frozen = profile(/*first_weights*/ [0; 4], /*biases*/ [0; 4]);
    let mut source = only_text(0);
    let before = source.clone();
    let baseline = must(frozen.project(&source));
    let mut variants = [only_text(0x8000_0000), only_text(0), only_text(0), only_text(0)];
    let F32WordSlotV1::Present { kind, .. } = &mut variants[1][0] else { panic!("fixture") };
    *kind = F32WordKindV1::Unit; // Tag binding, not unit-norm validation.
    let F32WordSlotV1::Present { source_digest, .. } = &mut variants[2][0] else { panic!("fixture") };
    *source_digest = Digest32::of_bytes(b"different source bytes");
    let F32WordSlotV1::Present { producer_digest, .. } = &mut variants[3][0] else { panic!("fixture") };
    *producer_digest = Digest32::of_bytes(b"different declared producer");
    for variant in variants {
        let output = must(frozen.project(&variant));
        assert_eq!(output.stem_output(), baseline.stem_output());
        assert_ne!(output.word_input_digest(), baseline.word_input_digest());
        assert_ne!(output.result_digest(), baseline.result_digest());
        assert_eq!(output.slots(), &variant);
    }
    let F32WordSlotV1::Present { words, .. } = &mut source[0] else { panic!("fixture") };
    Arc::make_mut(words)[0] = 0x3f80_0000;
    assert_eq!(baseline.slots(), &before); // Caller mutation cannot alter a retained result.
    assert_ne!(baseline.slots(), &source);
}

#[test]
fn changed_frozen_projector_changes_binding_even_when_slot_is_missing() {
    let first = profile(/*first_weights*/ [0; 4], /*biases*/ [0; 4]);
    let second = profile(/*first_weights*/ [0, 0, 0, Q], /*biases*/ [0; 4]);
    let source = only_text(0);
    let left = must(first.project(&source));
    let right = must(second.project(&source));
    assert_eq!(left.stem_output().feature_vector_q24(), right.stem_output().feature_vector_q24());
    assert_ne!(left.profile().digest(), right.profile().digest());
    assert_ne!(left.word_input_digest(), right.word_input_digest());
    assert_ne!(left.result_digest(), right.result_digest());
    assert_eq!(left.slots(), right.slots());
}

#[test]
fn wrong_slot_empty_identity_shape_and_all_missing_never_make_output() {
    let frozen = profile(/*first_weights*/ [0; 4], /*biases*/ [0; 4]);
    let mut source = only_text(0);
    source.swap(0, 1);
    assert_eq!(frozen.project(&source), Err(F32WordStemErrorV1::SlotMismatch(1)));
    let mut source = only_text(0);
    let F32WordSlotV1::Present { producer_digest, .. } = &mut source[0] else { panic!("fixture") };
    *producer_digest = Digest32::ZERO;
    assert_eq!(frozen.project(&source), Err(F32WordStemErrorV1::EmptyDigest { slot: 0, field: "producer" }));
    let absent = std::array::from_fn(|_| F32WordSlotV1::Missing);
    assert_eq!(frozen.project(&absent), Err(F32WordStemErrorV1::Stem(MultimodalStemError::NoModalitiesPresent)));
    let three = must(MultimodalStemProjectionV1::new(
        frozen.projection().generation(), frozen.projection().projectors()[..3].to_vec(),
    ));
    assert_eq!(F32WordStemProfileV1::new(three), Err(F32WordStemErrorV1::ProfileShape));
}

#[test]
fn existing_stem_output_range_failure_is_preserved() {
    let frozen = profile(/*first_weights*/ [8 * Q, 0, 0, 0], /*biases*/ [0; 4]);
    let source = only_text(0x4100_0000);
    assert_eq!(frozen.project(&source), Err(F32WordStemErrorV1::Stem(
        MultimodalStemError::OutputRangeViolation { modality: IDS[0].to_owned() },
    )));
}
