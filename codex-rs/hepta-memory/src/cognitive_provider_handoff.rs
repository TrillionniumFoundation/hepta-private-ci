//! Separate admission and activity locks preserve continuity without flock
//! upgrades. A lost handoff retains both its registry entry and actual locks.

use std::fs::File;
use std::mem::ManuallyDrop;
use std::sync::Arc;

use sqlx::Error;

use super::Factory;
use super::Fence;
use super::Mode;
use super::SqliteProvider;
use super::open_fence;
use super::refused;

struct Hold {
    factory: Arc<Factory>,
    admission: File,
    activity: Option<File>,
    native_owner_entered: bool,
}

/// Default Drop quarantines admission. A completed, unused handoff can release
/// before entering the native owner. After entry, real native cleanup must be
/// acknowledged; dropping a cancelled future is not an ACK.
pub(crate) struct NativeAdmission(ManuallyDrop<Hold>);

impl SqliteProvider {
    pub(crate) fn reserve_native(&self) -> Result<NativeAdmission, Error> {
        let database = &self.0.database;
        let mut state = database.lock()?;
        if state.mode != Mode::Sqlite
            || state
                .providers
                .iter()
                .any(|(id, entry)| *id != self.0.id && (!entry.disabled || entry.live != 0))
        {
            return Err(refused("another live provider prevents native handoff"));
        }
        let admission = open_fence(&database.path, Fence::Admission)?;
        admission
            .try_lock()
            .map_err(|_| refused("another process is changing providers"))?;
        database.identity.revalidate(&database.path)?;
        let entry = state
            .providers
            .get_mut(&self.0.id)
            .ok_or_else(|| refused("handoff factory is not registered"))?;
        if entry.disabled || entry.activity.is_none() {
            return Err(refused("handoff factory is already disabled"));
        }
        entry.disabled = true;
        state.mode = Mode::Retiring(self.0.id);
        Ok(NativeAdmission(ManuallyDrop::new(Hold {
            factory: Arc::clone(&self.0),
            admission,
            activity: None,
            native_owner_entered: false,
        })))
    }
}

impl NativeAdmission {
    /// Permanently end the unused-handoff release path before native loading.
    pub(crate) fn enter_native_owner(&mut self) {
        self.0.native_owner_entered = true;
    }

    /// Call only after all original five close Results and pool completion.
    /// The physical ledger additionally detects detached and historical handles.
    pub(crate) fn admit_after_closes(&mut self) -> Result<(), Error> {
        let database = Arc::clone(&self.0.factory.database);
        let mut state = database.lock()?;
        if state.mode != Mode::Retiring(self.0.factory.id)
            || state
                .providers
                .values()
                .any(|entry| !entry.disabled || entry.live != 0)
        {
            return Err(refused(
                "physical SQLite handles remain after pool retirement",
            ));
        }
        database.identity.revalidate(&database.path)?;
        let entry = state
            .providers
            .get_mut(&self.0.factory.id)
            .ok_or_else(|| refused("retirement registration disappeared"))?;
        // The admission EX lock remains continuous. This closes the old SH
        // descriptor and acquires EX on a distinct descriptor, never upgrading.
        drop(entry.activity.take());
        let activity = open_fence(&database.path, Fence::Activity)?;
        activity
            .try_lock()
            .map_err(|_| refused("another process still has a live SQLite provider"))?;
        self.0.activity = Some(activity);
        state.mode = Mode::Native(self.0.factory.id);
        Ok(())
    }

    /// Native close, destroy and descriptor cleanup must already be confirmed.
    pub(crate) fn acknowledge_closed(self) -> Result<(), Error> {
        self.release()
    }

    /// The completed SQLx handoff was abandoned before any native owner could
    /// load or open it. This is not a synthetic native close acknowledgement.
    pub(crate) fn release_unopened(self) -> Result<(), Error> {
        if self.0.native_owner_entered {
            return Err(refused("native owner already received the handoff"));
        }
        self.release()
    }

    fn release(self) -> Result<(), Error> {
        let database = Arc::clone(&self.0.factory.database);
        let mut state = database.lock()?;
        if state.mode != Mode::Native(self.0.factory.id) {
            return Err(refused("closed provider release has no matching admission"));
        }
        // Keep the process state frozen while releasing both actual locks.
        let Hold {
            factory,
            admission,
            activity,
            native_owner_entered: _,
        } = ManuallyDrop::into_inner(self.0);
        drop(activity);
        drop(admission);
        if let Some(entry) = state.providers.get_mut(&factory.id) {
            entry.recovery.take();
        }
        state.mode = Mode::Sqlite;
        drop(state);
        drop(factory);
        Ok(())
    }
}
