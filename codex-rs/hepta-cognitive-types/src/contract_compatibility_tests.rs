use crate::contract::ContractErrorCodeV1;
use crate::contract::ContractViolationV1;
use crate::contract::ValidateContractV1;
use crate::contract::Validated;

#[test]
fn legacy_contract_violation_keeps_its_existing_wire_fields() {
    let violation = ContractViolationV1::new(
        ContractErrorCodeV1::DigestMismatch,
        "legacy.field",
        "legacy diagnostic",
    );
    assert_eq!(
        serde_json::to_value(&violation).expect("legacy diagnostic serialization"),
        serde_json::json!({
            "code": "digest_mismatch",
            "fieldPath": "legacy.field",
            "message": "legacy diagnostic",
        })
    );
}

#[test]
fn validated_preserves_application_owned_error_types() {
    #[derive(Debug, Eq, PartialEq)]
    enum ApplicationError {
        Rejected,
    }

    struct ApplicationValue(bool);

    impl ValidateContractV1 for ApplicationValue {
        type Error = ApplicationError;

        fn validate_contract_v1(&self) -> Result<(), Self::Error> {
            if self.0 {
                Ok(())
            } else {
                Err(ApplicationError::Rejected)
            }
        }
    }

    assert_eq!(
        Validated::new(ApplicationValue(false)).err(),
        Some(ApplicationError::Rejected)
    );
    let accepted = Validated::new(ApplicationValue(true)).expect("application validation");
    assert!(accepted.as_inner().0);
}
