use std::cell::Cell;
use std::cell::RefCell;
use std::fmt;
use std::mem;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use super::BoundaryError;
use super::LocalHandle;
use super::ResourceGuard;
use super::checked;
use super::ffi;
use super::files::Files;
use super::guard;

static PERMANENT_HOLDS: AtomicUsize = AtomicUsize::new(0);

thread_local! {
    static PENDING: RefCell<Vec<Box<dyn PendingResource>>> = RefCell::new(Vec::new());
    static IN_PROGRESS: Cell<bool> = const { Cell::new(false) };
}

struct ReleasePass;

impl ReleasePass {
    fn enter() -> Option<Self> {
        match IN_PROGRESS.try_with(|active| active.replace(true)) {
            Ok(false) => Some(Self),
            Ok(true) | Err(_) => None,
        }
    }
}

impl Drop for ReleasePass {
    fn drop(&mut self) {
        let _ = IN_PROGRESS.try_with(|active| active.set(false));
    }
}

#[derive(Clone, Copy)]
enum Kind {
    Files,
    Session,
}

trait PendingResource {
    fn retry(&mut self) -> Result<(), BoundaryError>;
}

struct Pending<G: ResourceGuard + 'static> {
    handle: Option<LocalHandle>,
    guard: Option<Box<G>>,
    kind: Kind,
    last_error: Option<BoundaryError>,
}

impl<G: ResourceGuard + 'static> Pending<G> {
    fn fence(&mut self) -> Result<(), BoundaryError> {
        let Some(guard) = self.guard.as_mut() else {
            return Err(BoundaryError(-6));
        };
        // SAFETY: the exact typed Box is stable and remains owned here.
        // The callback catches panic and checks the same gate stayed closed.
        if unsafe { guard::fence::<G>((&raw mut **guard).cast()) } == 1 {
            Ok(())
        } else {
            Err(BoundaryError(-5))
        }
    }

    fn destroy(&mut self) -> Result<(), BoundaryError> {
        self.fence()?;
        let Some(handle) = self.handle.as_ref() else {
            return Ok(());
        };
        // SAFETY: this owner-thread value retains the exact live resource.
        // These are release checks, not implicit rollback, close or result ACK.
        let status = unsafe {
            match self.kind {
                Kind::Files => ffi::hso7_files_destroy(handle.pointer.as_ptr()),
                Kind::Session => ffi::hso7_destroy(handle.pointer.as_ptr()),
            }
        };
        checked(status)?;
        self.handle = None;
        Ok(())
    }
}

impl<G: ResourceGuard + 'static> PendingResource for Pending<G> {
    fn retry(&mut self) -> Result<(), BoundaryError> {
        let result = self.destroy();
        self.last_error = result.as_ref().err().copied();
        if result.is_ok() {
            // Only confirmed native release permits the real guard to drop.
            self.guard = None;
        }
        result
    }
}

struct ExitHold<G> {
    _handle: LocalHandle,
    _guard: Option<Box<G>>,
}

impl<G: ResourceGuard + 'static> Drop for Pending<G> {
    fn drop(&mut self) {
        if self.handle.is_none() {
            return;
        }
        let _ = self.fence();
        if let Some(handle) = self.handle.take() {
            // TLS teardown (or a reentrant/unavailable queue) cannot move this
            // !Send SQLite resource to another thread. Keep both the native
            // handle and its original Box, permanently, instead of releasing
            // either or claiming recovery. The process-wide counter prevents
            // any later empty-thread queue from being reported as drained.
            let hold = Box::new(ExitHold {
                _handle: handle,
                _guard: self.guard.take(),
            });
            let _held_until_process_exit = Box::into_raw(hold);
            PERMANENT_HOLDS.fetch_add(1, Ordering::SeqCst);
        }
    }
}

fn enqueue(entry: Box<dyn PendingResource>) {
    let mut entry = Some(entry);
    let _ = PENDING.try_with(|queue| {
        if let Ok(mut queue) = queue.try_borrow_mut()
            && let Some(entry) = entry.take()
        {
            queue.push(entry);
        }
    });
    // If TLS is already being destroyed, Pending::drop records a permanent
    // hold with the complete handle + guard. It never drops the live guard.
    drop(entry);
}

/// Result of one bounded owner-thread release pass. No SQL effect or result
/// ACK is manufactured. BUSY and UNKNOWN remain explicit pending resources.
#[derive(Debug)]
pub struct RetirementStatus {
    pub pending: usize,
    pub errors: Vec<BoundaryError>,
    pub thread_unavailable: bool,
    pub permanent_holds: usize,
}

impl RetirementStatus {
    /// Only the dropped-resource queue is covered. Caller-owned Session and
    /// RetainedFiles values still require their own explicit release ACK.
    pub fn queue_is_drained(&self) -> bool {
        self.pending == 0
            && self.errors.is_empty()
            && !self.thread_unavailable
            && self.permanent_holds == 0
    }
}

/// Retry previously dropped resources on their creating thread. The higher
/// owner must keep that thread and its OpenGuard/task alive until this reports
/// drained. Exiting the thread with pending resources creates a permanent
/// process-lifetime HOLD; it is not a recoverable close or a successful drain.
pub fn retry_retained_resources() -> RetirementStatus {
    let mut status = RetirementStatus {
        pending: 0,
        errors: Vec::new(),
        thread_unavailable: false,
        permanent_holds: PERMANENT_HOLDS.load(Ordering::SeqCst),
    };
    // The moved batch remains owned by this pass even while the RefCell is
    // unlocked for callbacks. Reentrant fence/guard destructors must not see
    // its temporarily empty queue as drained. RAII also covers unwinding.
    let Some(pass) = ReleasePass::enter() else {
        status.thread_unavailable = true;
        return status;
    };
    let pending = PENDING.try_with(|queue| queue.try_borrow_mut().map(|mut q| mem::take(&mut *q)));
    let Ok(Ok(pending)) = pending else {
        status.thread_unavailable = true;
        return status;
    };
    for mut entry in pending {
        if let Err(error) = entry.retry() {
            status.errors.push(error);
            enqueue(entry);
        }
    }
    match PENDING.try_with(|queue| queue.try_borrow().map(|q| q.len())) {
        Ok(Ok(count)) => status.pending = count,
        _ => status.thread_unavailable = true,
    }
    status.permanent_holds = PERMANENT_HOLDS.load(Ordering::SeqCst);
    drop(pass);
    status
}

/// A failed construction which still owns native descriptors and the exact
/// lifetime/gate guard. A BUSY retry returns this value, never a bare error.
#[must_use = "release the retained binding explicitly, or preserve its reported HOLD"]
pub struct RetainedFiles<G: ResourceGuard + 'static> {
    pending: Option<Pending<G>>,
}

#[must_use = "the failed release still owns the original binding and guard"]
pub struct FileReleaseFailure<G: ResourceGuard + 'static> {
    pub error: BoundaryError,
    pub retained: RetainedFiles<G>,
}

impl<G: ResourceGuard + 'static> fmt::Debug for RetainedFiles<G> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("RetainedFiles")
            .field("retains_resource", &self.pending.is_some())
            .field(
                "last_error",
                &self.pending.as_ref().and_then(|p| p.last_error),
            )
            .finish_non_exhaustive()
    }
}

impl<G: ResourceGuard + 'static> fmt::Debug for FileReleaseFailure<G> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("FileReleaseFailure")
            .field("error", &self.error)
            .field("retained", &self.retained)
            .finish()
    }
}

impl<G: ResourceGuard + 'static> RetainedFiles<G> {
    pub(super) fn new(files: Files, guard: Box<G>) -> Self {
        let mut pending = Pending {
            handle: Some(files.0),
            guard: Some(guard),
            kind: Kind::Files,
            last_error: None,
        };
        pending.last_error = pending.fence().err();
        Self {
            pending: Some(pending),
        }
    }

    pub fn try_release(mut self) -> Result<G, FileReleaseFailure<G>> {
        let Some(pending) = self.pending.as_mut() else {
            return Err(FileReleaseFailure {
                error: BoundaryError(-6),
                retained: self,
            });
        };
        if let Err(error) = pending.destroy() {
            pending.last_error = Some(error);
            return Err(FileReleaseFailure {
                error,
                retained: self,
            });
        }
        match pending.guard.take() {
            Some(guard) => {
                self.pending = None;
                Ok(*guard)
            }
            None => Err(FileReleaseFailure {
                error: BoundaryError(-6),
                retained: self,
            }),
        }
    }
}

impl<G: ResourceGuard + 'static> Drop for RetainedFiles<G> {
    fn drop(&mut self) {
        if let Some(mut pending) = self.pending.take()
            && pending.handle.is_some()
            && let Err(error) = pending.destroy()
        {
            pending.last_error = Some(error);
            enqueue(Box::new(pending));
        }
    }
}

pub(super) fn retain_session<G: ResourceGuard + 'static>(handle: LocalHandle, guard: Box<G>) {
    let mut pending = Pending {
        handle: Some(handle),
        guard: Some(guard),
        kind: Kind::Session,
        last_error: None,
    };
    pending.last_error = pending.fence().err();
    // The Session destructor has just received a negative release ACK.
    // Preserve it directly; do not invent a second close/settlement attempt.
    enqueue(Box::new(pending));
}
