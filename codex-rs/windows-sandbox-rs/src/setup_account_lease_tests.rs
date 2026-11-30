use crate::account_lease::AccountLease;
use anyhow::Context;
use anyhow::Result;
use std::sync::Arc;
use std::sync::mpsc;
use std::time::Duration;

#[test]
fn recovery_does_not_join_a_leader_waiting_for_its_account_lease() -> Result<()> {
    let unique = tempfile::TempDir::new()?;
    let key = unique.path().display().to_string();
    let lease = AccountLease::acquire()?;
    let (entered_tx, entered_rx) = mpsc::channel();
    let leader_key = key.clone();
    let leader = std::thread::spawn(move || {
        super::run_setup_singleflight(leader_key, || {
            entered_tx.send(()).context("leader entered")?;
            let _lease = AccountLease::acquire()?;
            Ok(())
        })
    });
    entered_rx.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
    let flight = Arc::clone(
        super::SETUP_FLIGHTS
            .get()
            .context("flights")?
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(&key)
            .context("pending leader")?,
    );
    let (done_tx, done_rx) = mpsc::channel();
    // A regression must fail without leaving this owned fixture deadlocked.
    // The watchdog touches only its own flight, and is inert on the good path.
    let watchdog = std::thread::spawn(move || {
        if done_rx
            .recv_timeout(Duration::from_secs(/*secs*/ 5))
            .is_err()
        {
            flight.complete(Err(super::SharedSetupError::from_error(&anyhow::anyhow!(
                "recovery joined a blocked leader"
            ))));
        }
    });
    let mut recovery_ran = false;
    let recovered = super::run_setup_singleflight(key, || {
        let _nested = AccountLease::acquire()?;
        recovery_ran = true;
        Ok(())
    });
    let _ = done_tx.send(());
    drop(lease);
    watchdog
        .join()
        .map_err(|_| anyhow::anyhow!("watchdog panicked"))?;
    leader
        .join()
        .map_err(|_| anyhow::anyhow!("leader panicked"))??;
    recovered?;
    assert!(recovery_ran);
    assert!(!AccountLease::held_by_current_thread());
    Ok(())
}
