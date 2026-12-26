//! First-party Memory provider admission follows physical SQLite lifetimes.
//!
//! Factory clones remain registered and every actual open owns an obligation
//! until sqlite3_close acknowledges it. Unknown closes retain their registration
//! and file fences. Unregistered external SQLx connections are outside this
//! interlock; ATTACH and alternate VFS/URI filenames are not admitted here.

use std::collections::HashMap;
use std::ffi::CStr;
use std::fs::File;
use std::mem::ManuallyDrop;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::MutexGuard;
use std::sync::OnceLock;
use std::sync::Weak;

use sqlx::Error;
use sqlx::sqlite::SqliteConnectionObligation;
use sqlx::sqlite::SqliteConnectionObserver;

use super::CognitiveStoreOpenGuard;

#[path = "cognitive_provider_identity.rs"]
mod identity;
use identity::Fence;
use identity::Identity;
use identity::open_fence;

#[cfg(any(
    test,
    all(
        feature = "sqlite-error-capture",
        target_os = "linux",
        target_env = "gnu",
        target_arch = "x86_64",
        target_pointer_width = "64",
        target_endian = "little"
    )
))]
#[path = "cognitive_provider_handoff.rs"]
mod handoff;
#[cfg(all(
    feature = "sqlite-error-capture",
    target_os = "linux",
    target_env = "gnu",
    target_arch = "x86_64",
    target_pointer_width = "64",
    target_endian = "little"
))]
pub(crate) use handoff::NativeAdmission;

fn refused(reason: &str) -> Error {
    Error::Protocol(format!(
        "Memory SQLite provider admission refused: {reason}"
    ))
}

#[derive(Debug, Eq, PartialEq)]
enum Mode {
    Sqlite,
    ColdRead,
    #[cfg(any(
        test,
        all(
            feature = "sqlite-error-capture",
            target_os = "linux",
            target_env = "gnu",
            target_arch = "x86_64",
            target_pointer_width = "64",
            target_endian = "little"
        )
    ))]
    Retiring(u64),
    #[cfg(any(
        test,
        all(
            feature = "sqlite-error-capture",
            target_os = "linux",
            target_env = "gnu",
            target_arch = "x86_64",
            target_pointer_width = "64",
            target_endian = "little"
        )
    ))]
    Native(u64),
}

#[derive(Debug)]
struct Registration {
    live: usize,
    disabled: bool,
    activity: Option<File>,
    recovery: Option<Arc<CognitiveStoreOpenGuard>>,
}

#[derive(Debug)]
struct State {
    mode: Mode,
    next: u64,
    providers: HashMap<u64, Registration>,
}

impl State {
    fn retiring(&self, provider: u64) -> bool {
        let _ = provider;
        match self.mode {
            #[cfg(any(
                test,
                all(
                    feature = "sqlite-error-capture",
                    target_os = "linux",
                    target_env = "gnu",
                    target_arch = "x86_64",
                    target_pointer_width = "64",
                    target_endian = "little"
                )
            ))]
            Mode::Retiring(owner) => owner == provider,
            _ => false,
        }
    }
}

#[derive(Debug)]
struct Database {
    path: PathBuf,
    identity: Identity,
    state: Mutex<State>,
}

impl Database {
    fn registered(path: &Path) -> Result<Arc<Self>, Error> {
        static REGISTRY: OnceLock<Mutex<HashMap<Identity, Weak<Database>>>> = OnceLock::new();
        let (identity, path) = Identity::inspect(path)?;
        let mut registry = REGISTRY
            .get_or_init(Mutex::default)
            .lock()
            .map_err(|_| refused("process registry is poisoned"))?;
        if let Some(database) = registry.get(&identity).and_then(Weak::upgrade) {
            if database.path != path {
                return Err(refused("same inode reached through another database path"));
            }
            return Ok(database);
        }
        registry.retain(|_, database| database.strong_count() != 0);
        let database = Arc::new(Self {
            path,
            identity: identity.clone(),
            state: Mutex::new(State {
                mode: Mode::Sqlite,
                next: 0,
                providers: HashMap::new(),
            }),
        });
        registry.insert(identity, Arc::downgrade(&database));
        Ok(database)
    }

    fn lock(&self) -> Result<MutexGuard<'_, State>, Error> {
        self.state
            .lock()
            .map_err(|_| refused("database registry is poisoned"))
    }
}

#[derive(Debug)]
struct Factory {
    database: Arc<Database>,
    filename: PathBuf,
    id: u64,
}

impl Drop for Factory {
    fn drop(&mut self) {
        let Ok(mut state) = self.database.lock() else {
            // A poisoned ledger cannot authorize dropping its actual fences.
            std::mem::forget(Arc::clone(&self.database));
            return;
        };
        if state
            .providers
            .get(&self.id)
            .is_some_and(|entry| entry.live == 0)
        {
            state.providers.remove(&self.id);
        } else {
            std::mem::forget(Arc::clone(&self.database));
        }
    }
}

#[derive(Clone, Debug)]
pub(crate) struct SqliteProvider(Arc<Factory>);

impl SqliteProvider {
    pub(crate) fn register(
        path: &Path,
        recovery: Arc<CognitiveStoreOpenGuard>,
    ) -> Result<Self, Error> {
        let database = Database::registered(path)?;
        let mut state = database.lock()?;
        if state.mode != Mode::Sqlite {
            return Err(refused("another provider owns database admission"));
        }
        let admission = open_fence(&database.path, Fence::Admission)?;
        admission
            .try_lock_shared()
            .map_err(|_| refused("native provider holds admission"))?;
        let activity = open_fence(&database.path, Fence::Activity)?;
        activity
            .try_lock_shared()
            .map_err(|_| refused("native provider is active"))?;
        database.identity.revalidate(&database.path)?;
        state.next = state
            .next
            .checked_add(1)
            .ok_or_else(|| refused("provider identity exhausted"))?;
        let id = state.next;
        state.providers.insert(
            id,
            Registration {
                live: 0,
                disabled: false,
                activity: Some(activity),
                recovery: Some(recovery),
            },
        );
        drop(state);
        drop(admission);
        Ok(Self(Arc::new(Factory {
            database,
            filename: path.to_path_buf(),
            id,
        })))
    }

    /// Permanently disable every clone of this factory. Already borrowed or
    /// detached handles retain its lease until their own physical close ACK.
    pub(crate) fn disable(&self) {
        if let Ok(mut state) = self.0.database.lock() {
            let retiring = state.retiring(self.0.id);
            if let Some(entry) = state.providers.get_mut(&self.0.id) {
                entry.disabled = true;
                if entry.live == 0 && !retiring {
                    entry.activity.take();
                    entry.recovery.take();
                }
            }
        }
    }

    pub(crate) fn observer(&self) -> Arc<dyn SqliteConnectionObserver> {
        Arc::new(self.clone())
    }

    /// Wait for observed physical closes, independently of SQLx pool flags.
    /// The caller supplies its existing whole-operation close budget.
    pub(crate) async fn wait_closed(&self, maximum: std::time::Duration) -> Result<(), Error> {
        tokio::time::timeout(maximum, async {
            loop {
                let closed = self
                    .0
                    .database
                    .lock()?
                    .providers
                    .get(&self.0.id)
                    .is_some_and(|entry| entry.live == 0);
                if closed {
                    return Ok(());
                }
                tokio::time::sleep(std::time::Duration::from_millis(1)).await;
            }
        })
        .await
        .map_err(|_| refused("physical close acknowledgement did not arrive"))?
    }
}

impl SqliteConnectionObserver for SqliteProvider {
    fn opening(&self, filename: &CStr) -> Result<Box<dyn SqliteConnectionObligation>, Error> {
        let database = &self.0.database;
        // Compare the actual SQLite C filename. URI parameters, alternate VFSs
        // and a redirected clone are rejected before sqlite3_open_v2 runs.
        if self.0.filename.to_str().map(str::as_bytes) != Some(filename.to_bytes()) {
            return Err(refused("factory filename changed or became a URI"));
        }
        let mut state = database.lock()?;
        if state.mode != Mode::Sqlite {
            return Err(refused("database admission is frozen"));
        }
        database.identity.revalidate(&database.path)?;
        let entry = state
            .providers
            .get_mut(&self.0.id)
            .ok_or_else(|| refused("factory is not registered"))?;
        if entry.disabled || entry.activity.is_none() {
            return Err(refused("factory has been retired"));
        }
        entry.live = entry
            .live
            .checked_add(1)
            .ok_or_else(|| refused("physical handle count exhausted"))?;
        Ok(Box::new(PhysicalHandle {
            factory: ManuallyDrop::new(Arc::clone(&self.0)),
        }))
    }
}

#[derive(Debug)]
struct PhysicalHandle {
    factory: ManuallyDrop<Arc<Factory>>,
}

impl SqliteConnectionObligation for PhysicalHandle {
    fn acknowledge_closed(self: Box<Self>) {
        let Ok(mut state) = self.factory.database.lock() else {
            return;
        };
        let retiring = state.retiring(self.factory.id);
        let Some(entry) = state.providers.get_mut(&self.factory.id) else {
            return;
        };
        let Some(remaining) = entry.live.checked_sub(1) else {
            return;
        };
        entry.live = remaining;
        if remaining == 0 && entry.disabled && !retiring {
            entry.activity.take();
            entry.recovery.take();
        }
        drop(state);
        let Self { factory } = *self;
        drop(ManuallyDrop::into_inner(factory));
    }
}

/// Process-local admission for a retained cold source descriptor. It writes no
/// source file or sidecar and must outlive every descriptor opened for the copy.
pub(crate) struct ColdAdmission(Arc<Database>);

#[derive(Debug, thiserror::Error)]
pub(crate) enum ColdAdmissionError {
    #[error("cold source identity is indeterminate: {0}")]
    Identity(Error),
    #[error("cold source provider is unavailable: {0}")]
    Conflict(Error),
}

impl ColdAdmission {
    pub(crate) fn acquire(path: &Path) -> Result<Self, ColdAdmissionError> {
        let database = Database::registered(path).map_err(ColdAdmissionError::Identity)?;
        let mut state = database.lock().map_err(ColdAdmissionError::Conflict)?;
        if state.mode != Mode::Sqlite || state.providers.values().any(|entry| entry.live != 0) {
            return Err(ColdAdmissionError::Conflict(refused(
                "cold source conflicts with a live SQLite provider",
            )));
        }
        database
            .identity
            .revalidate(&database.path)
            .map_err(ColdAdmissionError::Identity)?;
        state.mode = Mode::ColdRead;
        drop(state);
        Ok(Self(database))
    }
}

impl Drop for ColdAdmission {
    fn drop(&mut self) {
        if let Ok(mut state) = self.0.lock()
            && state.mode == Mode::ColdRead
        {
            state.mode = Mode::Sqlite;
            return;
        }
        std::mem::forget(Arc::clone(&self.0));
    }
}

#[cfg(test)]
#[path = "cognitive_provider_tests.rs"]
mod tests;
