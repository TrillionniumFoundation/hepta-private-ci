use super::*;

const PROFILES: [IdProfileV1; 8] = [
    IdProfileV1::Stable,
    IdProfileV1::Module,
    IdProfileV1::Namespaced,
    IdProfileV1::Execution,
    IdProfileV1::Schema,
    IdProfileV1::Normalization,
    IdProfileV1::Receipt,
    IdProfileV1::Artifact,
];

#[test]
fn public_constructors_preserve_each_profile_and_owned_value() -> Result<(), IdentityError> {
    for (profile, raw) in [
        (IdProfileV1::Stable, ".A::"),
        (IdProfileV1::Module, "a0.b-c_d"),
        (IdProfileV1::Namespaced, "module.name:a..b"),
        (IdProfileV1::Execution, "execution:a..b"),
        (IdProfileV1::Schema, "schema:a..b"),
        (IdProfileV1::Normalization, "normalization:a..b"),
        (IdProfileV1::Receipt, "receipt:a..b"),
        (IdProfileV1::Artifact, "artifact:a..b"),
    ] {
        assert_eq!(validate_id(raw, profile)?.as_str(), raw);
        assert_eq!(StableId::with_profile(raw, profile)?.as_str(), raw);
    }
    assert_eq!(StableId::new(".A::")?.as_str(), ".A::");
    Ok(())
}

#[test]
fn public_bound_errors_precede_grammar_and_keep_the_original_length() {
    let oversized = format!("\0{}", "a".repeat(/*n*/ 128));
    let split_scalar = format!("{}é", "a".repeat(/*n*/ 127));
    let larger_than_native_buffer_limit = "a".repeat(/*n*/ 1_048_577);
    for profile in PROFILES {
        assert_eq!(
            validate_id("", profile),
            Err(IdentityError::Bounded(BoundedValueError::Empty))
        );
        assert_eq!(
            validate_id("\0A::", profile),
            Err(IdentityError::Bounded(BoundedValueError::Nul))
        );
        for raw in [
            oversized.as_str(),
            split_scalar.as_str(),
            larger_than_native_buffer_limit.as_str(),
        ] {
            assert_eq!(
                validate_id(raw, profile),
                Err(IdentityError::Bounded(BoundedValueError::TooLarge {
                    actual: raw.len(),
                    maximum: 128,
                }))
            );
        }
    }
}

#[test]
fn namespace_and_prefixed_errors_retain_their_order() -> Result<(), IdentityError> {
    assert_eq!(
        validate_id(".A", IdProfileV1::Module),
        Err(IdentityError::InvalidCharacter)
    );
    assert_eq!(
        validate_id("A::x", IdProfileV1::Namespaced),
        Err(IdentityError::NonCanonical)
    );
    assert_eq!(
        validate_id("A:x", IdProfileV1::Namespaced),
        Err(IdentityError::InvalidCharacter)
    );
    assert_eq!(
        validate_id("schema:A", IdProfileV1::Schema),
        Err(IdentityError::NonCanonical)
    );
    let namespace = IdNamespaceV1::new("module.name")?;
    assert_eq!(namespace.qualify("a..b")?.as_str(), "module.name:a..b");
    assert_eq!(
        namespace.qualify(&format!("{}:", "a".repeat(/*n*/ 129))),
        Err(IdentityError::NonCanonical)
    );
    assert_eq!(namespace.qualify("A"), Err(IdentityError::NonCanonical));
    Ok(())
}
