//! Explicit privileged fixture: actual root owner, ordinary runner client.
//! Only this helper's newly created root is ever modified by its root process.

include!("dev_memory_owner_fixture.rs");
include!("dev_memory_owner_fixture_controls.rs");
