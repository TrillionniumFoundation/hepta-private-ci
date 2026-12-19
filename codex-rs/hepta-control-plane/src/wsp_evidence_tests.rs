use pretty_assertions::assert_eq;

use super::*;

use crate::wsp_test_support::fixture;

#[test]
fn immutable_source_verifies_complete_bindings_and_preserves_exact_words() {
    let (source, record) = fixture();
    let digest = Digest32::of_bytes(&source.bytes);
    let verified = verify_weight_evidence(
        &source,
        digest,
        &record.binding,
        &source.scope,
        /*now_micros*/ 101,
    )
    .unwrap();
    assert_eq!(verified.binding(), &record.binding);
    assert_eq!(verified.gross_delta().words(), record.gross_delta.words());
    assert_eq!(verified.absolute_quality(), record.absolute_quality);
    assert_eq!(verified.declared_edit_cost(), 0.0);
    assert_ne!(
        verified.binding().pin(WeightEvidencePin::BaseModel),
        verified.binding().pin(WeightEvidencePin::BaseContainer)
    );
}

#[test]
fn every_independent_pin_and_scope_field_remains_bound() {
    let (source, record) = fixture();
    let digest = Digest32::of_bytes(&source.bytes);
    for pin in 0..WEIGHT_EVIDENCE_PIN_COUNT {
        let mut expected = record.binding.clone();
        expected.pins[pin] = Digest32::of_bytes(b"wrong-pin");
        assert_eq!(
            verify_weight_evidence(
                &source,
                digest,
                &expected,
                &source.scope,
                /*now_micros*/ 101
            )
            .unwrap_err(),
            WeightEvidenceError::BindingMismatch
        );
    }
    let mut scope = source.scope.clone();
    scope.generation = Generation::new(/*value*/ 2).unwrap();
    assert_eq!(
        verify_weight_evidence(
            &source,
            digest,
            &record.binding,
            &scope,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightEvidenceError::InvalidScope
    );
    assert_eq!(
        verify_weight_evidence(
            &source,
            digest,
            &record.binding,
            &source.scope,
            /*now_micros*/ 200
        )
        .unwrap_err(),
        WeightEvidenceError::Expired
    );
}

#[test]
fn qualified_profile_and_bounded_canonical_encoding_are_mandatory() {
    let (mut source, record) = fixture();
    let digest = Digest32::of_bytes(&source.bytes);
    source.profile = false;
    assert_eq!(
        verify_weight_evidence(
            &source,
            digest,
            &record.binding,
            &source.scope,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightEvidenceError::UnsupportedProfile
    );
    source.profile = true;
    source.bytes.push(0);
    assert_eq!(
        verify_weight_evidence(
            &source,
            Digest32::of_bytes(&source.bytes),
            &record.binding,
            &source.scope,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightEvidenceError::InvalidEncoding
    );
    source.bytes = vec![0; MAX_WEIGHT_EVIDENCE_BYTES + 1];
    assert_eq!(
        verify_weight_evidence(
            &source,
            Digest32::of_bytes(&source.bytes),
            &record.binding,
            &source.scope,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightEvidenceError::LimitExceeded
    );
}

#[test]
fn changed_bytes_partial_scope_and_zero_word_program_conflation_are_rejected() {
    let (mut source, mut record) = fixture();
    let digest = Digest32::of_bytes(&source.bytes);
    source.bytes[50] ^= 1;
    assert_eq!(
        verify_weight_evidence(
            &source,
            digest,
            &record.binding,
            &source.scope,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightEvidenceError::BindingMismatch
    );
    record.binding.original_parameter_words_changed = 1;
    assert_eq!(
        encode_weight_evidence(&record).unwrap_err(),
        WeightEvidenceError::BindingMismatch
    );
    record.binding.original_parameter_words_changed = 0;
    record.binding.world_count = 0;
    assert_eq!(
        encode_weight_evidence(&record).unwrap_err(),
        WeightEvidenceError::BindingMismatch
    );
}

#[test]
fn nonfinite_declared_cost_and_duplicate_cost_accounting_are_rejected() {
    let (_, mut record) = fixture();
    record.declared_edit_cost = f64::NAN;
    assert_eq!(
        encode_weight_evidence(&record).unwrap_err(),
        WeightEvidenceError::InvalidAccounting
    );
    record.declared_edit_cost = 0.0;
    let id = Digest32::of_bytes(b"same-term");
    record.already_subtracted_accounting_ids = vec![id, id];
    assert_eq!(
        encode_weight_evidence(&record).unwrap_err(),
        WeightEvidenceError::InvalidAccounting
    );
}

#[test]
fn measurement_wire_binds_exact_contract_and_refuses_legacy_v1_inference() {
    use crate::wsp_measure::*;
    let (mut source, record) = fixture();
    let bytes = encode_weight_measure(&record.binding.measure).unwrap();
    assert_eq!(
        decode_weight_measure(&bytes).unwrap(),
        record.binding.measure
    );
    for end in 0..bytes.len() {
        assert!(decode_weight_measure(&bytes[..end]).is_err());
    }
    let mut extended = bytes;
    extended.push(0);
    assert!(decode_weight_measure(&extended).is_err());
    source.bytes[..8].copy_from_slice(b"HWPSEV01");
    assert_eq!(
        verify_weight_evidence(
            &source,
            Digest32::of_bytes(&source.bytes),
            &record.binding,
            &source.scope,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightEvidenceError::InvalidEncoding
    );
    let mut wrong = record;
    wrong.binding.measure.aggregation =
        WeightMeasureAggregation::UniformCohortRootMean { world_count: 3 };
    assert_eq!(
        encode_weight_evidence(&wrong).unwrap_err(),
        WeightEvidenceError::BindingMismatch
    );
}

#[test]
fn contradictory_absolute_values_refuse_but_correlated_tight_delta_is_valid() {
    use crate::wsp_test_support::band;
    let (_, mut record) = fixture();
    record.gross_delta = band(/*lower*/ 1.0, /*upper*/ 1.0);
    record.absolute_quality = Some([
        band(/*lower*/ 10.0, /*upper*/ 10.0),
        band(/*lower*/ 9.0, /*upper*/ 9.0),
    ]);
    assert_eq!(
        encode_weight_evidence(&record).unwrap_err(),
        WeightEvidenceError::InconsistentAbsoluteQuality
    );
    record.gross_delta = band(/*lower*/ 0.20, /*upper*/ 0.21);
    record.absolute_quality = Some([
        band(/*lower*/ 0.10, /*upper*/ 0.20),
        band(/*lower*/ 0.30, /*upper*/ 0.50),
    ]);
    assert!(encode_weight_evidence(&record).is_ok());
}
