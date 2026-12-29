use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn context() -> TestResult<QualificationContext> {
    Ok(QualificationContext {
        candidate_source_digest: Digest32::of_bytes(b"candidate-source"),
        merge_base_digest: Digest32::of_bytes(b"merge-base"),
        cargo_lock_digest: Digest32::of_bytes(b"cargo-lock"),
        target_triple: StableId::new("x86_64-unknown-linux-gnu")?,
    })
}

#[test]
fn runner_executes_the_complete_negative_matrix_without_authority() -> TestResult {
    let bound = qualify_with_context(context()?)?;
    assert_eq!(bound.receipt, qualify()?);
    assert_eq!(
        bound
            .receipt
            .cases
            .iter()
            .map(|case| (case.case, case.observed_error))
            .collect::<Vec<_>>(),
        vec![
            (crate::NegativeCase::Expired, "expired"),
            (crate::NegativeCase::Revoked, "revoked"),
            (crate::NegativeCase::Replay, "replay"),
            (crate::NegativeCase::PayloadDrift, "payload_mismatch"),
        ]
    );
    assert!(!bound.receipt.authority.grants_any());
    assert!(!bound.qualification_digest.is_zero());
    Ok(())
}

#[test]
fn qualification_is_deterministic_and_source_bound() -> TestResult {
    let first = qualify_with_context(context()?)?;
    assert_eq!(first, qualify_with_context(context()?)?);

    let mut source = context()?;
    source.candidate_source_digest = Digest32::of_bytes(b"other-candidate");
    let mut merge_base = context()?;
    merge_base.merge_base_digest = Digest32::of_bytes(b"other-base");
    let mut cargo_lock = context()?;
    cargo_lock.cargo_lock_digest = Digest32::of_bytes(b"other-lock");
    let mut target = context()?;
    target.target_triple = StableId::new("aarch64-unknown-linux-gnu")?;
    for changed in [source, merge_base, cargo_lock, target] {
        let bound = qualify_with_context(changed)?;
        assert_eq!(first.receipt, bound.receipt);
        assert_ne!(first.qualification_digest, bound.qualification_digest);
    }
    Ok(())
}

#[test]
fn empty_provenance_is_rejected_before_cases_run() -> TestResult {
    let mut source = context()?;
    source.candidate_source_digest = Digest32::from_array([0; 32]);
    let mut merge_base = context()?;
    merge_base.merge_base_digest = Digest32::from_array([0; 32]);
    let mut cargo_lock = context()?;
    cargo_lock.cargo_lock_digest = Digest32::from_array([0; 32]);
    for invalid in [source, merge_base, cargo_lock] {
        assert_eq!(
            qualify_with_context(invalid),
            Err(SourceBoundQualificationError::InvalidContext)
        );
    }
    Ok(())
}
