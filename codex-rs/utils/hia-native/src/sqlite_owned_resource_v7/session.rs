use std::ffi::c_void;
use std::fmt;
use std::mem;
use std::num::NonZeroU64;
#[cfg(test)]
use std::path::Path;
use std::ptr;

use super::BoundaryError;
use super::Cancellation;
use super::Expected;
use super::LocalHandle;
use super::Outcome;
#[cfg(test)]
use super::ResourceGuard;
use super::checked;
use super::ffi;
#[cfg(test)]
use super::guard;
use super::read_value;
#[cfg(test)]
use super::validate_abi;

pub enum Bind<'input> {
    Text(&'input [u8]),
    Integer(i64),
}

pub enum BeginMode {
    Immediate,
    Deferred,
}

/// Actual lifetime guards belong inside this value, not in an independently
/// dropped caller future. The creating thread alone owns all SQLite calls.
#[must_use = "explicit close and recipient ACK are required before guard release"]
pub struct Session<G> {
    pub(super) handle: Option<LocalHandle>,
    pub(super) guard: Option<Box<G>>,
    pub(super) fence: Option<unsafe extern "C" fn(*mut c_void) -> i32>,
    pub(super) retain: Option<fn(LocalHandle, Box<G>)>,
}

#[cfg(test)]
pub struct StartFailure<G> {
    pub error: BoundaryError,
    pub guard: G,
}

#[must_use = "the failed destroy still owns its session and original guard"]
pub struct DestroyFailure<G> {
    pub error: BoundaryError,
    pub session: Session<G>,
}

impl<G> fmt::Debug for Session<G> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Session")
            .field("retains_native", &self.handle.is_some())
            .field("retains_guard", &self.guard.is_some())
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
impl<G> fmt::Debug for StartFailure<G> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("StartFailure")
            .field("error", &self.error)
            .finish_non_exhaustive()
    }
}

impl<G> fmt::Debug for DestroyFailure<G> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("DestroyFailure")
            .field("error", &self.error)
            .field("session", &self.session)
            .finish_non_exhaustive()
    }
}

impl<G> Session<G> {
    /// Pure resource creation. The owner/database tags correlate requests;
    /// they do not prove authority, immutable-file identity, or global fence.
    #[cfg(test)]
    pub fn create(
        path: &Path,
        owner: [u64; 2],
        database: [u64; 2],
        guard: G,
    ) -> Result<Self, StartFailure<G>> {
        if let Err(error) = validate_abi() {
            return Err(StartFailure { error, guard });
        }
        let Some(filename) = path.to_str().filter(|_| path.is_absolute()) else {
            return Err(StartFailure {
                error: BoundaryError(-1),
                guard,
            });
        };
        let mut raw = ptr::null_mut();
        // SAFETY: all slices and output storage remain live for this call;
        // the C creator copies the exact filename and correlating tags.
        let status = unsafe {
            ffi::hso7_create(
                filename.as_ptr(),
                filename.len(),
                owner.as_ptr(),
                database.as_ptr(),
                &mut raw,
            )
        };
        if let Err(error) = checked(status) {
            return Err(StartFailure { error, guard });
        }
        let Some(handle) = LocalHandle::new(raw) else {
            return Err(StartFailure {
                error: BoundaryError(-6),
                guard,
            });
        };
        Ok(Self {
            handle: Some(handle),
            guard: Some(Box::new(guard)),
            fence: None,
            retain: None,
        })
    }

    fn pointer(&self) -> Result<*mut c_void, BoundaryError> {
        self.handle
            .as_ref()
            .map(|h| h.pointer.as_ptr())
            .ok_or(BoundaryError(-6))
    }

    pub fn expected(&self) -> Result<Expected, BoundaryError> {
        let session = self.pointer()?;
        // SAFETY: exact ABI output and the live session stays on its owner thread.
        unsafe { read_value(|out| ffi::hso7_expected_now(session, out)) }
    }

    pub(super) fn effect(
        &mut self,
        call: impl FnOnce(*mut c_void, *const Expected, *mut *mut c_void, *mut *mut c_void) -> i32,
    ) -> Result<Outcome, BoundaryError> {
        let session = self.pointer()?;
        let expected = self.expected()?;
        let mut effect = ptr::null_mut();
        let mut row = ptr::null_mut();
        // Both pointers are retained even for a native error status. Dropping
        // an error frame is not an ACK and cannot release this session's guard.
        let status = call(session, &expected, &mut effect, &mut row);
        Ok(Outcome::new(status, effect, row))
    }

    pub fn open(&mut self) -> Result<Outcome, BoundaryError> {
        // SAFETY: effect supplies the live session, exact expected and output.
        self.effect(|s, e, out, _| unsafe { ffi::hso7_open(s, e, out) })
    }

    pub fn begin(
        &mut self,
        operation: NonZeroU64,
        mode: BeginMode,
        cancel: &Cancellation,
    ) -> Result<Outcome, BoundaryError> {
        // SAFETY: cancel remains retained during this call; accepted BEGIN
        // acquires an independent C reference before exposing a transaction.
        self.effect(|s, e, out, _| unsafe {
            ffi::hso7_begin(
                s,
                e,
                operation.get(),
                i32::from(matches!(mode, BeginMode::Deferred)),
                cancel.0.as_ptr(),
                out,
            )
        })
    }

    pub fn prepare(
        &mut self,
        statement: u32,
        binds: &[Bind<'_>],
    ) -> Result<Outcome, BoundaryError> {
        // The largest fixed statement has thirteen parameters. Allocate no
        // host vector between preparing the call and receiving its effect.
        if binds.len() > 13 {
            return Err(BoundaryError(-1));
        }
        let empty = ffi::Bind {
            kind: 0,
            text: ptr::null(),
            text_bytes: 0,
            integer: 0,
        };
        let mut raw = [empty; 13];
        for (target, value) in raw.iter_mut().zip(binds) {
            *target = match value {
                Bind::Text(text) => ffi::Bind {
                    kind: 1,
                    text: text.as_ptr(),
                    text_bytes: text.len(),
                    integer: 0,
                },
                Bind::Integer(integer) => ffi::Bind {
                    kind: 2,
                    text: ptr::null(),
                    text_bytes: 0,
                    integer: *integer,
                },
            };
        }
        // SAFETY: every exact input span lives through synchronous SQLITE_TRANSIENT
        // binding. Native validates the statement ID and exact parameter count.
        self.effect(|s, e, out, _| unsafe {
            ffi::hso7_prepare(s, e, statement, raw.as_ptr(), binds.len(), out)
        })
    }

    pub fn step(&mut self) -> Result<Outcome, BoundaryError> {
        // SAFETY: both detached outputs are uniquely adopted by Outcome.
        self.effect(|s, e, out, row| unsafe { ffi::hso7_step(s, e, out, row) })
    }

    pub fn finalize(&mut self) -> Result<Outcome, BoundaryError> {
        // SAFETY: same exact on-thread session and output contract as open.
        self.effect(|s, e, out, _| unsafe { ffi::hso7_finalize(s, e, out) })
    }

    /// Submit the original body category/code. HIA selects the actual settlement;
    /// the caller must retain its typed business error alongside returned frames.
    pub fn finish(&mut self, error_kind: u64, error_code: u64) -> Result<Outcome, BoundaryError> {
        // SAFETY: native validates categories and retains each real SQLite ACK.
        self.effect(|s, e, out, _| unsafe { ffi::hso7_finish(s, e, error_kind, error_code, out) })
    }

    pub fn close(&mut self) -> Result<Outcome, BoundaryError> {
        // SAFETY: physical close is issued only by the native HIA state machine.
        self.effect(|s, e, out, _| unsafe { ffi::hso7_close(s, e, out) })
    }

    pub fn observe(&mut self) -> Result<Outcome, BoundaryError> {
        // SAFETY: native consumes the atomic cancellation bit on this owner thread.
        self.effect(|s, e, out, _| unsafe { ffi::hso7_observe(s, e, out) })
    }

    /// The actor may invoke this only after its actual result recipient ACK.
    /// The method itself does not create or prove that external delivery event.
    pub fn acknowledge_recipient(&mut self) -> Result<Outcome, BoundaryError> {
        // SAFETY: native rejects invalid phase/duplicate ACK and never clears fence.
        self.effect(|s, e, out, _| unsafe { ffi::hso7_acknowledge(s, e, out) })
    }

    pub fn try_destroy(mut self) -> Result<G, DestroyFailure<G>> {
        let pointer = match self.pointer() {
            Ok(pointer) => pointer,
            Err(error) => {
                return Err(DestroyFailure {
                    error,
                    session: self,
                });
            }
        };
        // SAFETY: C frees only after confirmed physical close and transaction ACK.
        // On every error it leaves the exact resource live and unchanged.
        let status = unsafe { ffi::hso7_destroy(pointer) };
        if let Err(error) = checked(status) {
            return Err(DestroyFailure {
                error,
                session: self,
            });
        }
        self.handle = None;
        match self.guard.take() {
            Some(guard) => Ok(*guard),
            None => Err(DestroyFailure {
                error: BoundaryError(-6),
                session: self,
            }),
        }
    }
}

#[cfg(test)]
impl<G: ResourceGuard> Session<G> {
    /// Bind the exact caller-supplied gate for all native admission and commit
    /// callbacks. The stable Box remains live even if this Rust value moves.
    /// This still requires separately admitted file identity and authority.
    pub fn create_guarded(
        path: &Path,
        owner: [u64; 2],
        database: [u64; 2],
        guard: G,
    ) -> Result<Self, StartFailure<G>> {
        if let Err(error) = validate_abi() {
            return Err(StartFailure { error, guard });
        }
        let Some(filename) = path.to_str().filter(|_| path.is_absolute()) else {
            return Err(StartFailure {
                error: BoundaryError(-1),
                guard,
            });
        };
        let mut guard = Box::new(guard);
        let mut raw = ptr::null_mut();
        // SAFETY: C copies inputs and stores these typed callbacks with the
        // stable live Box. It cannot retain that context on a failed create.
        let status = unsafe {
            ffi::hso7_create_guarded(
                filename.as_ptr(),
                filename.len(),
                owner.as_ptr(),
                database.as_ptr(),
                (&raw mut *guard).cast(),
                guard::allowed::<G>,
                guard::fence::<G>,
                &mut raw,
            )
        };
        if let Err(error) = checked(status) {
            return Err(StartFailure {
                error,
                guard: *guard,
            });
        }
        let Some(handle) = LocalHandle::new(raw) else {
            return Err(StartFailure {
                error: BoundaryError(-6),
                guard: *guard,
            });
        };
        Ok(Self {
            handle: Some(handle),
            guard: Some(guard),
            fence: Some(guard::fence::<G>),
            retain: None,
        })
    }
}

impl<G> Drop for Session<G> {
    fn drop(&mut self) {
        let destroyed = self.handle.as_ref().is_some_and(|handle| {
            // SAFETY: this is a non-mutating release check, never close_v2,
            // rollback, retry, or a fabricated successful resource settlement.
            unsafe { ffi::hso7_destroy(handle.pointer.as_ptr()) == 0 }
        });
        let handle = self.handle.take();
        if !destroyed && let Some(mut guard) = self.guard.take() {
            if let Some(fence) = self.fence {
                // SAFETY: guarded creation retains this stable Box until here.
                // The callback catches every unwind and verifies a closed gate.
                // Even a failed fence cannot justify releasing an unknown owner.
                unsafe { fence((&raw mut *guard).cast()) };
            }
            if let (Some(retain), Some(handle)) = (self.retain, handle) {
                // Bound production-facing resources keep an inspectable,
                // retryable owner-thread entry, including the native handle.
                retain(handle, guard);
                return;
            }
            // Legacy unbound constructors are qualification-only.
            // UNKNOWN or forgotten close must retain the real writer lock,
            // OpenGuard and tracked-task token rather than silently retire them.
            // A higher owner must preserve/report this incident; no recovery
            // or successful drain is inferred from this deliberate retention.
            mem::forget(guard);
        }
    }
}
