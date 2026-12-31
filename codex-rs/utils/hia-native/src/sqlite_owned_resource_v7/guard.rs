use std::ffi::c_void;
use std::mem;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

/// The same monotonic commit permission shared by every writer in the current
/// store generation. Implementations must read that live permission and must
/// permanently close it in `fence_unknown`; neither method grants authority.
///
/// These callbacks run synchronously on the SQLite owner thread, including
/// inside its commit hook. They must not reenter SQLite or wait for that owner.
/// Resource bundles may retain OpenGuard, task and owner-lock lifetimes here;
/// a caller's unique transaction attempt must independently survive until ACK.
pub trait ResourceGuard {
    fn commit_allowed(&self) -> bool;
    fn fence_unknown(&self);
}

fn boundary(call: impl FnOnce() -> i32) -> i32 {
    match catch_unwind(AssertUnwindSafe(call)) {
        Ok(result) => result,
        Err(payload) => {
            // A custom panic payload can itself panic on drop. Retaining it
            // prevents a second unwind from escaping this extern-C boundary.
            mem::forget(payload);
            -1
        }
    }
}

/// # Safety
/// `context` must point to the exact stable live Box<G> created by this module.
pub(super) unsafe extern "C" fn allowed<G: ResourceGuard>(context: *mut c_void) -> i32 {
    if context.is_null() {
        return -1;
    }
    boundary(|| {
        // SAFETY: guarded creation pairs this monomorphized callback with G.
        let guard = unsafe { &*context.cast::<G>() };
        i32::from(guard.commit_allowed())
    })
}

/// # Safety
/// Same stable live Box<G> contract as `allowed`.
pub(super) unsafe extern "C" fn fence<G: ResourceGuard>(context: *mut c_void) -> i32 {
    if context.is_null() {
        return -1;
    }
    boundary(|| {
        // SAFETY: guarded creation pairs this monomorphized callback with G.
        let guard = unsafe { &*context.cast::<G>() };
        guard.fence_unknown();
        if guard.commit_allowed() { -1 } else { 1 }
    })
}
