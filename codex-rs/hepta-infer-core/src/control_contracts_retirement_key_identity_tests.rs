use super::*;
use ed25519_dalek::SigningKey;

fn key(id: &str, signer: &str, role: TrustRole, material: [u8; 32]) -> TrustKey {
    TrustKey {
        key_id: id.into(),
        signer_id: signer.into(),
        role,
        verifying_key: material,
        not_before_authority_epoch: 1,
        not_after_authority_epoch: 9,
        revoked_at_authority_epoch: None,
    }
}

#[test]
fn retirement_operator_key_material_cannot_be_aliased() {
    let first = SigningKey::from_bytes(&[31; 32]).verifying_key().to_bytes();
    let second = SigningKey::from_bytes(&[32; 32]).verifying_key().to_bytes();
    let aliased = vec![
        key(
            "operator-key-a",
            "operator-a",
            TrustRole::RetirementOperator,
            first,
        ),
        key(
            "operator-key-b",
            "operator-b",
            TrustRole::RetirementOperator,
            first,
        ),
    ];
    assert!(matches!(
        ControlTrustStore::new(aliased),
        Err(ContractError::InvalidTrust)
    ));
    let distinct = vec![
        key(
            "operator-key-a",
            "operator-a",
            TrustRole::RetirementOperator,
            first,
        ),
        key(
            "operator-key-b",
            "operator-b",
            TrustRole::RetirementOperator,
            second,
        ),
    ];
    assert!(ControlTrustStore::new(distinct).is_ok());
    // Preserve the existing role-separated binding policy outside retirement.
    let separate_roles = vec![
        key(
            "manifest-key",
            "manifest-authority",
            TrustRole::ManifestAuthority,
            first,
        ),
        key(
            "quota-key",
            "quota-authority",
            TrustRole::QuotaAuthority,
            first,
        ),
    ];
    assert!(ControlTrustStore::new(separate_roles).is_ok());
}
