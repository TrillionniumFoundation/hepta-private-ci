//! Optional import owner. Build with public-api to use the exported server interface.
#[cfg(feature = "public-api")]
use codex_app_server as api;
#[cfg(not(feature = "public-api"))]
#[path = "../app-server/src/external_agent_migration/session_observation.rs"]
mod api;
pub mod owner;
