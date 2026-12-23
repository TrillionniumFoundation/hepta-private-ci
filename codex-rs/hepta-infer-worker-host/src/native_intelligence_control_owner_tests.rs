//! Real journal ownership around executor cancellation and the original cutoff.

use std::future::pending;
use std::panic::AssertUnwindSafe;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use pretty_assertions::assert_eq;
use tokio::sync::oneshot;

use super::ControlOwner;
use super::ControlOwnerError;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

const CAPACITY: usize = 8;
const MAXIMUM_IN_FLIGHT: usize = 2;
const MAXIMUM_OBSERVATION_BYTES: usize = 1024 * 1024;
const CHECKOUT_BUDGET: Duration = Duration::from_secs(/*secs*/ 5);
const WAITER_BUDGET: Duration = Duration::from_millis(/*millis*/ 40);

fn request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.to_owned(),
        principal_id: "original-control-owner".to_owned(),
        worker_generation: 1,
        model: "journal-only-fixture".to_owned(),
        payload_digest: "a".repeat(/*n*/ 64),
    }
}

#[tokio::test]
async fn executor_abort_returns_the_original_locked_journal_and_reservations() -> TestResult {
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("control.journal");
    let owner = Arc::new(ControlOwner::new(DurableInferenceControl::open(
        &path, CAPACITY,
    )?));
    let deadline = Instant::now() + CHECKOUT_BUDGET;
    let (entered, waiting) = oneshot::channel();
    let task_owner = Arc::clone(&owner);
    let executor = tokio::spawn(async move {
        let mut lease = task_owner.checkout_until(deadline).await?;
        let reserved = lease
            .journal_mut()?
            .reserve_native(request("first"), MAXIMUM_IN_FLIGHT)?;
        entered
            .send(reserved)
            .map_err(|_| std::io::Error::other("journal fixture receiver stopped"))?;
        // No provider or background physical effect is started by this fixture.
        pending::<TestResult>().await
    });
    let entered_result =
        tokio::time::timeout_at(tokio::time::Instant::from_std(deadline), waiting).await;
    let locked_while_running = matches!(
        DurableInferenceControl::open(&path, CAPACITY),
        Err(ControlError::WriterUnavailable)
    );
    // Join the aborted executor before propagating any fixture failure.
    executor.abort();
    let stopped = executor.await;
    let first = entered_result??;
    assert!(locked_while_running);
    assert!(matches!(stopped, Err(error) if error.is_cancelled()));
    assert!(matches!(
        DurableInferenceControl::open(&path, CAPACITY),
        Err(ControlError::WriterUnavailable)
    ));

    let next_deadline = Instant::now() + CHECKOUT_BUDGET;
    let second = {
        let mut lease = owner.checkout_until(next_deadline).await?;
        assert_eq!(lease.journal_mut()?.native_record("first"), Some(&first));
        assert_eq!(
            lease
                .journal_mut()?
                .reserve_native(request("first"), MAXIMUM_IN_FLIGHT)?,
            first
        );
        let second = lease
            .journal_mut()?
            .reserve_native(request("second"), MAXIMUM_IN_FLIGHT)?;
        assert_eq!(second.state, NativeReservationState::Reserved);
        second
    };
    assert!(matches!(
        DurableInferenceControl::open(&path, CAPACITY),
        Err(ControlError::WriterUnavailable)
    ));
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, CAPACITY)?;
    assert_eq!(reopened.native_record("first"), Some(&first));
    assert_eq!(reopened.native_record("second"), Some(&second));
    Ok(())
}

#[tokio::test]
async fn timed_out_waiter_keeps_the_journal_and_poisoned_return_stays_fenced() -> TestResult {
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("control.journal");
    let owner = ControlOwner::new(DurableInferenceControl::open(&path, CAPACITY)?);
    let held_deadline = Instant::now() + CHECKOUT_BUDGET;
    let mut held = owner.checkout_until(held_deadline).await?;
    let first = held
        .journal_mut()?
        .reserve_native(request("first"), MAXIMUM_IN_FLIGHT)?;
    let before_wait = held
        .journal_mut()?
        .qualification_file_bytes(/*max_bytes*/ MAXIMUM_OBSERVATION_BYTES)?;
    let expired_deadline = Instant::now() + WAITER_BUDGET;
    assert!(matches!(
        owner.checkout_until(expired_deadline).await,
        Err(ControlOwnerError::DeadlineExceeded)
    ));
    assert!(Instant::now() >= expired_deadline);
    assert_eq!(held.journal_mut()?.native_record("first"), Some(&first));
    assert_eq!(
        held.journal_mut()?
            .qualification_file_bytes(/*max_bytes*/ MAXIMUM_OBSERVATION_BYTES)?,
        before_wait
    );
    drop(held);
    // A free permit cannot revive the same already-expired request.
    assert!(matches!(
        owner.checkout_until(expired_deadline).await,
        Err(ControlOwnerError::DeadlineExceeded)
    ));
    {
        // Observe the returned original writer without checking it out or reopening its path.
        let mut slot = owner
            .journal
            .lock()
            .map_err(|_| ControlOwnerError::Poisoned)?;
        let journal = slot.as_mut().ok_or(ControlOwnerError::Unavailable)?;
        assert_eq!(
            journal.qualification_file_bytes(/*max_bytes*/ MAXIMUM_OBSERVATION_BYTES)?,
            before_wait
        );
    }
    assert!(matches!(
        DurableInferenceControl::open(&path, CAPACITY),
        Err(ControlError::WriterUnavailable)
    ));

    let next_deadline = Instant::now() + CHECKOUT_BUDGET;
    let mut next = owner.checkout_until(next_deadline).await?;
    assert_eq!(
        next.journal_mut()?
            .reserve_native(request("first"), MAXIMUM_IN_FLIGHT)?,
        first
    );
    let second = next
        .journal_mut()?
        .reserve_native(request("second"), MAXIMUM_IN_FLIGHT)?;
    assert_eq!(second.state, NativeReservationState::Reserved);

    // Poison only the empty storage slot while this lease owns the real writer.
    assert!(!owner.journal.is_poisoned());
    let injected = std::panic::catch_unwind(AssertUnwindSafe(|| {
        let Ok(_slot) = owner.journal.lock() else {
            panic!("fixture slot was already poisoned");
        };
        panic!("fixture poison while the original journal is checked out");
    }));
    assert!(injected.is_err());
    drop(next);
    assert!(owner.journal.is_poisoned());
    let rejected_deadline = Instant::now() + CHECKOUT_BUDGET;
    assert!(matches!(
        owner.checkout_until(rejected_deadline).await,
        Err(ControlOwnerError::Poisoned)
    ));
    assert!(matches!(
        DurableInferenceControl::open(&path, CAPACITY),
        Err(ControlError::WriterUnavailable)
    ));
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, CAPACITY)?;
    assert_eq!(reopened.native_record("first"), Some(&first));
    assert_eq!(reopened.native_record("second"), Some(&second));
    Ok(())
}
