use super::*;

fn id(value: &str) -> codex_hepta_types::StableId {
    codex_hepta_types::StableId::new(value).expect("id")
}

fn digest(seed: u8) -> codex_hepta_types::Digest32 {
    codex_hepta_types::Digest32::from_array([seed; 32])
}

#[test]
fn canary_receipt_binds_dispatch_fence_generation_and_rollback() {
    let receipt = CellSplitCanaryReceiptV1::new(
        id("split.1"),
        codex_hepta_types::Generation::new(/*value*/ 8).expect("generation"),
        digest(/*seed*/ 1),
        digest(/*seed*/ 2),
        digest(/*seed*/ 3),
        /*observed_requests*/ 10,
        /*failed_requests*/ 0,
        /*rollback_verified*/ true,
    )
    .expect("receipt");
    receipt.verify_digest().expect("digest");
    let mut tampered = receipt;
    tampered.observed_requests = 11;
    assert_eq!(
        tampered.verify_digest(),
        Err(CellSplitLifecycleErrorV1::Digest)
    );
}

#[test]
fn canary_rejects_failed_count_above_observed() {
    assert_eq!(
        CellSplitCanaryReceiptV1::new(
            id("split.2"),
            codex_hepta_types::Generation::new(/*value*/ 2).expect("generation"),
            digest(/*seed*/ 1),
            digest(/*seed*/ 2),
            digest(/*seed*/ 3),
            /*observed_requests*/ 1,
            /*failed_requests*/ 2,
            /*rollback_verified*/ false,
        ),
        Err(CellSplitLifecycleErrorV1::InvalidEvidence)
    );
}

#[test]
fn zero_observation_canary_cannot_qualify_retention() {
    assert_eq!(
        CellSplitCanaryReceiptV1::new(
            id("split.zero"),
            codex_hepta_types::Generation::new(/*value*/ 8).expect("generation"),
            digest(/*seed*/ 1),
            digest(/*seed*/ 2),
            digest(/*seed*/ 3),
            /*observed_requests*/ 0,
            /*failed_requests*/ 0,
            /*rollback_verified*/ true,
        ),
        Err(CellSplitLifecycleErrorV1::InvalidEvidence)
    );

    // Defense in depth: a pre-existing, digest-consistent legacy record
    // with zero observed requests cannot silently pass retention.
    let mut legacy = CellSplitCanaryReceiptV1::new(
        id("split.legacy"),
        codex_hepta_types::Generation::new(/*value*/ 8).expect("generation"),
        digest(/*seed*/ 1),
        digest(/*seed*/ 2),
        digest(/*seed*/ 3),
        /*observed_requests*/ 1,
        /*failed_requests*/ 0,
        /*rollback_verified*/ true,
    )
    .expect("valid starting receipt");
    legacy.observed_requests = 0;
    legacy.receipt_digest = legacy.digest();
    assert!(!legacy.passes());
}
