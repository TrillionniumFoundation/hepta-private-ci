use super::*;
use pretty_assertions::assert_eq;

fn binding() -> PlannerRequestBindingV1 {
    PlannerRequestBindingV1 {
        owner_digest: Digest32::of_bytes(b"owner"),
        generation: 1,
        request_digest: Digest32::of_bytes(b"request"),
        query_digest: Digest32::of_bytes(b"query"),
        retrieval_profile_digest: Digest32::of_bytes(b"retrieval"),
        ranker_digest: Digest32::of_bytes(b"unranked"),
        owner_cut_digest: Digest32::of_bytes(b"cut"),
        read_receipt_digest: Digest32::of_bytes(b"read"),
        context_digest: Digest32::of_bytes(b"context"),
        plan_receipt_digest: Digest32::of_bytes(b"plan"),
    }
}

#[test]
fn every_request_field_is_bound() {
    let original = binding();
    let original_digest = original.digest().unwrap();
    for index in 0..10 {
        let mut changed = original.clone();
        let replacement = Digest32::of_bytes(b"changed");
        match index {
            0 => changed.owner_digest = replacement,
            1 => changed.generation += 1,
            2 => changed.request_digest = replacement,
            3 => changed.query_digest = replacement,
            4 => changed.retrieval_profile_digest = replacement,
            5 => changed.ranker_digest = replacement,
            6 => changed.owner_cut_digest = replacement,
            7 => changed.read_receipt_digest = replacement,
            8 => changed.context_digest = replacement,
            _ => changed.plan_receipt_digest = replacement,
        }
        assert_ne!(changed.digest().unwrap(), original_digest);
    }
}

#[test]
fn expiry_is_inclusive_and_plan_substitution_rejects() {
    let original = binding();
    let now = Instant::now();
    let deadline = now + Duration::from_secs(1);
    let lease = PlannerFinalUseLeaseV1 {
        binding: original.digest().unwrap(),
        deadline,
    };
    assert_eq!(lease.revalidate_at(&original, now), Ok(()));
    assert_eq!(
        lease.revalidate_at(&original, deadline),
        Err(PlannerLeaseError::Expired)
    );
    let mut changed = original;
    changed.plan_receipt_digest = Digest32::of_bytes(b"substituted-plan");
    assert_eq!(
        lease.revalidate_at(&changed, now),
        Err(PlannerLeaseError::BindingChanged)
    );
}

#[test]
fn zero_identity_and_unbounded_lifetime_reject() {
    let mut input = binding();
    input.request_digest = Digest32::ZERO;
    assert_eq!(input.digest(), Err(PlannerLeaseError::MissingIdentity));
    assert!(matches!(
        PlannerFinalUseLeaseV1::new(&binding(), Duration::ZERO),
        Err(PlannerLeaseError::InvalidLifetime)
    ));
    assert!(matches!(
        PlannerFinalUseLeaseV1::new(&binding(), Duration::from_secs(2)),
        Err(PlannerLeaseError::InvalidLifetime)
    ));
}
