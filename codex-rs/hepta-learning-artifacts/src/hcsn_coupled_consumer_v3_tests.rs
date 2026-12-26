use pretty_assertions::assert_eq;

use super::*;
use crate::hcsn_coupled_parameters_v3::HcsnCoupledBlockV3;

#[test]
fn withdrawal_blocks_publication_and_warm_consumer_cannot_revive_from_backup() {
    let fixture = Fixture::new(FISHER);
    let prepared = fixture.prepare().fixture("before withdrawal");
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    fixture.withdraw(&mut owner);
    assert!(prepared.publish(&mut owner).is_err());
    drop(owner);
    let mut owner = fixture.publish();
    let mut consumer = fixture.load(&owner).fixture("load");
    let contract = fixture.binding.parameter_contract.digest();
    let features = numbers(FISHER, "features");
    consumer
        .evaluate(&owner, contract, &features, 10)
        .fixture("first use");
    fixture.withdraw(&mut owner);
    assert!(matches!(
        consumer.evaluate(&owner, contract, &features, 11),
        Err(HcsnCoupledConsumerErrorV3::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    drop(owner);
    let mut config = fixture.config.clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    let backup = LearningArtifactOwnerService::open(config).fixture("old withdrawal backup");
    assert!(matches!(
        consumer.evaluate(&backup, contract, &features, 12),
        Err(HcsnCoupledConsumerErrorV3::Unavailable)
    ));
}

#[test]
fn foreign_frontier_expiry_and_backwards_clock_close_consumers() {
    let fixture = Fixture::new(FISHER);
    let owner = fixture.publish();
    let other_record = FISHER
        .trim()
        .split("\n\n")
        .nth(1)
        .fixture("second real candidate");
    let foreign = Fixture::new(other_record);
    let foreign_owner = foreign.publish();
    let contract = fixture.binding.parameter_contract.digest();
    let features = numbers(FISHER, "features");
    let mut consumer = fixture.load(&owner).fixture("load");
    assert!(
        consumer
            .evaluate(&foreign_owner, contract, &features, 11)
            .is_err()
    );
    assert!(matches!(
        consumer.evaluate(&owner, contract, &features, 12),
        Err(HcsnCoupledConsumerErrorV3::Unavailable)
    ));
    for now in [9, 1001] {
        let mut consumer = fixture.load(&owner).fixture("reload");
        assert!(matches!(
            consumer.evaluate(&owner, contract, &features, now),
            Err(HcsnCoupledConsumerErrorV3::OwnerUnavailable)
        ));
    }
}

#[test]
fn invalid_feature_contract_or_values_discard_the_numeric_cache() {
    let fixture = Fixture::new(FISHER);
    let owner = fixture.publish();
    let contract = fixture.binding.parameter_contract.digest();
    let features = numbers(FISHER, "features");
    let mut consumer = fixture.load(&owner).fixture("load");
    assert!(matches!(
        consumer.evaluate(&owner, digest("wrong feature definition"), &features, 11),
        Err(HcsnCoupledConsumerErrorV3::InputContractMismatch)
    ));
    assert!(matches!(
        consumer.evaluate(&owner, contract, &features, 12),
        Err(HcsnCoupledConsumerErrorV3::Unavailable)
    ));
    for invalid in [
        vec![1.0, f64::NAN, 0.0, -1.0, -1.0],
        vec![1.0, 0.36, 0.0, -1.0, -1.0],
        vec![1.0, 0.0, 0.0, 1.0, -1.0],
        vec![0.0; 5],
        vec![1.0; 4],
    ] {
        let mut consumer = fixture.load(&owner).fixture("reload");
        assert!(matches!(
            consumer.evaluate(&owner, contract, &invalid, 11),
            Err(HcsnCoupledConsumerErrorV3::Numeric(
                HcsnCoupledParameterErrorV3::InvalidInput
            ))
        ));
        assert!(matches!(
            consumer.evaluate(&owner, contract, &features, 12),
            Err(HcsnCoupledConsumerErrorV3::Unavailable)
        ));
    }
}

#[test]
fn typed_drift_preserves_subnormals_and_rejects_finite_overflow_and_range() {
    let contract = binding(FISHER).parameter_contract;
    let bytes = encode_hcsn_coupled_parameters_v3(contract, [0.0, 0.5, 0.0, 1.0, 1.0])
        .fixture("bounded coefficients");
    let block = HcsnCoupledBlockV3::decode(&bytes, contract).fixture("typed block");
    assert_eq!(
        block
            .evaluate(&[1.0, f64::from_bits(3), 0.0, -0.0, -0.0])
            .fixture("subnormal ties to even")
            .to_bits(),
        2
    );
    assert_eq!(
        block.evaluate(&[1.0, 0.0, 0.0, -f64::MAX, -f64::MAX]),
        Err(HcsnCoupledParameterErrorV3::NumericOverflow)
    );
    assert_eq!(
        block.evaluate(&[1.0, 0.0, 0.0, -1.0, -1.5]),
        Err(HcsnCoupledParameterErrorV3::DriftOutOfRange)
    );
    assert_eq!(
        block.evaluate(&[1.0, 0.0, 0.0, -f64::INFINITY, 0.0]),
        Err(HcsnCoupledParameterErrorV3::InvalidInput)
    );
}

#[test]
fn cold_load_rejects_mutated_payload_and_changed_source_binding() {
    let mut fixture = Fixture::new(FISHER);
    let owner = fixture.publish();
    drop(fixture.load(&owner).fixture("initial load"));
    fixture.binding.time_profile_digest = digest("reset window clock");
    assert!(matches!(
        fixture.load(&owner),
        Err(HcsnCoupledConsumerErrorV3::Binding(
            HcsnFisherCandidateErrorV3::MissingLineage
        ))
    ));
    fixture.binding = binding(FISHER);
    fixture.binding.dataset_digest = digest("foreign source");
    assert!(matches!(
        fixture.load(&owner),
        Err(HcsnCoupledConsumerErrorV3::Binding(
            HcsnFisherCandidateErrorV3::ManifestMismatch
        ))
    ));
    fixture.binding = binding(FISHER);
    std::fs::write(
        fixture.root.path().join("consumer-payload"),
        b"changed payload",
    )
    .fixture("tamper pinned file");
    assert!(fixture.load(&owner).is_err());
}
