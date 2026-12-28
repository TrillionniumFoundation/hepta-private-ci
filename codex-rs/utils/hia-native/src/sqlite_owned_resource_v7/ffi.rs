//! Exact independent hso7 ABI; this is not the absent hsb/v6 namespace.
use std::ffi::c_char;
use std::ffi::c_int;
use std::ffi::c_uint;
use std::ffi::c_void;

#[derive(Clone, Copy, Debug)]
#[repr(C)]
pub struct Expected {
    pub owner: [u64; 2],
    pub database: [u64; 2],
    pub revision: u64,
}

#[derive(Clone, Copy)]
#[repr(C)]
pub struct Bind {
    pub kind: c_int,
    pub text: *const u8,
    pub text_bytes: usize,
    pub integer: i64,
}

#[derive(Clone, Copy, Debug)]
#[repr(C)]
pub struct Snapshot {
    pub abi_version: u64,
    pub operation: u64,
    pub revision: u64,
    pub status: c_int,
    pub entered: c_int,
    pub sqlite_rc: c_int,
    pub data_status: c_int,
    pub policy: [u64; 19],
    pub connection_live: c_int,
    pub statement_live: c_int,
    pub transaction_active: c_int,
    pub policy_initialized: c_int,
    pub statement_id: u64,
    pub row_count: u64,
    pub last_insert_rowid: i64,
    pub changes: i64,
    pub open_flags: c_int,
    pub busy_timeout_ms: c_int,
    pub open_stage: c_int,
    pub prepare_rc: c_int,
    pub bind_rc: c_int,
    pub finalize_rc: c_int,
    pub host_quarantine: c_int,
    pub failed_bind_index: usize,
    pub transitions: usize,
}

#[derive(Clone, Copy, Debug)]
#[repr(C)]
pub struct Transition {
    pub action: u64,
    pub serial_before: u64,
    pub serial_after: u64,
    pub sqlite_rc: c_int,
    pub transaction_active_before: c_int,
    pub transaction_active_after: c_int,
    pub policy_after: [u64; 19],
}

#[repr(C)]
pub struct ErrorView {
    pub capture_status: c_int,
    pub returned: c_int,
    pub extended: c_int,
    pub message: *const u8,
    pub message_bytes: usize,
}

#[repr(C)]
pub struct Cell {
    pub storage_class: c_int,
    pub integer: i64,
    pub real_bits: u64,
    pub bytes: *const u8,
    pub byte_count: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(C)]
pub struct FileObservation {
    pub device: [u64; 4],
    pub inode: [u64; 4],
    pub present: c_uint,
    pub sqlite_present: c_uint,
    pub created: c_uint,
    pub poisoned: c_uint,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(C)]
pub struct FileResult {
    pub bound: c_int,
    pub scope_started: c_int,
    pub before_status: c_int,
    pub after_status: c_int,
    pub persist_rc: c_int,
    pub persist_value: c_int,
    pub before: FileObservation,
    pub after: FileObservation,
}

#[cfg_attr(
    not(feature = "sqlite-owned-resource-v7"),
    link(name = "hepta_sqlite_owned_v7")
)]
unsafe extern "C" {
    pub fn hso7_files_open_owned(
        filename: *const u8,
        bytes: usize,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_files_destroy(files: *mut c_void) -> c_int;
    pub fn hso7_create_bound_guarded(
        filename: *const u8,
        bytes: usize,
        owner: *const u64,
        database: *const u64,
        files: *mut c_void,
        context: *mut c_void,
        allowed: unsafe extern "C" fn(*mut c_void) -> c_int,
        fence: unsafe extern "C" fn(*mut c_void) -> c_int,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_effect_files(effect: *const c_void, output: *mut FileResult) -> c_int;
    pub fn hso7_files_abi_probe(index: c_uint) -> u64;
    #[cfg(test)]
    pub fn hso7_create(
        filename: *const u8,
        bytes: usize,
        owner: *const u64,
        database: *const u64,
        output: *mut *mut c_void,
    ) -> c_int;
    #[cfg(test)]
    pub fn hso7_create_guarded(
        filename: *const u8,
        bytes: usize,
        owner: *const u64,
        database: *const u64,
        context: *mut c_void,
        allowed: unsafe extern "C" fn(*mut c_void) -> c_int,
        fence: unsafe extern "C" fn(*mut c_void) -> c_int,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_expected_now(session: *const c_void, output: *mut Expected) -> c_int;
    pub fn hso7_open(
        session: *mut c_void,
        expected: *const Expected,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_cancel_create(output: *mut *mut c_void) -> c_int;
    pub fn hso7_cancel_retain(token: *mut c_void) -> c_int;
    pub fn hso7_cancel_request(token: *mut c_void);
    pub fn hso7_cancel_release(token: *mut c_void);
    pub fn hso7_begin(
        session: *mut c_void,
        expected: *const Expected,
        operation: u64,
        deferred: c_int,
        token: *mut c_void,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_prepare(
        session: *mut c_void,
        expected: *const Expected,
        statement: c_uint,
        bindings: *const Bind,
        count: usize,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_step(
        session: *mut c_void,
        expected: *const Expected,
        output: *mut *mut c_void,
        row: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_finalize(
        session: *mut c_void,
        expected: *const Expected,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_finish(
        session: *mut c_void,
        expected: *const Expected,
        kind: u64,
        code: u64,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_close(
        session: *mut c_void,
        expected: *const Expected,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_observe(
        session: *mut c_void,
        expected: *const Expected,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_acknowledge(
        session: *mut c_void,
        expected: *const Expected,
        output: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_effect_read(effect: *const c_void, result: *mut Snapshot) -> c_int;
    pub fn hso7_effect_error(effect: *const c_void, slot: c_uint, result: *mut ErrorView) -> c_int;
    pub fn hso7_effect_transition(
        effect: *const c_void,
        index: usize,
        result: *mut Transition,
    ) -> c_int;
    pub fn hso7_effect_release(effect: *mut c_void);
    pub fn hso7_row_columns(row: *const c_void) -> usize;
    pub fn hso7_row_cell(row: *const c_void, index: usize, result: *mut Cell) -> c_int;
    pub fn hso7_row_release(row: *mut c_void);
    pub fn hso7_destroy(session: *mut c_void) -> c_int;
    pub fn hso7_profile_query(
        session: *mut c_void,
        expected: *const Expected,
        field: c_uint,
        output: *mut *mut c_void,
        row: *mut *mut c_void,
    ) -> c_int;
    pub fn hso7_profile_abi_probe(index: c_uint) -> u64;
    pub fn hso7_abi_probe(index: c_uint) -> u64;
    pub fn hso7_sqlite_version() -> *const c_char;
}
