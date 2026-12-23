//! Cancellation seam for protected Current observation.
//!
//! The live owner/read-only checks and public observation remain in
//! production_owner_publication.rs and retain the complete qualified contract.

#[cfg(test)]
use std::sync::Arc;

#[cfg(test)]
tokio::task_local! {
    pub(super) static PROTECTED_READ_SETTLEMENT_PAUSE:
        (Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>);
}

#[cfg(test)]
pub(super) async fn pause_observation_settlement() {
    if let Ok((arrived, release)) = PROTECTED_READ_SETTLEMENT_PAUSE.try_with(Clone::clone) {
        arrived.notify_one();
        release.notified().await;
    }
}
