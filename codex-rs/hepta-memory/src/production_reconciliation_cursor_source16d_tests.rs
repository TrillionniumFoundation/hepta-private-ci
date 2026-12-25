use super::*;
use std::sync::Barrier;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;

fn scope(destination: &str, owner: &Arc<DurableWriterLock>) -> Scope {
    Scope {
        writer: Arc::downgrade(owner),
        destination: destination.to_string(),
        cycle: None,
    }
}

fn identity_fixture() -> std::io::Result<Arc<DurableWriterLock>> {
    // A unique Arc namespace for scheduling tests, not an acquired writer
    // fence or authority proof. Real reopen coverage lives with the owner.
    Ok(Arc::new(DurableWriterLock {
        _file: tempfile::tempfile()?,
        _path: std::path::PathBuf::from("identity-only-fixture"),
        hos2_uses: super::super::Hos2OwnerGate::default(),
        reauthorization_cursor: ReconciliationCursor::default(),
    }))
}

#[test]
fn concurrent_same_snapshot_has_one_reservation_and_one_bounded_loser() -> TestResult<()> {
    let cursor = Arc::new(ReconciliationCursor::default());
    let snapshot = cursor.snapshot()?;
    let owner = identity_fixture()?;
    let barrier = Arc::new(Barrier::new(/*n*/ 2));
    // Eagerly spawn both participants before joining either one. A lazy
    // spawn-and-join iterator would deadlock the first barrier waiter.
    let handles: [std::thread::JoinHandle<Result<Option<String>, ProductionWriterError>>; 2] =
        std::array::from_fn(|_| {
            let cursor = Arc::clone(&cursor);
            let snapshot = Arc::clone(&snapshot);
            let owner = Arc::clone(&owner);
            let barrier = Arc::clone(&barrier);
            std::thread::spawn(move || {
                barrier.wait();
                cursor.publish(
                    &snapshot,
                    scope("destination", &owner),
                    Some("operation".to_string()),
                )
            })
        });
    let [first, second] = handles;
    let outcomes = [
        first
            .join()
            .map_err(|_| std::io::Error::other("first reservation panicked"))??,
        second
            .join()
            .map_err(|_| std::io::Error::other("second reservation panicked"))??,
    ];
    assert_eq!(outcomes.iter().filter(|item| item.is_some()).count(), 1);
    assert_eq!(outcomes.iter().filter(|item| item.is_none()).count(), 1);
    let current = cursor.snapshot()?;
    assert!(!Arc::ptr_eq(&snapshot, &current));
    assert_eq!(
        cursor.publish(
            &current,
            scope("destination", &owner),
            Some("next".to_string())
        )?,
        Some("next".to_string())
    );
    Ok(())
}

#[test]
fn stale_owner_and_destination_cannot_overwrite_empty_or_wrapped_version() -> TestResult<()> {
    let cursor = ReconciliationCursor::default();
    let first_owner = identity_fixture()?;
    let next_owner = identity_fixture()?;
    let initial = cursor.snapshot()?;
    cursor.publish(
        &initial,
        scope("first", &first_owner),
        Some("first-op".to_string()),
    )?;
    let stale = cursor.snapshot()?;
    // Empty discovery still publishes the new scope/version.
    assert_eq!(
        cursor.publish(&stale, scope("next", &next_owner), None)?,
        None
    );
    assert_eq!(
        cursor.publish(
            &stale,
            scope("first", &first_owner),
            Some("stale-op".to_string())
        )?,
        None
    );
    let current = cursor.snapshot()?;
    let current_scope = current
        .as_ref()
        .as_ref()
        .ok_or_else(|| std::io::Error::other("scope retained"))?;
    assert_eq!(current_scope.destination, "next");
    assert!(current_scope.writer.ptr_eq(&Arc::downgrade(&next_owner)));
    // Repeating equal state values is still a new version, not pointer ABA.
    cursor.publish(&current, scope("next", &next_owner), None)?;
    assert_eq!(
        cursor.publish(
            &current,
            scope("next", &next_owner),
            Some("old-cycle".to_string())
        )?,
        None
    );
    Ok(())
}

#[test]
fn poisoned_cursor_rejects_snapshot_and_publication() -> TestResult<()> {
    let cursor = Arc::new(ReconciliationCursor::default());
    let snapshot = cursor.snapshot()?;
    let poison = Arc::clone(&cursor);
    assert!(
        std::thread::spawn(move || -> std::io::Result<()> {
            let _guard = poison
                .scope
                .lock()
                .map_err(|_| std::io::Error::other("fixture lock"))?;
            panic!("controlled cursor poison");
        })
        .join()
        .is_err()
    );
    assert!(cursor.snapshot().is_err());
    assert!(
        cursor
            .publish(
                &snapshot,
                scope("destination", &identity_fixture()?),
                Some("operation".to_string())
            )
            .is_err()
    );
    Ok(())
}
