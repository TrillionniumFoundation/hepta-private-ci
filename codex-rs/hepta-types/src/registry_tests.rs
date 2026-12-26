use super::*;
use crate::IdProfileV1;
use crate::NumericProfileDefinitionV1;
use crate::NumericProfileV1;
use crate::validate_id;

fn id(value: &str, profile: IdProfileV1) -> StableId {
    validate_id(value, profile).unwrap_or_else(|error| panic!("valid registry id: {error}"))
}

fn definition(kind: RegistryKindV1, name: &str, version: u32, text: &str) -> RegistryDefinitionV1 {
    let profile = match kind {
        RegistryKindV1::Schema => IdProfileV1::Schema,
        RegistryKindV1::Normalization => IdProfileV1::Normalization,
    };
    RegistryDefinitionV1::new(kind, id(name, profile), version, text)
        .unwrap_or_else(|error| panic!("valid definition: {error}"))
}

#[test]
fn immutable_registry_resolves_exact_definition_and_numeric_profile() {
    let normalization = definition(
        RegistryKindV1::Normalization,
        "normalization:unit-range",
        /*version*/ 1,
        "clamp=none;scale=identity;range=-1..1",
    );
    let schema = definition(
        RegistryKindV1::Schema,
        "schema:numeric-signal",
        /*version*/ 1,
        "row-major;i64;rank<=4;elements<=4096",
    );
    let schema_id = schema.id().clone();
    let profile = NumericProfileDefinitionV1::canonical(NumericProfileV1::HnmfPpmTowardZero)
        .unwrap_or_else(|error| panic!("numeric profile fixture: {error}"));
    let normalization_digest = normalization.digest();
    let registry = ContractRegistryV1::new_with_numeric_profiles(
        vec![schema.clone(), normalization.clone()],
        vec![profile.clone()],
    )
    .unwrap_or_else(|error| panic!("registry fixture: {error}"));

    assert_eq!(
        registry.resolve(RegistryKindV1::Schema, &schema_id, /*version*/ 1),
        Some(&schema)
    );
    assert_eq!(
        registry.require_normalization(normalization_digest),
        Ok(&normalization)
    );
    assert_eq!(
        registry.require_numeric_profile(NumericProfileV1::HnmfPpmTowardZero),
        Ok(&profile)
    );
    assert!(
        !registry
            .registry_digest()
            .unwrap_or(Digest32::ZERO)
            .is_zero()
    );
}

#[test]
fn registry_digest_is_insertion_order_independent_and_definition_sensitive() {
    let left = definition(
        RegistryKindV1::Schema,
        "schema:a",
        /*version*/ 1,
        "field=a:u64",
    );
    let right = definition(
        RegistryKindV1::Normalization,
        "normalization:b",
        /*version*/ 1,
        "identity",
    );
    let p1 = NumericProfileDefinitionV1::canonical(NumericProfileV1::HnmfPpmTowardZero)
        .unwrap_or_else(|error| panic!("profile fixture: {error}"));
    let p2 = NumericProfileDefinitionV1::canonical(NumericProfileV1::SignedQ24NearestTiesEven)
        .unwrap_or_else(|error| panic!("profile fixture: {error}"));
    let first = ContractRegistryV1::new_with_numeric_profiles(
        vec![left.clone(), right.clone()],
        vec![p1.clone(), p2.clone()],
    )
    .unwrap_or_else(|error| panic!("first fixture: {error}"));
    let second = ContractRegistryV1::new_with_numeric_profiles(vec![right, left], vec![p2, p1])
        .unwrap_or_else(|error| panic!("second fixture: {error}"));
    assert_eq!(first.registry_digest(), second.registry_digest());

    let expected = first
        .registry_digest()
        .unwrap_or_else(|error| panic!("cached registry digest: {error}"));
    for _ in 0..128 {
        assert_eq!(first.registry_digest(), Ok(expected));
    }

    let changed = definition(
        RegistryKindV1::Schema,
        "schema:a",
        /*version*/ 2,
        "field=a:u64",
    );
    assert_ne!(changed.digest(), first.entries()[0].digest());
}

#[test]
fn exact_identity_lookup_respects_kind_id_and_version_after_canonical_sorting() {
    let schema_v2 = definition(
        RegistryKindV1::Schema,
        "schema:z",
        /*version*/ 2,
        "field=z:u64;v=2",
    );
    let schema_a = definition(
        RegistryKindV1::Schema,
        "schema:a",
        /*version*/ 1,
        "field=a:u64",
    );
    let schema_v1 = definition(
        RegistryKindV1::Schema,
        "schema:z",
        /*version*/ 1,
        "field=z:u64;v=1",
    );
    let normalization = definition(
        RegistryKindV1::Normalization,
        "normalization:z",
        /*version*/ 1,
        "identity",
    );
    let schema_z_id = schema_v1.id().clone();
    let normalization_z_id = normalization.id().clone();
    let registry = ContractRegistryV1::new(vec![
        schema_v2.clone(),
        normalization.clone(),
        schema_a,
        schema_v1.clone(),
    ])
    .unwrap_or_else(|error| panic!("registry fixture: {error}"));

    assert_eq!(
        registry.resolve(RegistryKindV1::Schema, &schema_z_id, /*version*/ 1),
        Some(&schema_v1)
    );
    assert_eq!(
        registry.resolve(RegistryKindV1::Schema, &schema_z_id, /*version*/ 2),
        Some(&schema_v2)
    );
    assert_eq!(
        registry.resolve(
            RegistryKindV1::Normalization,
            &normalization_z_id,
            /*version*/ 1
        ),
        Some(&normalization)
    );
    assert_eq!(
        registry.resolve(
            RegistryKindV1::Normalization,
            &schema_z_id,
            /*version*/ 1
        ),
        None
    );
    assert_eq!(
        registry.resolve(RegistryKindV1::Schema, &schema_z_id, /*version*/ 3),
        None
    );
}

#[test]
fn definition_kind_is_bound_to_identifier_namespace() {
    let wrong = StableId::new("normalization:a")
        .unwrap_or_else(|error| panic!("stable id fixture: {error}"));
    assert_eq!(
        RegistryDefinitionV1::new(RegistryKindV1::Schema, wrong, /*version*/ 1, "x"),
        Err(RegistryError::Identity(IdentityError::NonCanonical))
    );
}

#[test]
fn registry_rejects_duplicate_identity_profile_version_capacity_and_aggregate_bytes() {
    assert_eq!(
        RegistryDefinitionV1::new(
            RegistryKindV1::Schema,
            id("schema:a", IdProfileV1::Schema),
            /*version*/ 0,
            "definition",
        ),
        Err(RegistryError::InvalidVersion)
    );

    let entry = definition(
        RegistryKindV1::Schema,
        "schema:a",
        /*version*/ 1,
        "definition",
    );
    assert_eq!(
        ContractRegistryV1::new(vec![entry.clone(), entry.clone()]),
        Err(RegistryError::DuplicateDefinition)
    );

    let profile = NumericProfileDefinitionV1::canonical(NumericProfileV1::HnmfPpmTowardZero)
        .unwrap_or_else(|error| panic!("profile fixture: {error}"));
    assert_eq!(
        ContractRegistryV1::new_with_numeric_profiles(Vec::new(), vec![profile.clone(), profile]),
        Err(RegistryError::DuplicateNumericProfile)
    );

    assert_eq!(
        ContractRegistryV1::new(vec![entry; MAX_REGISTRY_ENTRIES_V1 + 1]),
        Err(RegistryError::TooManyEntries)
    );

    let chunk = "x".repeat(MAX_REGISTRY_DEFINITION_BYTES_V1);
    let mut definitions = Vec::new();
    for index in 0..=MAX_REGISTRY_AGGREGATE_DEFINITION_BYTES_V1 / MAX_REGISTRY_DEFINITION_BYTES_V1 {
        definitions.push(definition(
            RegistryKindV1::Schema,
            &format!("schema:item-{index}"),
            /*version*/ 1,
            &chunk,
        ));
    }
    assert_eq!(
        ContractRegistryV1::new(definitions),
        Err(RegistryError::TooMuchDefinitionData)
    );
}

#[test]
fn registry_does_not_retain_oversized_caller_capacity() {
    let entry = definition(
        RegistryKindV1::Schema,
        "schema:a",
        /*version*/ 1,
        "field=a:u64",
    );
    let profile = NumericProfileDefinitionV1::canonical(NumericProfileV1::HnmfPpmTowardZero)
        .unwrap_or_else(|error| panic!("profile fixture: {error}"));
    let expected =
        ContractRegistryV1::new_with_numeric_profiles(vec![entry.clone()], vec![profile.clone()])
            .unwrap_or_else(|error| panic!("registry fixture: {error}"));
    let mut entries = Vec::with_capacity(MAX_REGISTRY_ENTRIES_V1 * 16);
    entries.push(entry);
    let mut profiles = Vec::with_capacity(MAX_REGISTRY_ENTRIES_V1 * 16);
    profiles.push(profile);
    let registry = ContractRegistryV1::new_with_numeric_profiles(entries, profiles)
        .unwrap_or_else(|error| panic!("registry fixture: {error}"));

    assert_eq!(registry, expected);
    assert!(registry.entries.capacity() <= MAX_REGISTRY_ENTRIES_V1);
    assert!(registry.numeric_profiles.capacity() <= MAX_REGISTRY_ENTRIES_V1);
    assert!(registry.definition_digest_index.capacity() <= MAX_REGISTRY_ENTRIES_V1);

    let empty = ContractRegistryV1::new_with_numeric_profiles(
        Vec::with_capacity(MAX_REGISTRY_ENTRIES_V1 * 16),
        Vec::with_capacity(MAX_REGISTRY_ENTRIES_V1 * 16),
    )
    .unwrap_or_else(|error| panic!("empty registry fixture: {error}"));
    assert_eq!(
        empty,
        ContractRegistryV1::new(Vec::new())
            .unwrap_or_else(|error| panic!("empty registry fixture: {error}"))
    );
    assert!(empty.entries.capacity() <= MAX_REGISTRY_ENTRIES_V1);
    assert!(empty.numeric_profiles.capacity() <= MAX_REGISTRY_ENTRIES_V1);
}

#[test]
fn registry_reuses_within_bound_caller_allocations() {
    let mut entries = Vec::with_capacity(MAX_REGISTRY_ENTRIES_V1);
    entries.push(definition(
        RegistryKindV1::Schema,
        "schema:a",
        /*version*/ 1,
        "field=a:u64",
    ));
    let entries_pointer = entries.as_ptr();
    let mut profiles = Vec::with_capacity(MAX_REGISTRY_ENTRIES_V1);
    profiles.push(
        NumericProfileDefinitionV1::canonical(NumericProfileV1::HnmfPpmTowardZero)
            .unwrap_or_else(|error| panic!("profile fixture: {error}")),
    );
    let profiles_pointer = profiles.as_ptr();
    let registry = ContractRegistryV1::new_with_numeric_profiles(entries, profiles)
        .unwrap_or_else(|error| panic!("registry fixture: {error}"));

    assert_eq!(registry.entries().as_ptr(), entries_pointer);
    assert_eq!(registry.numeric_profiles().as_ptr(), profiles_pointer);
}
