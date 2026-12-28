//! Exact LP64 layouts from frozen v5/v4 and v3-r2 headers; no raw pointers escape.

use std::ffi::c_int;
use std::ffi::c_void;
use std::mem::size_of;

use super::BoundaryError;
use super::loader::Namespace;

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Expected {
    pub owner: u64,
    pub database: u64,
    pub revision: u64,
    pub connection_generation: u64,
    pub transaction_generation: u64,
    pub statement_generation: u64,
    pub pending_ticket: u64,
}

/// Every original result layer is retained, including UNKNOWN and cleanup.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct ResultSnapshot {
    pub bridge_status: c_int,
    pub sqlite_rc: c_int,
    pub cleanup_sqlite_rc: c_int,
    pub semantic_code: u64,
    pub request_event: u64,
    pub acknowledgement_event: u64,
    pub state: [u64; 16],
    pub physical_slots_known: c_int,
    pub connection_slot_live: c_int,
    pub statement_slot_live: c_int,
    pub data_status: c_int,
    pub bind_sqlite_rc: c_int,
    pub failed_bind_index: usize,
}

#[repr(C)]
#[derive(Clone, Copy)]
pub(super) struct TextView {
    pub data: *const u8,
    pub bytes: usize,
}

#[repr(C)]
pub(super) struct BindValue {
    pub kind: c_int,
    pub text: TextView,
    pub integer: i64,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct DecodeFacts {
    pub status: c_int,
    pub actual_sqlite_storage_type: c_int,
    pub column_index: usize,
    pub utf8_valid_up_to: usize,
    pub utf8_error_bytes: c_int,
}

#[repr(C)]
pub(super) struct ErrorView {
    pub capture_status: c_int,
    pub sqlite_return_code: c_int,
    pub sqlite_extended_code: c_int,
    pub message: *const u8,
    pub message_bytes: usize,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct DurableOpenFacts {
    pub version: u64,
    pub status: u64,
    pub accepted_pending_state: [u64; 16],
    pub open_flags: c_int,
    pub busy_timeout_ms: c_int,
    pub open_had_handle: c_int,
    pub extended_codes_called: c_int,
    pub extended_codes_rc: c_int,
    pub busy_timeout_called: c_int,
    pub busy_timeout_rc: c_int,
    pub pragmas_called: c_int,
    pub pragmas_rc: c_int,
    pub first_failure_stage: c_int,
    pub first_failure_rc: c_int,
    pub configuration_calls_succeeded: c_int,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct InsertObservationFacts {
    pub version: u64,
    pub status: u64,
    pub statement_id: u64,
    pub last_insert_rowid: i64,
    pub changes: i64,
    pub accepted_pending_state: [u64; 16],
}

// A named function type keeps the macro separator outside the function type.
// Both owned-frame release exports have the same C void return contract.
type ReleaseFn = unsafe extern "C" fn(*mut c_void);

macro_rules! api {
    ($($field:ident: $signature:ty => $symbol:literal),+ $(,)?) => {
        pub(super) struct Api { $(pub $field: $signature),+ }
        impl Api {
            pub fn load(namespace: &Namespace) -> Result<Self, BoundaryError> {
                // Each pointer belongs to the admitted bridge image, whose
                // frozen C signature and layout are checked independently.
                Ok(Self { $($field: unsafe {
                    std::mem::transmute::<*mut c_void, $signature>(namespace.bridge_symbol($symbol)?)
                }),+ })
            }
        }
    };
}

api! {
    create_durable: unsafe extern "C" fn(u64, u64, *const u8, usize, *mut *mut c_void) -> c_int => c"hsb_create_reconcile_durable_existing",
    open_durable: unsafe extern "C" fn(*mut c_void, *const Expected, *mut ResultSnapshot, *mut DurableOpenFacts, *mut *mut c_void) -> c_int => c"hsb_open_reconcile_durable_existing",
    step_observed: unsafe extern "C" fn(*mut c_void, *const Expected, *mut ResultSnapshot, *mut *mut c_void, *mut InsertObservationFacts, *mut *mut c_void) -> c_int => c"hsb_step_reconcile_observed_captured",
    create: unsafe extern "C" fn(u64, u64, *const u8, usize, *mut *mut c_void) -> c_int => c"hsb_create_reconcile",
    snapshot: unsafe extern "C" fn(*mut c_void, *mut ResultSnapshot) -> c_int => c"hsb_snapshot",
    expected: unsafe extern "C" fn(*const ResultSnapshot) -> Expected => c"hsb_expected_from_result",
    call: unsafe extern "C" fn(*mut c_void, c_int, u32, *const Expected, *mut ResultSnapshot, *mut *mut c_void) -> c_int => c"hsb_call_captured",
    prepare: unsafe extern "C" fn(*mut c_void, c_int, *const BindValue, usize, *const Expected, *mut ResultSnapshot, *mut *mut c_void) -> c_int => c"hsb_prepare_reconcile_captured",
    step: unsafe extern "C" fn(*mut c_void, *const Expected, *mut ResultSnapshot, *mut *mut c_void, *mut *mut c_void) -> c_int => c"hsb_step_reconcile_captured",
    cancel: unsafe extern "C" fn(*mut c_void, *const Expected, *mut ResultSnapshot) -> c_int => c"hsb_cancel",
    dispose: unsafe extern "C" fn(*mut c_void, *const Expected, *mut ResultSnapshot, *mut *mut c_void) -> c_int => c"hsb_dispose_quarantine_captured",
    destroy: unsafe extern "C" fn(*mut c_void) -> c_int => c"hsb_destroy",
    frame_read: unsafe extern "C" fn(*const c_void, c_int, *mut ErrorView) -> c_int => c"hsb_error_frame_read",
    frame_release: ReleaseFn => c"hsb_error_frame_release",
    row_count: unsafe extern "C" fn(*const c_void) -> usize => c"hsb_row_column_count",
    row_statement: unsafe extern "C" fn(*const c_void) -> u32 => c"hsb_row_statement_id",
    row_type: unsafe extern "C" fn(*const c_void, usize, *mut c_int) -> c_int => c"hsb_row_storage_type",
    row_i64: unsafe extern "C" fn(*const c_void, usize, *mut i64, *mut DecodeFacts) -> c_int => c"hsb_row_read_i64",
    row_text: unsafe extern "C" fn(*const c_void, usize, *mut TextView, *mut DecodeFacts) -> c_int => c"hsb_row_read_text_bytes",
    row_release: ReleaseFn => c"hsb_row_release",
    abi_probe: unsafe extern "C" fn(u32) -> u64 => c"hsb_rust_consumer_abi",
    import_probe: unsafe extern "C" fn(u32) -> *mut c_void => c"hsb_rust_consumer_import"
}

impl Api {
    pub fn check_layout(&self) -> Result<(), BoundaryError> {
        let actual_rust = [
            1,
            size_of::<Expected>() as u64,
            size_of::<ResultSnapshot>() as u64,
            std::mem::offset_of!(ResultSnapshot, state) as u64,
            std::mem::offset_of!(ResultSnapshot, failed_bind_index) as u64,
            size_of::<BindValue>() as u64,
            std::mem::offset_of!(BindValue, integer) as u64,
            size_of::<DecodeFacts>() as u64,
            size_of::<ErrorView>() as u64,
            std::mem::offset_of!(ErrorView, message) as u64,
            size_of::<TextView>() as u64,
            size_of::<c_int>() as u64,
            size_of::<usize>() as u64,
            size_of::<DurableOpenFacts>() as u64,
            std::mem::offset_of!(DurableOpenFacts, accepted_pending_state) as u64,
            std::mem::offset_of!(DurableOpenFacts, open_flags) as u64,
            std::mem::offset_of!(DurableOpenFacts, first_failure_stage) as u64,
            std::mem::offset_of!(DurableOpenFacts, configuration_calls_succeeded) as u64,
            size_of::<InsertObservationFacts>() as u64,
            std::mem::offset_of!(InsertObservationFacts, last_insert_rowid) as u64,
            std::mem::offset_of!(InsertObservationFacts, changes) as u64,
            std::mem::offset_of!(InsertObservationFacts, accepted_pending_state) as u64,
        ];
        for (index, expected) in actual_rust.into_iter().enumerate() {
            // The probe has a fixed u32 -> u64 ABI, before other C structs cross.
            if unsafe { (self.abi_probe)(index as u32) } != expected {
                return Err(BoundaryError::Rejected(format!(
                    "C/Rust layout differs at {index}"
                )));
            }
        }
        if unsafe { (self.abi_probe)(22) } != u64::MAX {
            return Err(BoundaryError::Rejected(
                "unrecognized durable ABI probe extent".into(),
            ));
        }
        Ok(())
    }
}
