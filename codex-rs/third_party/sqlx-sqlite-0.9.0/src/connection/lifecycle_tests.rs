use std::ffi::CStr;
use std::ffi::CString;
use std::ptr;
use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::time::Duration;

use libsqlite3_sys::SQLITE_OK;
use libsqlite3_sys::SQLITE_OPEN_CREATE;
use libsqlite3_sys::SQLITE_OPEN_READWRITE;
use sqlx_core::connection::Connection;

use super::SqliteConnectionObligation;
use super::SqliteConnectionObserver;
use crate::connection::establish::EstablishParams;
use crate::connection::handle::ConnectionHandle;
use crate::error::Error;
use crate::SqliteConnectOptions;
use crate::SqliteConnection;

#[derive(Debug, Default)]
struct Observations {
    // Accepted opens, actual close acknowledgements, obligation destructors.
    counts: Mutex<(usize, usize, usize)>,
    changed: Condvar,
}

impl Observations {
    fn counts(&self) -> (usize, usize, usize) {
        *self.counts.lock().expect("observation lock")
    }

    fn wait_closed(&self) -> (usize, usize, usize) {
        let (counts, timeout) = self
            .changed
            .wait_timeout_while(
                self.counts.lock().expect("observation lock"),
                Duration::from_secs(/*secs*/ 5),
                |counts| counts.1 != 1 || counts.2 != 1,
            )
            .expect("worker close observation");
        assert!(!timeout.timed_out(), "actual worker did not close");
        *counts
    }
}

#[derive(Debug)]
struct RetainedResource {
    observed: Arc<Observations>,
    release_events: Arc<Mutex<Vec<(usize, usize, usize)>>>,
}

impl Drop for RetainedResource {
    fn drop(&mut self) {
        self.release_events
            .lock()
            .expect("resource release events")
            .push(self.observed.counts());
    }
}

#[derive(Debug)]
struct Observer(Arc<Observations>);

#[derive(Debug)]
struct Obligation(Arc<Observations>);

impl SqliteConnectionObserver for Observer {
    fn opening(&self, _filename: &CStr) -> Result<Box<dyn SqliteConnectionObligation>, Error> {
        self.0.counts.lock().expect("observation lock").0 += 1;
        Ok(Box::new(Obligation(Arc::clone(&self.0))))
    }
}

impl SqliteConnectionObligation for Obligation {
    fn acknowledge_closed(self: Box<Self>) {
        self.0.counts.lock().expect("observation lock").1 += 1;
        self.0.changed.notify_all();
    }
}

impl Drop for Obligation {
    fn drop(&mut self) {
        self.0.counts.lock().expect("observation lock").2 += 1;
        self.0.changed.notify_all();
    }
}

#[test]
fn option_clones_keep_each_actual_handle_until_its_own_close() {
    let observed = Arc::new(Observations::default());
    let release_events = Arc::new(Mutex::new(Vec::new()));
    let options = SqliteConnectOptions::new()
        .connection_observer(Arc::new(Observer(Arc::clone(&observed))))
        .retain_until_closed(RetainedResource {
            observed: Arc::clone(&observed),
            release_events: Arc::clone(&release_events),
        });
    let cloned = options.clone();
    let first = EstablishParams::from_options(&options)
        .expect("original options")
        .establish()
        .expect("first physical database");
    let second = EstablishParams::from_options(&cloned)
        .expect("cloned options")
        .establish()
        .expect("second physical database");
    drop(options);
    drop(cloned);
    assert_eq!(observed.counts(), (2, 0, 0));
    assert!(release_events.lock().expect("resource events").is_empty());
    drop(first);
    assert_eq!(observed.counts(), (2, 1, 1));
    assert!(release_events.lock().expect("resource events").is_empty());
    drop(second);
    assert_eq!(observed.counts(), (2, 2, 2));
    assert_eq!(
        *release_events.lock().expect("resource events"),
        vec![(2, 2, 2)]
    );
}

#[test]
fn nonnull_failed_open_keeps_original_error_and_closes_its_handle() {
    let observed = Arc::new(Observations::default());
    let directory = std::env::temp_dir().join(format!(
        "sqlx-observer-missing-parent-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("test clock")
            .as_nanos()
    ));
    assert!(!directory.exists());
    let filename = CString::new(
        directory
            .join("missing.sqlite")
            .to_string_lossy()
            .as_bytes(),
    )
    .expect("test filename");
    // The missing parent denies the open, but SQLite still returns the
    // error-bearing handle that its caller must close.
    let original = ConnectionHandle::open(
        &filename,
        libsqlite3_sys::SQLITE_OPEN_READONLY,
        /* observer */ None,
        Vec::new(),
    )
    .expect_err("original failed open");
    let actual = ConnectionHandle::open(
        &filename,
        libsqlite3_sys::SQLITE_OPEN_READONLY,
        Some(&Observer(Arc::clone(&observed))),
        Vec::new(),
    )
    .expect_err("observed failed open");
    assert_eq!(actual.to_string(), original.to_string());
    assert_eq!(observed.counts(), (1, 1, 1));
}

#[test]
fn observer_refusal_precedes_sqlite_file_creation() {
    #[derive(Debug)]
    struct Refused;
    impl SqliteConnectionObserver for Refused {
        fn opening(&self, _filename: &CStr) -> Result<Box<dyn SqliteConnectionObligation>, Error> {
            Err(Error::Protocol("provider admission is reserved".into()))
        }
    }
    let path = std::env::temp_dir().join(format!(
        "sqlx-observer-refusal-{}-{}.sqlite",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("test clock")
            .as_nanos()
    ));
    assert!(!path.exists());
    let filename = CString::new(path.to_string_lossy().as_bytes()).expect("test filename");
    let result = ConnectionHandle::open(
        &filename,
        SQLITE_OPEN_CREATE | SQLITE_OPEN_READWRITE,
        Some(&Refused),
        Vec::new(),
    );
    assert!(
        matches!(result, Err(Error::Protocol(ref text)) if text == "provider admission is reserved")
    );
    assert!(!path.exists());
}

#[test]
fn dropped_connection_waits_for_the_real_worker_close() {
    let observed = Arc::new(Observations::default());
    let options =
        SqliteConnectOptions::new().connection_observer(Arc::new(Observer(Arc::clone(&observed))));
    let connection = futures_executor::block_on(SqliteConnection::establish(&options))
        .expect("real worker startup");
    assert_eq!(observed.counts(), (1, 0, 0));
    drop(connection);
    assert_eq!(observed.wait_closed(), (1, 1, 1));
}

#[test]
fn actual_close_failure_never_drops_the_provider_obligation() {
    let observed = Arc::new(Observations::default());
    let release_events = Arc::new(Mutex::new(Vec::new()));
    let options = SqliteConnectOptions::new()
        .connection_observer(Arc::new(Observer(Arc::clone(&observed))))
        .retain_until_closed(RetainedResource {
            observed: Arc::clone(&observed),
            release_events: Arc::clone(&release_events),
        });
    let mut connection = futures_executor::block_on(SqliteConnection::establish(&options))
        .expect("real worker startup");
    drop(options);
    let mut statement = ptr::null_mut();
    let handle = {
        let mut locked = futures_executor::block_on(connection.lock_handle())
            .expect("original exclusive handle access");
        let handle = locked.as_raw_handle().as_ptr();
        // SAFETY: lock_handle excludes the worker; retain a real outstanding
        // statement to make the original sqlite3_close return SQLITE_BUSY.
        assert_eq!(
            unsafe {
                libsqlite3_sys::sqlite3_prepare_v2(
                    handle,
                    c"SELECT 1".as_ptr(),
                    -1,
                    &mut statement,
                    ptr::null_mut(),
                )
            },
            SQLITE_OK
        );
        handle
    };
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        futures_executor::block_on(connection.close())
    }));
    match result {
        Ok(Err(Error::WorkerCrashed)) => {}
        Err(payload) => {
            // The original worker can release its shared state before close
            // drops the caller's final reference, moving the same BUSY panic
            // onto this thread. Preserve both original failure carriers.
            let message = payload
                .downcast_ref::<String>()
                .map(String::as_str)
                .or_else(|| payload.downcast_ref::<&str>().copied())
                .expect("original SQLite close panic message");
            assert!(message.contains(
                "(code: 5) unable to close due to unfinalized statements or unfinished backups"
            ));
        }
        Ok(other) => panic!("original failed physical close was not preserved: {other:?}"),
    }
    assert_eq!(observed.counts(), (1, 0, 0));
    assert!(release_events.lock().expect("resource events").is_empty());
    // SAFETY: the original close failed after the worker relinquished its
    // connection state. No worker can use it again. Dispose only our actual test
    // statement and database; this cannot invent the missing provider ACK.
    unsafe {
        assert_eq!(libsqlite3_sys::sqlite3_finalize(statement), SQLITE_OK);
        assert_eq!(libsqlite3_sys::sqlite3_close(handle), SQLITE_OK);
    }
    assert_eq!(observed.counts(), (1, 0, 0));
    assert!(release_events.lock().expect("resource events").is_empty());
}

#[test]
fn cloned_options_cannot_retarget_an_admission_before_open() {
    #[derive(Debug)]
    struct BoundFilename {
        expected: CString,
        observed: Arc<Observations>,
    }
    impl SqliteConnectionObserver for BoundFilename {
        fn opening(&self, filename: &CStr) -> Result<Box<dyn SqliteConnectionObligation>, Error> {
            if filename != self.expected.as_c_str() {
                return Err(Error::Protocol("provider filename changed".into()));
            }
            Observer(Arc::clone(&self.observed)).opening(filename)
        }
    }
    let observed = Arc::new(Observations::default());
    let path = std::env::temp_dir().join(format!(
        "sqlx-observer-bound-{}-{}.sqlite",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("test clock")
            .as_nanos()
    ));
    let redirected = path.with_extension("redirected.sqlite");
    assert!(!path.exists() && !redirected.exists());
    let options = SqliteConnectOptions::new()
        .filename(&path)
        .create_if_missing(/*create*/ true)
        .connection_observer(Arc::new(BoundFilename {
            expected: CString::new(path.to_string_lossy().as_bytes()).expect("bound filename"),
            observed: Arc::clone(&observed),
        }));
    let connection = EstablishParams::from_options(&options)
        .expect("bound options")
        .establish()
        .expect("bound physical database");
    let result = EstablishParams::from_options(&options.clone().filename(&redirected))
        .expect("retargeted options")
        .establish();
    assert!(
        matches!(result, Err(Error::Protocol(ref text)) if text == "provider filename changed")
    );
    assert!(!redirected.exists());
    assert_eq!(observed.counts(), (1, 0, 0));
    drop(connection);
    assert_eq!(observed.counts(), (1, 1, 1));
    std::fs::remove_file(path).expect("remove the closed test database");
}
