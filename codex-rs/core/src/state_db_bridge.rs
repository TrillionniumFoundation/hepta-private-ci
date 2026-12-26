use codex_rollout::state_db as rollout_state_db;
pub use codex_rollout::state_db::StateDbHandle;

use crate::config::Config;

pub async fn init_state_db(config: &Config) -> Option<StateDbHandle> {
    rollout_state_db::init(config).await
}

/// Initialize local state and retain its frozen SQLite identity in this config.
///
/// The existing immutable entry point remains available for callers that do not
/// publish this configuration together with the returned runtime.
pub async fn init_state_db_bound(config: &mut Config) -> Option<StateDbHandle> {
    rollout_state_db::init_bound(config).await
}

#[cfg(all(test, unix))]
#[path = "state_db_bridge_tests.rs"]
mod tests;
