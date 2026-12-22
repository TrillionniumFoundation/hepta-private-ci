//! GNU-only detached loader namespace: SQLx's bundled provider is not a peer
//! in this namespace. No loader environment is silently removed or rewritten.

use std::ffi::CStr;
use std::ffi::CString;
use std::ffi::c_void;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::ptr::NonNull;

use sha2::Digest;
use sha2::Sha256;

use super::BoundaryError;

// The safe API cannot be authorized by a caller choosing an arbitrary library
// and its hash at runtime. Root pins the newly packaged image during this
// explicit feature's compilation, exactly as it pins the native link inputs.
const COMPILED_BRIDGE_SHA256: &str = env!("HIA_SQLITE_DURABLE_SESSION_BRIDGE_SHA256");
const ORIGINAL_SQLITE_SHA256: &str =
    "be040e540bd8ce74ec3d976834e98a2d7d0eed4b703b0cf3c0db964e92a35239";
const ORIGINAL_POLICY_SHA256: &str =
    "b1bd8223c97059789e7cc7ac0920f5d22ede6eced07cb8d2108142b827121c67";

/// Identities come from the same new packaging receipt, not the old C gate.
#[derive(Clone, Debug)]
pub struct Artifact {
    pub path: PathBuf,
    pub bytes: u64,
    pub sha256: [u8; 32],
}

#[derive(Clone, Debug)]
pub struct Artifacts {
    pub bridge: Artifact,
    pub sqlite: Artifact,
    pub policy: Artifact,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LinkObservation {
    pub namespace_id: i64,
    pub import_owners: Vec<(String, PathBuf)>,
}

struct CheckedFile {
    expected: Artifact,
    file: File,
    stat: (u64, u64, u64, i64, i64, i64, i64),
}

impl CheckedFile {
    fn open(expected: &Artifact) -> Result<Self, BoundaryError> {
        if !expected.path.is_absolute() || expected.path.canonicalize()? != expected.path {
            return Err(BoundaryError::Rejected(
                "artifact path must be canonical and absolute".into(),
            ));
        }
        let file = File::options()
            .read(true)
            .custom_flags(libc::O_NOFOLLOW)
            .open(&expected.path)?;
        let metadata = file.metadata()?;
        if !metadata.is_file() || metadata.nlink() != 1 || metadata.len() != expected.bytes {
            return Err(BoundaryError::Rejected(
                "artifact regular-file identity differs".into(),
            ));
        }
        let stat = (
            metadata.dev(),
            metadata.ino(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        );
        let mut checked = Self {
            expected: expected.clone(),
            file,
            stat,
        };
        checked.verify()?;
        Ok(checked)
    }

    fn verify(&mut self) -> Result<(), BoundaryError> {
        let metadata = self.file.metadata()?;
        let path_metadata = std::fs::symlink_metadata(&self.expected.path)?;
        let stat = (
            metadata.dev(),
            metadata.ino(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        );
        if stat != self.stat
            || !path_metadata.is_file()
            || path_metadata.dev() != metadata.dev()
            || path_metadata.ino() != metadata.ino()
        {
            return Err(BoundaryError::Rejected(
                "artifact changed while held".into(),
            ));
        }
        self.file.seek(SeekFrom::Start(0))?;
        let mut digest = Sha256::new();
        let mut buffer = [0_u8; 65536];
        loop {
            let count = self.file.read(&mut buffer)?;
            if count == 0 {
                break;
            }
            digest.update(&buffer[..count]);
        }
        let actual: [u8; 32] = digest.finalize().into();
        if actual != self.expected.sha256 {
            return Err(BoundaryError::Rejected("artifact SHA-256 differs".into()));
        }
        let after = self.file.metadata()?;
        if (
            after.dev(),
            after.ino(),
            after.len(),
            after.mtime(),
            after.mtime_nsec(),
            after.ctime(),
            after.ctime_nsec(),
        ) != self.stat
        {
            return Err(BoundaryError::Rejected(
                "artifact changed during hashing".into(),
            ));
        }
        Ok(())
    }
}

pub(super) struct Namespace {
    handle: NonNull<c_void>,
    files: [CheckedFile; 3],
    namespace_id: i64,
}

impl Namespace {
    pub fn open(artifacts: &Artifacts) -> Result<Self, BoundaryError> {
        for (artifact, admitted) in [
            (&artifacts.bridge, COMPILED_BRIDGE_SHA256),
            (&artifacts.sqlite, ORIGINAL_SQLITE_SHA256),
            (&artifacts.policy, ORIGINAL_POLICY_SHA256),
        ] {
            let actual = artifact
                .sha256
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect::<String>();
            if actual != admitted {
                return Err(BoundaryError::Rejected(
                    "artifact is not the image admitted at compilation".into(),
                ));
            }
        }
        for variable in ["LD_PRELOAD", "LD_AUDIT"] {
            if std::env::var_os(variable).is_some_and(|value| !value.is_empty()) {
                return Err(BoundaryError::Rejected(format!(
                    "nonempty inherited {variable} is unsupported"
                )));
            }
        }
        let files = [
            CheckedFile::open(&artifacts.bridge)?,
            CheckedFile::open(&artifacts.sqlite)?,
            CheckedFile::open(&artifacts.policy)?,
        ];
        let path = CString::new(artifacts.bridge.path.as_os_str().as_bytes())
            .map_err(|_| BoundaryError::Rejected("NUL in artifact path".into()))?;
        // LM_ID_NEWLM creates a different symbol namespace even when the Rust
        // executable already includes SQLx's original bundled sqlite3 symbols.
        let handle = unsafe {
            libc::dlmopen(
                libc::LM_ID_NEWLM,
                path.as_ptr(),
                libc::RTLD_NOW | libc::RTLD_LOCAL,
            )
        };
        let handle = NonNull::new(handle).ok_or_else(loader_error)?;
        let mut namespace = Self {
            handle,
            files,
            namespace_id: 0,
        };
        let mut lmid: libc::Lmid_t = 0;
        if unsafe {
            libc::dlinfo(
                handle.as_ptr(),
                libc::RTLD_DI_LMID,
                (&mut lmid as *mut libc::Lmid_t).cast(),
            )
        } != 0
            || lmid == libc::LM_ID_BASE
        {
            return Err(BoundaryError::Rejected(
                "a distinct GNU namespace was not created".into(),
            ));
        }
        namespace.namespace_id = lmid;
        namespace.verify_unchanged()?;
        Ok(namespace)
    }

    fn lookup(&self, symbol: &CStr) -> Result<*mut c_void, BoundaryError> {
        // Clear the per-thread loader error before the lookup.
        unsafe {
            libc::dlerror();
        }
        let address = unsafe { libc::dlsym(self.handle.as_ptr(), symbol.as_ptr()) };
        let error = unsafe { libc::dlerror() };
        if !error.is_null() || address.is_null() {
            return Err(BoundaryError::Rejected(format!(
                "missing admitted symbol {symbol:?}"
            )));
        }
        Ok(address)
    }

    fn owner(&self, address: *mut c_void, expected: &Path) -> Result<PathBuf, BoundaryError> {
        let mut info = std::mem::MaybeUninit::<libc::Dl_info>::uninit();
        if unsafe { libc::dladdr(address, info.as_mut_ptr()) } == 0 {
            return Err(BoundaryError::Rejected("symbol has no loaded owner".into()));
        }
        let info = unsafe { info.assume_init() };
        if info.dli_fname.is_null() {
            return Err(BoundaryError::Rejected("symbol owner has no path".into()));
        }
        let bytes = unsafe { CStr::from_ptr(info.dli_fname) }.to_bytes();
        let path = Path::new(std::ffi::OsStr::from_bytes(bytes)).canonicalize()?;
        if path != expected {
            return Err(BoundaryError::Rejected(format!(
                "symbol belongs to unadmitted image {path:?}"
            )));
        }
        Ok(path)
    }

    pub fn bridge_symbol(&self, symbol: &CStr) -> Result<*mut c_void, BoundaryError> {
        let address = self.lookup(symbol)?;
        self.owner(address, &self.files[0].expected.path)?;
        Ok(address)
    }

    pub fn check_imports(
        &self,
        probe: unsafe extern "C" fn(u32) -> *mut c_void,
    ) -> Result<LinkObservation, BoundaryError> {
        let sqlite = [
            c"sqlite3_bind_int64",
            c"sqlite3_bind_parameter_count",
            c"sqlite3_bind_text64",
            c"sqlite3_close",
            c"sqlite3_column_count",
            c"sqlite3_column_value",
            c"sqlite3_errmsg",
            c"sqlite3_exec",
            c"sqlite3_extended_errcode",
            c"sqlite3_finalize",
            c"sqlite3_get_autocommit",
            c"sqlite3_open_v2",
            c"sqlite3_prepare_v2",
            c"sqlite3_step",
            c"sqlite3_value_blob",
            c"sqlite3_value_bytes",
            c"sqlite3_value_dup",
            c"sqlite3_value_free",
            c"sqlite3_value_int64",
            c"sqlite3_value_type",
            c"sqlite3_last_insert_rowid",
            c"sqlite3_changes",
            c"sqlite3_extended_result_codes",
            c"sqlite3_busy_timeout",
        ];
        let mut import_owners = Vec::new();
        for (index, symbol) in sqlite
            .into_iter()
            .chain([c"sqlite_resource_state"])
            .enumerate()
        {
            let address = self.lookup(symbol)?;
            if unsafe { probe(index as u32) } != address {
                return Err(BoundaryError::Rejected(format!(
                    "bridge relocation disagrees for {symbol:?}"
                )));
            }
            let expected = if index == 24 {
                &self.files[2].expected.path
            } else {
                &self.files[1].expected.path
            };
            import_owners.push((
                symbol.to_string_lossy().into_owned(),
                self.owner(address, expected)?,
            ));
        }
        if !unsafe {
            probe(/*index*/ 25)
        }
        .is_null()
        {
            return Err(BoundaryError::Rejected(
                "unrecognized import probe version".into(),
            ));
        }
        Ok(LinkObservation {
            namespace_id: self.namespace_id,
            import_owners,
        })
    }

    pub fn verify_unchanged(&mut self) -> Result<(), BoundaryError> {
        for file in &mut self.files {
            file.verify()?;
        }
        Ok(())
    }
}

impl Drop for Namespace {
    fn drop(&mut self) {
        // Called only after every safe session/row has released its Rc. An
        // unresolved session deliberately pins its namespace instead.
        unsafe {
            libc::dlclose(self.handle.as_ptr());
        }
    }
}

fn loader_error() -> BoundaryError {
    let error = unsafe { libc::dlerror() };
    let detail = if error.is_null() {
        "no loader detail".into()
    } else {
        unsafe { CStr::from_ptr(error) }
            .to_string_lossy()
            .into_owned()
    };
    BoundaryError::Rejected(format!("GNU loader failed: {detail}"))
}
