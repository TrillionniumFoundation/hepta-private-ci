use super::*;
use crate::IdProfileV1;
use crate::NumericProfileDefinitionV1;
use crate::NumericProfileV1;
use crate::RegistryDefinitionV1;
use crate::RegistryKindV1;
use crate::SignalUnitV1;
use crate::validate_id;

fn fixture() -> (ContractRegistryV1, NumericSignalV1, NumericSignalSchemaV1) {
    let normalization = RegistryDefinitionV1::new(
        RegistryKindV1::Normalization,
        validate_id("normalization:identity", IdProfileV1::Normalization)
            .expect("normalization id"),
        /*version*/ 1,
        "scale=identity;clamp=none",
    )
    .expect("normalization");
    let normalization_digest = normalization.digest();
    let registry = ContractRegistryV1::new_with_numeric_profiles(
        vec![normalization],
        vec![
            NumericProfileDefinitionV1::canonical(NumericProfileV1::HnmfPpmTowardZero)
                .expect("source profile"),
            NumericProfileDefinitionV1::canonical(NumericProfileV1::SignedQ24NearestTiesEven)
                .expect("target profile"),
        ],
    )
    .expect("registry");
    let source = NumericSignalV1 {
        schema: NumericSignalSchemaV1 {
            profile: NumericProfileV1::HnmfPpmTowardZero,
            unit: SignalUnitV1::Utility,
            shape: vec![2],
            minimum_raw: -1_000_000,
            maximum_raw: 1_000_000,
            normalization_digest,
        },
        values: vec![250_000, -250_000],
    };
    let target = NumericSignalSchemaV1 {
        profile: NumericProfileV1::SignedQ24NearestTiesEven,
        minimum_raw: -(1_i64 << 24),
        maximum_raw: 1_i64 << 24,
        ..source.schema.clone()
    };
    (registry, source, target)
}

#[test]
fn v2_binds_generation_and_every_definition_digest() {
    let (registry, source, target) = fixture();
    let generation = Generation::new(/*value*/ 7).expect("generation");
    let (_, receipt) = rescale_signal_registered_v2(&source, &target, &registry, generation)
        .expect("registered conversion");
    assert_eq!(receipt.registry_snapshot().generation(), generation);
    assert!(!receipt.source_profile_definition_digest().is_zero());
    assert!(!receipt.target_profile_definition_digest().is_zero());
    assert!(!receipt.normalization_definition_digest().is_zero());
    assert!(!receipt.conversion_receipt_digest().is_zero());
    assert_eq!(receipt.authority(), NonAuthorizingPosture::DENY_ALL);
    receipt
        .verify(&source, &target, &registry)
        .expect("verified");

    let (_, later) = rescale_signal_registered_v2(
        &source,
        &target,
        &registry,
        Generation::new(/*value*/ 8).expect("generation"),
    )
    .expect("later generation");
    assert_ne!(receipt.admission_digest(), later.admission_digest());
}

#[test]
fn v2_verifier_rejects_tampered_receipt() {
    let (registry, source, target) = fixture();
    let (_, mut receipt) = rescale_signal_registered_v2(
        &source,
        &target,
        &registry,
        Generation::new(/*value*/ 1).expect("generation"),
    )
    .expect("registered conversion");
    receipt.admission_digest = Digest32::of_bytes(b"tampered");
    assert_eq!(
        receipt.verify(&source, &target, &registry),
        Err(NumericRegistryV2Error::ReceiptMismatch)
    );
}

#[test]
fn v2_owner_pinned_snapshot_rejects_generation_and_digest_rollback() {
    let (registry, source, target) = fixture();
    let generation = Generation::new(/*value*/ 7).expect("generation");
    let (_, receipt) = rescale_signal_registered_v2(&source, &target, &registry, generation)
        .expect("registered conversion");
    let current = receipt.registry_snapshot();
    receipt
        .verify_for_snapshot(&source, &target, &registry, current)
        .expect("current snapshot");

    let later = RegistrySnapshotIdentityV1::from_registry(
        Generation::new(/*value*/ 8).expect("generation"),
        &registry,
    )
    .expect("later snapshot");
    assert_eq!(
        receipt.verify_for_snapshot(&source, &target, &registry, later),
        Err(NumericRegistryV2Error::ReceiptMismatch)
    );

    let wrong_digest =
        RegistrySnapshotIdentityV1::new(generation, Digest32::of_bytes(b"different-registry"))
            .expect("snapshot");
    assert_eq!(
        receipt.verify_for_snapshot(&source, &target, &registry, wrong_digest),
        Err(NumericRegistryV2Error::ReceiptMismatch)
    );
}

#[test]
fn optimized_v2_matches_the_previous_v1_intermediate_path() {
    let (registry, mut source, target) = fixture();
    for raw in [-1_000_000, -500_001, -1, 0, 1, 500_001, 1_000_000] {
        source.values = vec![raw, -raw];
        let (old_output, old) =
            rescale_signal_registered_receipt_v1(&source, &target, &registry).expect("old path");
        for generation in [1, 7, 8] {
            let generation = Generation::new(generation).expect("generation");
            let (output, receipt) =
                rescale_signal_registered_v2(&source, &target, &registry, generation)
                    .expect("new path");
            let snapshot =
                RegistrySnapshotIdentityV1::from_registry(generation, &registry).expect("snapshot");
            let conversion_digest =
                conversion_receipt_digest(&old.conversion).expect("conversion digest");
            let source_definition = registry
                .require_numeric_profile(source.schema.profile)
                .expect("source definition")
                .digest();
            let target_definition = registry
                .require_numeric_profile(target.profile)
                .expect("target definition")
                .digest();
            let expected = RegisteredNumericConversionReceiptV2 {
                conversion: old.conversion.clone(),
                registry_snapshot: snapshot,
                source_profile_definition_digest: source_definition,
                target_profile_definition_digest: target_definition,
                normalization_definition_digest: source.schema.normalization_digest,
                conversion_receipt_digest: conversion_digest,
                admission_digest: admission_digest_v2(
                    snapshot,
                    source_definition,
                    target_definition,
                    source.schema.normalization_digest,
                    conversion_digest,
                )
                .expect("prior V2 digest"),
                authority: NonAuthorizingPosture::DENY_ALL,
            };
            assert_eq!((output, receipt), (old_output.clone(), expected));
        }
    }
}
