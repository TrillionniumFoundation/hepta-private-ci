//! Qualify the existing logical owner before its schema is changed.
//!
//! Both public open and historical catalog fixtures use the same strict owner
//! transaction. SQLite pool configuration still precedes this logical fence;
//! this is not a side-effect-free filesystem preflight.

use codex_hepta_contracts::AgentId;

use crate::AutomationError;

pub(super) async fn migrate_owner(
    pool: &sqlx::SqlitePool,
    owner_agent_id: &AgentId,
) -> Result<(), AutomationError> {
    super::migrate_for_owner(pool, owner_agent_id).await
}
