//! Optional ownership observations at SQLite's physical open/close boundary.

use std::ffi::CStr;
use std::fmt::Debug;

use crate::error::Error;

/// Admit an actual SQLite open before `sqlite3_open_v2` can acquire a handle.
///
/// Implementations may refuse a new connection while transferring ownership to
/// another provider. Every accepted open returns its own obligation; a pool's
/// size, closed flag, or reference count is not a physical close observation.
/// The filename is the actual `sqlite3_open_v2` argument, including SQLite URI
/// parameters. Admission must bind that identity: cloned connect options can
/// otherwise select a different database. Callbacks must be bounded and nonblocking.
pub trait SqliteConnectionObserver: Debug + Send + Sync + 'static {
    fn opening(&self, filename: &CStr) -> Result<Box<dyn SqliteConnectionObligation>, Error>;
}

/// Retain ownership until this particular physical open has been discharged.
///
/// The driver acknowledges only after `sqlite3_close` returns `SQLITE_OK`, or
/// when `sqlite3_open_v2` returned no handle at all. If physical close fails,
/// the driver retains the obligation until process exit rather than invoking
/// its destructor while the SQLite handle may still exist. A callback must
/// only release the particular obligation it was given, and must not panic.
/// It runs on whichever thread releases the final connection-state reference;
/// the worker shutdown acknowledgement alone does not identify that thread.
pub trait SqliteConnectionObligation: Debug + Send + 'static {
    fn acknowledge_closed(self: Box<Self>);
}

#[cfg(test)]
#[path = "lifecycle_tests.rs"]
mod tests;
