//! Restart expiry recovery for the original persisted-time owner profile.

use super::RECOVERY_BATCH;
use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;
use crate::owner::AuthorityWriterLease;

pub(super) async fn recover_legacy_expired_reservations(
    store: &AuthBusAuthorityStore,
    lease: &AuthorityWriterLease,
) -> Result<(), AuthBusAuthorityError> {
    let Some(time) = store.last_trusted_time().await? else {
        return Ok(());
    };
    loop {
        lease.assert_current()?;
        let sweep = store
            .sweep_expired_reservations(time.clone(), RECOVERY_BATCH)
            .await?;
        if !sweep.remaining {
            return Ok(());
        }
        if sweep.examined == 0 {
            return Err(AuthBusAuthorityError::CorruptState(
                "restart reservation sweep did not make progress",
            ));
        }
    }
}
