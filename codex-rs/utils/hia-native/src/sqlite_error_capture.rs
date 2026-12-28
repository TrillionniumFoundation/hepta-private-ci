//! Opt-in ownership boundary for the independent v5/v4 durable successor.
//! This new source requires its own C/Rust native qualification.
//!
//! Resource decisions remain in the original HIA policy. This module does not
//! grant authority, choose SQL, retry, resolve UNKNOWN, or implement a writer.
//! Safe sessions are deliberately thread-local; concurrent cancellation via a
//! Rust worker is outside this first consumer qualification.

#[path = "sqlite_error_capture_ffi.rs"]
mod ffi;
#[path = "sqlite_error_capture_loader.rs"]
mod loader;

#[path = "sqlite_durable_session.rs"]
pub mod durable;

use std::cell::RefCell;
use std::ffi::c_void;
use std::fmt;
use std::path::Path;
use std::ptr::NonNull;
use std::rc::Rc;

pub use ffi::DecodeFacts;
pub use ffi::Expected;
pub use ffi::ResultSnapshot;
pub use loader::Artifact;
pub use loader::Artifacts;
pub use loader::LinkObservation;

#[derive(Debug)]
pub enum BoundaryError {
    Io(std::io::Error),
    Rejected(String),
    Status {
        returned: i32,
        result: Option<Box<ResultSnapshot>>,
    },
    Decode {
        returned: i32,
        facts: DecodeFacts,
    },
}

impl fmt::Display for BoundaryError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "SQLite capture boundary: {self:?}")
    }
}
impl std::error::Error for BoundaryError {}
impl From<std::io::Error> for BoundaryError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}

struct Loaded {
    api: ffi::Api,
    namespace: RefCell<loader::Namespace>,
    observation: LinkObservation,
}

/// All native allocations retain this exact admitted loader namespace.
pub struct Library(Rc<Loaded>);

impl Library {
    pub fn load(artifacts: &Artifacts) -> Result<Self, BoundaryError> {
        let mut namespace = loader::Namespace::open(artifacts)?;
        let api = ffi::Api::load(&namespace)?;
        api.check_layout()?;
        let observation = namespace.check_imports(api.import_probe)?;
        namespace.verify_unchanged()?;
        Ok(Self(Rc::new(Loaded {
            api,
            namespace: RefCell::new(namespace),
            observation,
        })))
    }

    pub fn observation(&self) -> &LinkObservation {
        &self.0.observation
    }

    pub fn verify_artifacts(&self) -> Result<(), BoundaryError> {
        self.0.namespace.borrow_mut().verify_unchanged()
    }

    /// Tokens are supplied by the original owner; they are not truncated IDs.
    pub fn create_reconcile(
        &self,
        owner: u64,
        database: u64,
        filename: &Path,
    ) -> Result<Session, BoundaryError> {
        let filename = filename
            .to_str()
            .filter(|_| filename.is_absolute())
            .ok_or_else(|| {
                BoundaryError::Rejected("database path must be absolute UTF-8".into())
            })?;
        let mut raw = std::ptr::null_mut();
        let returned = unsafe {
            (self.0.api.create)(owner, database, filename.as_ptr(), filename.len(), &mut raw)
        };
        if returned != 0 {
            return Err(BoundaryError::Status {
                returned,
                result: None,
            });
        }
        let raw = NonNull::new(raw).ok_or_else(|| {
            BoundaryError::Rejected("successful create returned no session".into())
        })?;
        Ok(Session {
            raw: Some(raw),
            loaded: Rc::clone(&self.0),
        })
    }
}

#[derive(Clone, Copy, Debug)]
#[repr(i32)]
pub enum Call {
    Open = 1,
    Begin = 4,
    Finalize = 14,
    Commit = 17,
    Rollback = 21,
    Close = 23,
}

#[derive(Clone, Copy, Debug)]
#[repr(i32)]
pub enum Statement {
    LoadLeaseChain = 1,
    FindAdmission = 2,
    FindOutbox = 3,
    CurrentOutcome = 4,
    LatestOccurrenceEvent = 5,
    LeaseFenceIsTerminal = 6,
    FindTransition = 7,
    NextEventSequence = 8,
    EventHead = 9,
    InsertEvent = 10,
}

pub enum Bind<'a> {
    Text(&'a str),
    Integer(i64),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ErrorFacts {
    pub capture_status: i32,
    pub returned: i32,
    pub extended: i32,
    pub message: Vec<u8>,
}

#[derive(Clone, Copy, Debug)]
#[repr(usize)]
pub enum ErrorSlot {
    Primary = 0,
    Bind = 1,
    Cleanup = 2,
    DisposeFinalize = 3,
    DisposeClose = 4,
}

/// Failed transport/capture is not converted into an ordinary SQLite error.
pub struct Effect {
    pub returned: i32,
    /// None means frame allocation failed before the original operation.
    pub result: Option<ResultSnapshot>,
    pub errors: Result<[ErrorFacts; 5], BoundaryError>,
    pub row: Option<Row>,
}

pub struct Session {
    raw: Option<NonNull<c_void>>,
    loaded: Rc<Loaded>,
}

impl Session {
    fn pointer(&self) -> Result<*mut c_void, BoundaryError> {
        self.raw
            .map(NonNull::as_ptr)
            .ok_or_else(|| BoundaryError::Rejected("session already destroyed".into()))
    }

    pub fn snapshot(&self) -> Result<ResultSnapshot, BoundaryError> {
        let mut result = ResultSnapshot::default();
        let returned = unsafe { (self.loaded.api.snapshot)(self.pointer()?, &mut result) };
        if returned != 0 {
            return Err(BoundaryError::Status {
                returned,
                result: Some(Box::new(result)),
            });
        }
        Ok(result)
    }

    pub fn expected(&self, snapshot: &ResultSnapshot) -> Expected {
        // The exact C helper extracts the original generations and ticket.
        unsafe { (self.loaded.api.expected)(snapshot) }
    }

    fn capture(
        &mut self,
        effect: impl FnOnce(
            &ffi::Api,
            *mut c_void,
            *mut ResultSnapshot,
            *mut *mut c_void,
            *mut *mut c_void,
        ) -> i32,
    ) -> Result<Effect, BoundaryError> {
        let mut result = ResultSnapshot::default();
        let mut frame = std::ptr::null_mut();
        let mut row = std::ptr::null_mut();
        let returned = effect(
            &self.loaded.api,
            self.pointer()?,
            &mut result,
            &mut frame,
            &mut row,
        );
        // The row is guarded before any fallible/copying operation can unwind.
        let row = NonNull::new(row).map(|raw| Row {
            raw,
            loaded: Rc::clone(&self.loaded),
        });
        let frame = NonNull::new(frame).map(|raw| OwnedFrame {
            raw,
            api: &self.loaded.api,
        });
        let result = frame.as_ref().map(|_| result);
        let errors = match frame.as_ref() {
            Some(frame) => frame.copy_all(),
            None => Err(BoundaryError::Rejected(
                "capture frame was not allocated; effect not acknowledged".into(),
            )),
        };
        Ok(Effect {
            returned,
            result,
            errors,
            row,
        })
    }

    pub fn call(&mut self, call: Call, expected: &Expected) -> Result<Effect, BoundaryError> {
        self.capture(|api, session, result, frame, _| unsafe {
            (api.call)(session, call as i32, 0, expected, result, frame)
        })
    }

    pub fn prepare(
        &mut self,
        statement: Statement,
        bindings: &[Bind<'_>],
        expected: &Expected,
    ) -> Result<Effect, BoundaryError> {
        let bindings: Vec<_> = bindings
            .iter()
            .map(|binding| match binding {
                Bind::Text(text) => ffi::BindValue {
                    kind: 1,
                    text: ffi::TextView {
                        data: text.as_ptr(),
                        bytes: text.len(),
                    },
                    integer: 0,
                },
                Bind::Integer(integer) => ffi::BindValue {
                    kind: 2,
                    text: ffi::TextView {
                        data: std::ptr::null(),
                        bytes: 0,
                    },
                    integer: *integer,
                },
            })
            .collect();
        self.capture(|api, session, result, frame, _| unsafe {
            (api.prepare)(
                session,
                statement as i32,
                bindings.as_ptr(),
                bindings.len(),
                expected,
                result,
                frame,
            )
        })
    }

    pub fn step(&mut self, expected: &Expected) -> Result<Effect, BoundaryError> {
        self.capture(|api, session, result, frame, row| unsafe {
            (api.step)(session, expected, result, row, frame)
        })
    }

    pub fn cancel(&mut self, expected: &Expected) -> Result<(i32, ResultSnapshot), BoundaryError> {
        let mut result = ResultSnapshot::default();
        let returned = unsafe { (self.loaded.api.cancel)(self.pointer()?, expected, &mut result) };
        Ok((returned, result))
    }

    pub fn dispose_quarantine(&mut self, expected: &Expected) -> Result<Effect, BoundaryError> {
        self.capture(|api, session, result, frame, _| unsafe {
            (api.dispose)(session, expected, result, frame)
        })
    }

    pub fn destroy(&mut self) -> Result<(), BoundaryError> {
        let returned = unsafe { (self.loaded.api.destroy)(self.pointer()?) };
        if returned != 0 {
            return Err(BoundaryError::Status {
                returned,
                result: None,
            });
        }
        self.raw = None;
        Ok(())
    }
}

impl Drop for Session {
    fn drop(&mut self) {
        if let Some(raw) = self.raw
            && unsafe { (self.loaded.api.destroy)(raw.as_ptr()) } != 0
        {
            // The original destroy refuses live/UNKNOWN state and performs no
            // DB call. Keep the allocation and namespace alive; never disguise
            // this as rollback, close, cancellation recovery, or successful reap.
            std::mem::forget(Rc::clone(&self.loaded));
        }
    }
}

struct OwnedFrame<'a> {
    raw: NonNull<c_void>,
    api: &'a ffi::Api,
}
impl OwnedFrame<'_> {
    fn copy_all(&self) -> Result<[ErrorFacts; 5], BoundaryError> {
        let mut slots = Vec::with_capacity(/*capacity*/ 5);
        for slot in 0..5 {
            let mut view = ffi::ErrorView {
                capture_status: -1,
                sqlite_return_code: -1,
                sqlite_extended_code: -1,
                message: std::ptr::null(),
                message_bytes: 0,
            };
            let returned = unsafe { (self.api.frame_read)(self.raw.as_ptr(), slot, &mut view) };
            if returned != 0 || !(0..=5).contains(&view.capture_status) {
                return Err(BoundaryError::Rejected(
                    "invalid detached error-frame view".into(),
                ));
            }
            // C owns this span until our Drop, including during to_vec unwind.
            let message = unsafe { borrowed_bytes(view.message, view.message_bytes)? }.to_vec();
            slots.push(ErrorFacts {
                capture_status: view.capture_status,
                returned: view.sqlite_return_code,
                extended: view.sqlite_extended_code,
                message,
            });
        }
        slots
            .try_into()
            .map_err(|_| BoundaryError::Rejected("wrong error-slot count".into()))
    }
}
impl Drop for OwnedFrame<'_> {
    fn drop(&mut self) {
        unsafe {
            (self.api.frame_release)(self.raw.as_ptr());
        }
    }
}

/// Detached raw row; no sqlite3_value or connection handle enters Rust.
pub struct Row {
    raw: NonNull<c_void>,
    loaded: Rc<Loaded>,
}
impl Row {
    pub fn column_count(&self) -> usize {
        unsafe { (self.loaded.api.row_count)(self.raw.as_ptr()) }
    }
    pub fn statement_id(&self) -> u32 {
        unsafe { (self.loaded.api.row_statement)(self.raw.as_ptr()) }
    }
    pub fn storage_type(&self, column: usize) -> Result<i32, BoundaryError> {
        let mut storage_type = -1;
        let returned =
            unsafe { (self.loaded.api.row_type)(self.raw.as_ptr(), column, &mut storage_type) };
        if returned != 0 || !(1..=5).contains(&storage_type) {
            return Err(BoundaryError::Rejected(format!(
                "column {column} storage read returned {returned}/{storage_type}"
            )));
        }
        Ok(storage_type)
    }
    pub fn integer(&self, column: usize) -> Result<i64, BoundaryError> {
        let mut value = 0;
        let mut facts = DecodeFacts::default();
        let returned =
            unsafe { (self.loaded.api.row_i64)(self.raw.as_ptr(), column, &mut value, &mut facts) };
        if returned != 0 {
            return Err(BoundaryError::Decode { returned, facts });
        }
        Ok(value)
    }
    pub fn text_bytes(&self, column: usize) -> Result<&[u8], BoundaryError> {
        let mut view = ffi::TextView {
            data: std::ptr::null(),
            bytes: 0,
        };
        let mut facts = DecodeFacts::default();
        let returned =
            unsafe { (self.loaded.api.row_text)(self.raw.as_ptr(), column, &mut view, &mut facts) };
        if returned != 0 {
            return Err(BoundaryError::Decode { returned, facts });
        }
        // The C row owns the immutable span. Its borrow cannot outlive self.
        unsafe { borrowed_bytes(view.data, view.bytes) }
    }
}
impl Drop for Row {
    fn drop(&mut self) {
        unsafe {
            (self.loaded.api.row_release)(self.raw.as_ptr());
        }
    }
}

/// The admitted C owner must keep a valid immutable allocation for this span.
unsafe fn borrowed_bytes<'a>(pointer: *const u8, length: usize) -> Result<&'a [u8], BoundaryError> {
    if length == 0 {
        return Ok(&[]);
    }
    if pointer.is_null() || length > isize::MAX as usize {
        return Err(BoundaryError::Rejected(
            "invalid foreign byte extent".into(),
        ));
    }
    Ok(unsafe { std::slice::from_raw_parts(pointer, length) })
}
