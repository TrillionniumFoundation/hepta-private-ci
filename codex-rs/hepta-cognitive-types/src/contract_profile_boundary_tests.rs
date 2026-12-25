use crate::contract as current;
use crate::source16d_contract as source16d;

#[test]
fn current_and_source16d_diagnostic_wires_are_explicit_and_not_interchangeable()
-> Result<(), Box<dyn std::error::Error>> {
    let current = current::ContractViolationV1::new(
        current::ContractErrorCodeV1::ContractMismatch,
        "owner",
        "wrong owner",
    );
    let source = source16d::ContractViolationV1::new(
        source16d::ContractErrorCodeV1::ContractMismatch,
        "owner",
        "wrong owner",
    )?;
    let current_wire = serde_json::to_value(&current)?;
    let source_wire = serde_json::to_value(&source)?;
    assert_eq!(current_wire["message"], "wrong owner");
    assert!(current_wire.get("detail").is_none());
    assert_eq!(source_wire["detail"], "wrong owner");
    assert!(source_wire.get("message").is_none());
    assert_eq!(
        serde_json::from_value::<current::ContractViolationV1>(current_wire.clone())?,
        current
    );
    assert_eq!(
        serde_json::from_value::<source16d::ContractViolationV1>(source_wire.clone())?,
        source
    );
    assert!(serde_json::from_value::<current::ContractViolationV1>(source_wire).is_err());
    assert!(serde_json::from_value::<source16d::ContractViolationV1>(current_wire).is_err());
    assert!(
        source16d::ContractViolationV1::new(
            source16d::ContractErrorCodeV1::ContractMismatch,
            "",
            "wrong owner",
        )
        .is_err()
    );
    Ok(())
}

#[derive(Debug, Eq, PartialEq)]
struct CurrentValue(bool);

impl current::ValidateContractV1 for CurrentValue {
    type Error = &'static str;

    fn validate_contract_v1(&self) -> Result<(), Self::Error> {
        if self.0 {
            Ok(())
        } else {
            Err("current validation rejected")
        }
    }
}

#[derive(Debug, Eq, PartialEq)]
struct SourceValue(bool);

impl source16d::ValidateContractV1 for SourceValue {
    fn validate_contract_v1(&self) -> Result<(), source16d::ContractViolationV1> {
        if self.0 {
            Ok(())
        } else {
            Err(source16d::ContractViolationV1::new(
                source16d::ContractErrorCodeV1::InvalidValue,
                "value",
                "source validation rejected",
            )?)
        }
    }
}

#[test]
fn both_explicit_validated_constructors_retain_their_original_rejection_contract()
-> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(
        current::Validated::new(CurrentValue(false)),
        Err("current validation rejected")
    );
    let expected = source16d::ContractViolationV1::new(
        source16d::ContractErrorCodeV1::InvalidValue,
        "value",
        "source validation rejected",
    )?;
    assert_eq!(source16d::Validated::new(SourceValue(false)), Err(expected));
    let current = current::Validated::new(CurrentValue(true))?;
    let source = source16d::Validated::new(SourceValue(true))?;
    assert_eq!(current.as_inner(), &CurrentValue(true));
    assert_eq!(source.as_inner(), &SourceValue(true));
    Ok(())
}
