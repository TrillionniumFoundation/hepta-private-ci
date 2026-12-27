use std::fmt;
use std::path::Path;
use std::ptr;

use super::BoundaryError;
use super::LocalHandle;
use super::ResourceGuard;
use super::RetainedFiles;
use super::Session;
use super::checked;
use super::ffi;
use super::files::FileBindingError;
use super::files::Files;
use super::guard;
use super::retirement;
use super::validate_abi;

/// A rejected creation returns the original guard only after file release is
/// confirmed. A failed release fences and retains it with the native binding.
pub enum BoundStartFailure<G: ResourceGuard + 'static> {
    Released {
        error: FileBindingError,
        guard: G,
    },
    Retained {
        error: FileBindingError,
        resource: RetainedFiles<G>,
    },
}

impl<G: ResourceGuard + 'static> fmt::Debug for BoundStartFailure<G> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Released { error, .. } => f.debug_tuple("Released").field(error).finish(),
            Self::Retained { error, resource } => f
                .debug_struct("Retained")
                .field("error", error)
                .field("resource", resource)
                .finish(),
        }
    }
}

impl<G: ResourceGuard + 'static> Session<G> {
    /// Create a physically bound owner for an already quiesced database.
    ///
    /// The higher owner must have closed every same-process SQLx/SQLite
    /// connection to this database and blocked their new acquisition. That
    /// actual drain, immutable recovery cut and authority check are separate
    /// obligations; neither the tags nor this safe resource constructor prove
    /// them. Retained writer/OpenGuard/task resources belong in `guard`.
    ///
    /// Native reserves all roles before opening any descriptor. Rust never
    /// opens, borrows or drops a database File before that admission. A race
    /// after open returns a fenced, owned incident with a retryable release.
    /// Dropping that incident queues it on this thread; abandoning the thread
    /// with unresolved resources creates an explicit permanent process HOLD.
    pub fn create_bound_guarded(
        path: &Path,
        owner: [u64; 2],
        database: [u64; 2],
        guard: G,
    ) -> Result<Self, BoundStartFailure<G>> {
        if let Err(error) = validate_abi() {
            return Err(BoundStartFailure::Released {
                error: FileBindingError::Boundary(error),
                guard,
            });
        }
        let Some(filename) = path.to_str().filter(|_| path.is_absolute()) else {
            return Err(BoundStartFailure::Released {
                error: FileBindingError::InvalidPath,
                guard,
            });
        };
        let mut guard = Box::new(guard);
        let context = (&raw mut *guard).cast();
        // SAFETY: this typed, stable context outlives every callback. Check
        // permission before opening anything; native OPEN/BEGIN check again.
        let permission = unsafe { guard::allowed::<G>(context) };
        if permission != 1 {
            return Err(BoundStartFailure::Released {
                error: FileBindingError::Boundary(BoundaryError(if permission == 0 {
                    -5
                } else {
                    -6
                })),
                guard: *guard,
            });
        }
        let files = match Files::open(path) {
            Ok(files) => files,
            Err((error, None)) => {
                return Err(BoundStartFailure::Released {
                    error,
                    guard: *guard,
                });
            }
            Err((error, Some(files))) => {
                return Err(BoundStartFailure::Retained {
                    error,
                    resource: RetainedFiles::new(files, guard),
                });
            }
        };
        let mut pointer = ptr::null_mut();
        // SAFETY: C accepts this exact binding only on success and only then
        // borrows the stable context. Failed creation has no SQLite effect.
        let status = unsafe {
            ffi::hso7_create_bound_guarded(
                filename.as_ptr(),
                filename.len(),
                owner.as_ptr(),
                database.as_ptr(),
                files.0.pointer.as_ptr(),
                context,
                guard::allowed::<G>,
                guard::fence::<G>,
                &mut pointer,
            )
        };
        if let Err(error) = checked(status) {
            return Err(BoundStartFailure::Retained {
                error: FileBindingError::Boundary(error),
                resource: RetainedFiles::new(files, guard),
            });
        }
        let Some(handle) = LocalHandle::new(pointer) else {
            // An invalid success cannot justify releasing a possibly attached
            // binding or its stable callback context. Retain both explicitly.
            return Err(BoundStartFailure::Retained {
                error: FileBindingError::Boundary(BoundaryError(-6)),
                resource: RetainedFiles::new(files, guard),
            });
        };
        // `files` is now owned by C; its Rust handle has no implicit close.
        Ok(Self {
            handle: Some(handle),
            guard: Some(guard),
            fence: Some(guard::fence::<G>),
            retain: Some(retirement::retain_session::<G>),
        })
    }
}
