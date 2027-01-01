use std::path::Path;
use std::ptr;

use super::BoundaryError;
use super::LocalHandle;
use super::ffi;

#[derive(Debug)]
pub enum FileBindingError {
    InvalidPath,
    Native(i32),
    Boundary(BoundaryError),
}

pub(super) struct Files(pub(super) LocalHandle);

impl Files {
    /// Native admission precedes opening any fresh description. Rust never
    /// opens or borrows a File/fd before that admission.
    /// This is active identity, not an immutable-content or authority proof.
    /// The higher owner must first quiesce every same-process SQLite library
    /// using this database and prevent new admission throughout this lifetime.
    pub(super) fn open(path: &Path) -> Result<Self, (FileBindingError, Option<Self>)> {
        let expected = [
            7,
            std::mem::size_of::<ffi::FileObservation>() as u64,
            std::mem::size_of::<ffi::FileResult>() as u64,
            std::mem::offset_of!(ffi::FileResult, before) as u64,
            std::mem::offset_of!(ffi::FileResult, after) as u64,
            std::mem::size_of::<u32>() as u64,
            4,
            u64::MAX,
        ];
        for (index, value) in expected.into_iter().enumerate() {
            // SAFETY: exact read-only file-layout probe from the admitted ABI.
            if unsafe { ffi::hso7_files_abi_probe(index as u32) } != value {
                return Err((FileBindingError::Boundary(BoundaryError(-6)), None));
            }
        }
        let filename = path
            .to_str()
            .filter(|_| path.is_absolute())
            .ok_or((FileBindingError::InvalidPath, None))?;
        let mut pointer = ptr::null_mut();
        // SAFETY: only the native owner opens descriptions. Its registry is
        // held before every DB/sidecar open. A post-open race returns the live
        // incident even on failure; this wrapper must not discard that handle.
        let status =
            unsafe { ffi::hso7_files_open_owned(filename.as_ptr(), filename.len(), &mut pointer) };
        let handle = LocalHandle::new(pointer).map(Self);
        if status != 0 {
            return Err((FileBindingError::Native(status), handle));
        }
        handle.ok_or((FileBindingError::Boundary(BoundaryError(-6)), None))
    }
}
