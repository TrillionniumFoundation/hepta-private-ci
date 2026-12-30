use std::error::Error;

use pretty_assertions::assert_eq;

use super::Fixture;
use super::PlannerStoreError;
use super::TestFault;
use super::decision;
use super::digest;

#[test]
fn complete_operation_survives_lost_ack_and_retries_without_appending() -> Result<(), Box<dyn Error>>
{
    let fixture = Fixture::new()?;
    let (envelope, receipt) = decision(b"atomic-operation")?;
    let operation = digest(b"atomic-operation-id");
    let selection = Some(digest(b"atomic-selection-id"));
    let mut store = fixture.open()?;
    store.fault = Some(TestFault::AfterAnchor);
    assert!(matches!(
        store.commit_plan_operation(operation, &envelope, &receipt, selection),
        Err(PlannerStoreError::InjectedFailure)
    ));
    assert!(matches!(
        store.operation_result_digest(operation),
        Err(PlannerStoreError::Poisoned)
    ));
    drop(store);

    let mut reopened = fixture.open()?;
    assert_eq!(reopened.records().len(), 3);
    assert_eq!(
        reopened.operation_result_digest(operation)?,
        Some(receipt.receipt_digest())
    );
    assert_eq!(
        reopened.selected_plan_digest()?,
        Some(receipt.receipt_digest())
    );
    reopened.commit_plan_operation(operation, &envelope, &receipt, selection)?;
    assert_eq!(reopened.records().len(), 3);
    let (different, different_receipt) = decision(b"different-operation")?;
    assert!(
        reopened
            .commit_plan_operation(operation, &different, &different_receipt, selection)
            .is_err()
    );
    assert_eq!(reopened.records().len(), 3);
    Ok(())
}

#[test]
fn unanchored_operation_cannot_partially_replace_the_committed_selection()
-> Result<(), Box<dyn Error>> {
    let fixture = Fixture::new()?;
    let (old_body, old_receipt) = decision(b"old-operation")?;
    let (new_body, new_receipt) = decision(b"new-operation")?;
    let old_operation = digest(b"old-operation-id");
    let new_operation = digest(b"new-operation-id");
    let new_selection = Some(digest(b"new-selection"));
    let mut store = fixture.open()?;
    store.commit_plan_operation(
        old_operation,
        &old_body,
        &old_receipt,
        Some(digest(b"old-selection")),
    )?;
    store.fault = Some(TestFault::AfterFileSync);
    assert!(matches!(
        store.commit_plan_operation(new_operation, &new_body, &new_receipt, new_selection),
        Err(PlannerStoreError::InjectedFailure)
    ));
    drop(store);

    let mut reopened = fixture.open()?;
    assert_eq!(reopened.records().len(), 3);
    assert_eq!(
        reopened.selected_plan_digest()?,
        Some(old_receipt.receipt_digest())
    );
    assert_eq!(reopened.operation_result_digest(new_operation)?, None);
    reopened.commit_plan_operation(new_operation, &new_body, &new_receipt, new_selection)?;
    assert_eq!(reopened.records().len(), 6);
    assert_eq!(
        reopened.selected_plan_digest()?,
        Some(new_receipt.receipt_digest())
    );
    drop(reopened);
    assert_eq!(
        fixture.open()?.operation_result_digest(new_operation)?,
        Some(new_receipt.receipt_digest())
    );
    Ok(())
}
