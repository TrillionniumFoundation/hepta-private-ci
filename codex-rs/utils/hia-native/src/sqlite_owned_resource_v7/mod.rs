//! Safe, distinct v7 resource boundary for a later owned production adapter.
//!
//! This module neither admits a native artifact nor grants writer authority.
//! The build must already bind the exact independently produced v7 library.
//! `Session<G>` retains the real caller-supplied lifetime/authority guard. Only
//! confirmed destruction returns it; dropping an unresolved session retains
//! both the native resource and that guard. This is not UNKNOWN recovery.
//!
//! All native connection/statement calls stay on the creating OS thread. Only
//! the separate reference-counted cancellation token crosses threads. Detached
//! observations are immutable and never implicitly acknowledge a transaction.

#![deny(unsafe_op_in_unsafe_fn)]

use std::ffi::CStr;
use std::ffi::c_void;
use std::marker::PhantomData;
use std::mem::MaybeUninit;
use std::ptr::NonNull;
use std::rc::Rc;

mod bound_session;
mod ffi;
mod files;
mod guard;
mod observation;
mod profile;
mod retirement;
mod session;

pub use bound_session::BoundStartFailure;
pub use ffi::Expected;
pub use ffi::FileObservation;
pub use ffi::FileResult;
pub use ffi::Snapshot;
pub use ffi::Transition;
pub use files::FileBindingError;
pub use guard::ResourceGuard;
pub use observation::Cell;
pub use observation::Effect;
pub use observation::ErrorFrame;
pub use observation::Outcome;
pub use observation::Row;
pub use profile::ProfileError;
pub use profile::ProfileField;
pub use profile::ProfileReadback;
pub use retirement::FileReleaseFailure;
pub use retirement::RetainedFiles;
pub use retirement::RetirementStatus;
pub use retirement::retry_retained_resources;
pub use session::BeginMode;
pub use session::Bind;
pub use session::DestroyFailure;
pub use session::Session;
#[cfg(test)]
pub use session::StartFailure;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct BoundaryError(pub i32);

pub(crate) fn checked(status: i32) -> Result<(), BoundaryError> {
    if status == 0 {
        Ok(())
    } else {
        Err(BoundaryError(status))
    }
}

pub fn validate_abi() -> Result<(), BoundaryError> {
    let expected = [
        7,
        std::mem::size_of::<Expected>() as u64,
        std::mem::size_of::<Snapshot>() as u64,
        std::mem::offset_of!(Snapshot, policy) as u64,
        std::mem::size_of::<ffi::Bind>() as u64,
        std::mem::size_of::<ffi::Cell>() as u64,
        std::mem::size_of::<ffi::ErrorView>() as u64,
        std::mem::size_of::<*mut c_void>() as u64,
        std::mem::size_of::<usize>() as u64,
        std::mem::size_of::<i32>() as u64,
        208,
        152,
        128,
        10,
        u64::MAX,
    ];
    for (index, value) in expected.into_iter().enumerate() {
        // SAFETY: pure exported ABI probe from the separately admitted library.
        if unsafe { ffi::hso7_abi_probe(index as u32) } != value {
            return Err(BoundaryError(-6));
        }
    }
    // SAFETY: SQLite returns an immutable static, terminated version string.
    let version = unsafe { ffi::hso7_sqlite_version() };
    if version.is_null() || unsafe { CStr::from_ptr(version) }.to_bytes() != b"3.54.1" {
        return Err(BoundaryError(-6));
    }
    Ok(())
}

/// # Safety
/// A zero callback status must mean every field of the exact ABI `T` was written.
pub(crate) unsafe fn read_value<T>(call: impl FnOnce(*mut T) -> i32) -> Result<T, BoundaryError> {
    let mut output = MaybeUninit::uninit();
    checked(call(output.as_mut_ptr()))?;
    // SAFETY: guaranteed by the matching C success-returning API at each caller.
    Ok(unsafe { output.assume_init() })
}

pub(crate) struct LocalHandle {
    pub pointer: NonNull<c_void>,
    pub local: PhantomData<Rc<()>>,
}

impl LocalHandle {
    pub fn new(pointer: *mut c_void) -> Option<Self> {
        NonNull::new(pointer).map(|pointer| Self {
            pointer,
            local: PhantomData,
        })
    }
}

/// The C token exposes only atomic request/refcount operations. It cannot
/// reach SQLite, release a session, reset cancellation, or grant authority.
pub struct Cancellation(NonNull<c_void>);

// SAFETY: all token operations are C11 atomic; each wrapper owns one reference.
// The native session retains an additional reference before accepting BEGIN.
unsafe impl Send for Cancellation {}
unsafe impl Sync for Cancellation {}

impl Cancellation {
    pub fn new() -> Result<Self, BoundaryError> {
        validate_abi()?;
        let mut raw = std::ptr::null_mut();
        // SAFETY: output points to writable pointer storage for this call.
        checked(unsafe { ffi::hso7_cancel_create(&mut raw) })?;
        NonNull::new(raw).map(Self).ok_or(BoundaryError(-6))
    }

    pub fn try_clone(&self) -> Result<Self, BoundaryError> {
        // SAFETY: self retains the pointer while atomically acquiring a ref.
        checked(unsafe { ffi::hso7_cancel_retain(self.0.as_ptr()) })?;
        Ok(Self(self.0))
    }

    pub fn request(&self) {
        // SAFETY: this retained token supports atomic requests on any thread.
        unsafe { ffi::hso7_cancel_request(self.0.as_ptr()) };
    }
}

impl Drop for Cancellation {
    fn drop(&mut self) {
        // SAFETY: exactly this wrapper's reference is released, once.
        unsafe { ffi::hso7_cancel_release(self.0.as_ptr()) };
    }
}

#[cfg(test)]
#[path = "resource_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "guarded_resource_tests.rs"]
mod guarded_tests;

#[cfg(test)]
#[path = "bound_resource_tests.rs"]
mod bound_tests;

#[cfg(test)]
#[path = "profile_tests.rs"]
mod profile_tests;
