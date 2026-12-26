use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}
fn digest(value: u8) -> Digest32 {
    Digest32::from_array([value; 32])
}

fn envelope() -> IterationEnvelopeV1 {
    IterationEnvelopeV1 {
        envelope_id: id("iteration:envelope:1"),
        base_commit: digest(1),
        base_tree: digest(2),
        objective_digest: digest(3),
        grammar_digest: digest(4),
        maximum_files: 10,
        maximum_diff_bytes: 1_024,
        maximum_candidates: 4,
        maximum_parallel_sandboxes: 2,
        expiry_unix_seconds: 100,
    }
}

#[test]
fn envelope_digest_binds_every_budget_and_expiry() {
    let mut value = envelope();
    let base = iteration_envelope_digest_v1(&value).expect("digest");
    value.maximum_diff_bytes += 1;
    assert_ne!(
        base,
        iteration_envelope_digest_v1(&value).expect("changed digest")
    );
    value.maximum_diff_bytes -= 1;
    value.expiry_unix_seconds += 1;
    assert_ne!(
        base,
        iteration_envelope_digest_v1(&value).expect("expiry digest")
    );
}

#[test]
fn deadline_cannot_extend_or_outlive_envelope() {
    let value = envelope();
    assert!(validate_deadline(&value, 100, 10).is_ok());
    assert!(matches!(
        validate_deadline(&value, 101, 10),
        Err(SelfIterationPlasticityErrorV1::InvalidDeadline)
    ));
    assert!(matches!(
        validate_deadline(&value, 100, 101),
        Err(SelfIterationPlasticityErrorV1::Expired)
    ));
}
