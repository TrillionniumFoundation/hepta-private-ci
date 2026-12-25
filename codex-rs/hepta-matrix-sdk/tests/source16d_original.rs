//! Original Source16d Matrix SDK integration tests.

#[path = "source16d_v1/durable_transport.rs"]
mod durable_transport;

#[path = "source16d_v1/event_context_migration.rs"]
mod event_context_migration;

#[path = "source16d_v1/store_version_migration.rs"]
mod store_version_migration;
