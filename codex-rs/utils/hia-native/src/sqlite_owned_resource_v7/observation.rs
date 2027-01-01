use std::ffi::c_void;
use std::slice;

use super::BoundaryError;
use super::LocalHandle;
use super::Snapshot;
use super::Transition;
use super::ffi;
use super::read_value;

#[must_use = "native errors and detached evidence must be retained together"]
pub struct Outcome {
    pub status: i32,
    pub effect: Option<Effect>,
    pub row: Option<Row>,
}

impl Outcome {
    pub(crate) fn new(status: i32, effect: *mut c_void, row: *mut c_void) -> Self {
        Self {
            status,
            effect: LocalHandle::new(effect).map(Effect),
            row: LocalHandle::new(row).map(Row),
        }
    }
}

pub struct Effect(LocalHandle);

#[derive(Debug)]
pub struct ErrorFrame<'effect> {
    pub capture_status: i32,
    pub returned: i32,
    pub extended: i32,
    pub message: &'effect [u8],
}

impl Effect {
    pub fn files(&self) -> Result<ffi::FileResult, BoundaryError> {
        // SAFETY: exact independent ABI output; self retains this immutable
        // before/after identity observation even after the SQLite owner exits.
        unsafe { read_value(|out| ffi::hso7_effect_files(self.0.pointer.as_ptr(), out)) }
    }

    pub fn snapshot(&self) -> Result<Snapshot, BoundaryError> {
        // SAFETY: exact ABI struct; self keeps this immutable capsule alive.
        unsafe { read_value(|out| ffi::hso7_effect_read(self.0.pointer.as_ptr(), out)) }
    }

    pub fn error(&self, slot: u32) -> Result<ErrorFrame<'_>, BoundaryError> {
        // SAFETY: exact ABI output; invalid slots are rejected by the native API.
        let raw: ffi::ErrorView = unsafe {
            read_value(|out| ffi::hso7_effect_error(self.0.pointer.as_ptr(), slot, out))
        }?;
        // SAFETY: native owns this exact span for the lifetime of the capsule.
        let message = unsafe { bytes(raw.message, raw.message_bytes) }?;
        Ok(ErrorFrame {
            capture_status: raw.capture_status,
            returned: raw.returned,
            extended: raw.extended,
            message,
        })
    }

    pub fn transition(&self, index: usize) -> Result<Transition, BoundaryError> {
        // SAFETY: exact ABI output; native checks index against retained count.
        unsafe {
            read_value(|out| ffi::hso7_effect_transition(self.0.pointer.as_ptr(), index, out))
        }
    }
}

impl Drop for Effect {
    fn drop(&mut self) {
        // SAFETY: this unique detached capsule is freed once; no SQLite call.
        unsafe { ffi::hso7_effect_release(self.0.pointer.as_ptr()) };
    }
}

pub struct Row(LocalHandle);

#[derive(Debug, PartialEq)]
pub enum Cell<'row> {
    Integer(i64),
    RealBits(u64),
    Text(&'row [u8]),
    Blob(&'row [u8]),
    Null,
}

impl Row {
    pub fn columns(&self) -> usize {
        // SAFETY: this immutable row remains owned by self.
        unsafe { ffi::hso7_row_columns(self.0.pointer.as_ptr()) }
    }

    pub fn cell(&self, index: usize) -> Result<Cell<'_>, BoundaryError> {
        // SAFETY: exact ABI output; native checks the column before writing.
        let raw: ffi::Cell =
            unsafe { read_value(|out| ffi::hso7_row_cell(self.0.pointer.as_ptr(), index, out)) }?;
        Ok(match raw.storage_class {
            1 => Cell::Integer(raw.integer),
            2 => Cell::RealBits(raw.real_bits),
            // SAFETY: native detached row owns the exact byte allocation. It
            // survives statement/session close; empty spans may be NULL.
            3 => Cell::Text(unsafe { bytes(raw.bytes, raw.byte_count) }?),
            4 => Cell::Blob(unsafe { bytes(raw.bytes, raw.byte_count) }?),
            5 => Cell::Null,
            _ => return Err(BoundaryError(-7)),
        })
    }
}

impl Drop for Row {
    fn drop(&mut self) {
        // SAFETY: this unique detached row is freed once; no SQLite call.
        unsafe { ffi::hso7_row_release(self.0.pointer.as_ptr()) };
    }
}

unsafe fn bytes<'a>(pointer: *const u8, len: usize) -> Result<&'a [u8], BoundaryError> {
    if len == 0 {
        return Ok(&[]);
    }
    if pointer.is_null() || len > isize::MAX as usize {
        return Err(BoundaryError(-7));
    }
    // SAFETY: caller must retain the native allocation for the returned borrow.
    Ok(unsafe { slice::from_raw_parts(pointer, len) })
}
