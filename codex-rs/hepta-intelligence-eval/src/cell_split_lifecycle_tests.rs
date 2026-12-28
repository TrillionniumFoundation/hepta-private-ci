use super::*;

fn id(value: &str) -> Result<codex_hepta_types::StableId, String> {
    codex_hepta_types::StableId::new(value).map_err(|error| format!("id: {error:?}"))
}

fn digest(seed: u8) -> codex_hepta_types::Digest32 {
    codex_hepta_types::Digest32::from_array([seed; 32])
}

#[test]
fn canary_receipt_binds_dispatch_fence_generation_and_rollback() -> Result<(), String> {
    let receipt = CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
        split_id: id("split.1")?,
        candidate_generation: codex_hepta_types::Generation::new(/*value*/ 8).expect("generation"),
        dispatch_receipt_digest: digest(/*seed*/ 1),
        old_route_fence_digest: digest(/*seed*/ 2),
        child_route_digest: digest(/*seed*/ 3),
        observed_requests: 10,
        failed_requests: 0,
        rollback_verified: true,
    })
    .expect("receipt");
    receipt.verify_digest().expect("digest");
    let mut tampered = receipt;
    tampered.observed_requests = 11;
    assert_eq!(
        tampered.verify_digest(),
        Err(CellSplitLifecycleErrorV1::Digest)
    );
    Ok(())
}

#[test]
fn canary_rejects_failed_count_above_observed() -> Result<(), String> {
    assert_eq!(
        CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
            split_id: id("split.2")?,
            candidate_generation: codex_hepta_types::Generation::new(/*value*/ 2)
                .expect("generation"),
            dispatch_receipt_digest: digest(/*seed*/ 1),
            old_route_fence_digest: digest(/*seed*/ 2),
            child_route_digest: digest(/*seed*/ 3),
            observed_requests: 1,
            failed_requests: 2,
            rollback_verified: false,
        }),
        Err(CellSplitLifecycleErrorV1::InvalidEvidence)
    );
    Ok(())
}

#[test]
fn zero_observation_canary_cannot_qualify_retention() -> Result<(), String> {
    assert_eq!(
        CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
            split_id: id("split.zero")?,
            candidate_generation: codex_hepta_types::Generation::new(/*value*/ 8)
                .expect("generation"),
            dispatch_receipt_digest: digest(/*seed*/ 1),
            old_route_fence_digest: digest(/*seed*/ 2),
            child_route_digest: digest(/*seed*/ 3),
            observed_requests: 0,
            failed_requests: 0,
            rollback_verified: true,
        }),
        Err(CellSplitLifecycleErrorV1::InvalidEvidence)
    );

    // Defense in depth: a pre-existing, digest-consistent legacy record
    // with zero observed requests cannot silently pass retention.
    let mut legacy = CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
        split_id: id("split.legacy")?,
        candidate_generation: codex_hepta_types::Generation::new(/*value*/ 8).expect("generation"),
        dispatch_receipt_digest: digest(/*seed*/ 1),
        old_route_fence_digest: digest(/*seed*/ 2),
        child_route_digest: digest(/*seed*/ 3),
        observed_requests: 1,
        failed_requests: 0,
        rollback_verified: true,
    })
    .expect("valid starting receipt");
    legacy.observed_requests = 0;
    legacy.receipt_digest = legacy.digest();
    assert!(!legacy.passes());
    assert_eq!(
        legacy.verify_digest(),
        Err(CellSplitLifecycleErrorV1::InvalidEvidence)
    );
    Ok(())
}

#[test]
fn digest_consistent_but_invalid_canary_must_not_pass_retention() -> Result<(), String> {
    let original = CellSplitCanaryReceiptV1::new(CellSplitCanaryReceiptInputV1 {
        split_id: id("split.forged")?,
        candidate_generation: codex_hepta_types::Generation::new(/*value*/ 8).expect("generation"),
        dispatch_receipt_digest: digest(/*seed*/ 1),
        old_route_fence_digest: digest(/*seed*/ 2),
        child_route_digest: digest(/*seed*/ 3),
        observed_requests: 10,
        failed_requests: 0,
        rollback_verified: true,
    })
    .expect("valid baseline");

    // An adversary can recompute an *unkeyed* SHA-256 receipt digest after
    // deleting a mandatory dispatch, old-route fence or child-route anchor.
    // The resulting digest remains self-consistent but proves no admission.
    for missing in 0..3 {
        let mut forged = original.clone();
        match missing {
            0 => forged.dispatch_receipt_digest = codex_hepta_types::Digest32::ZERO,
            1 => forged.old_route_fence_digest = codex_hepta_types::Digest32::ZERO,
            _ => forged.child_route_digest = codex_hepta_types::Digest32::ZERO,
        }
        forged.receipt_digest = forged.digest();
        assert_eq!(
            forged.verify_digest(),
            Err(CellSplitLifecycleErrorV1::InvalidEvidence),
        );
        assert!(!forged.passes());
    }

    let mut impossible = original;
    impossible.failed_requests = impossible.observed_requests + 1;
    impossible.receipt_digest = impossible.digest();
    assert_eq!(
        impossible.verify_digest(),
        Err(CellSplitLifecycleErrorV1::InvalidEvidence),
    );
    assert!(!impossible.passes());
    Ok(())
}
