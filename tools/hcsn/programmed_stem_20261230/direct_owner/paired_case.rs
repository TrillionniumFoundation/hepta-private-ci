
#[test]
fn paired_810x193_real_candidate_under_test_owner() {
    let base = include_bytes!("../../../base.f64").to_vec();
    let child = include_bytes!("../../../child.f64").to_vec();
    assert_eq!(
        Digest32::of_bytes(&base).to_string(),
        "1f8d4e9901b47fbb68bf812546b2b856aaf368d0196f80c5b64b535a16ed7c3e"
    );
    assert_eq!(
        Digest32::of_bytes(&child).to_string(),
        "006d258af8276f45238620791d802ea7641c72252f2a1a3bdae94aa183f3bd30"
    );
    assert_eq!(
        Digest32::of_bytes(REPLAY).to_string(),
        "95b3506c57534ff9e995d49aac050caa49daac99671f91150d90254e91c34b2d"
    );
    let f = Direct::with_matrices(base, child, 810, 193, 398);
    assert!(f.owner.prepare().is_err());
    let candidate = f.prepare().fixture("real paired weights under test identity");
    let mut owner = LearningArtifactOwnerService::open(f.owner.config.clone()).fixture("open");
    let first = candidate.clone().publish(&mut owner).fixture("publish");
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(first, candidate.publish(&mut owner).fixture("retry"));
    drop(owner);
    let mut config = f.owner.config.clone();
    config.required_current_head = Some(f.owner.request.signed_current_head.clone());
    let reopened = LearningArtifactOwnerService::open(config).fixture("reopen");
    assert_eq!(
        reopened.registry().state(&f.binding.artifact_id),
        Some(ArtifactState::Candidate)
    );
    assert_eq!(reopened.registry().snapshot().head_digest, first.registry_head_digest);
}
