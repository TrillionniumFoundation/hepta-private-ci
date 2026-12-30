//! Same-handle credentials for the current versioned sandbox accounts.
//!
//! This owner protects credential bytes and account provenance. It grants no
//! filesystem launch qualification and never repairs or adopts uncertain state.
#[path = "credential_store_accounts.rs"]
mod accounts;
#[path = "credential_store_native.rs"]
mod native;
#[path = "credential_store_security.rs"]
mod security;

pub use accounts::local_private_sandbox_account_sid;
pub use accounts::local_private_sandbox_group_sid;
pub use accounts::require_private_accounts_absent;
pub(crate) use native::native_primary_user_name;
pub(crate) use native::require_primary_user_name;

use self::accounts::SecretText;
use self::accounts::validate_record;
use self::native::check;
use self::native::fail;
use self::native::trusted_sids;
use self::security::HomePresence;
use self::security::descriptor;
use self::security::object_state;
use self::security::open_directory;
use self::security::retain_local_home;
use self::security::verify_security;
use crate::setup::OFFLINE_USERNAME;
use crate::setup::ONLINE_USERNAME;
use crate::setup::SandboxNetworkIdentity;
use crate::setup::SandboxUsersFile;
use crate::setup::sandbox_secrets_dir;
use crate::setup::sandbox_users_path;
use crate::setup_error::SetupErrorCode;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::mem::size_of;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::FromRawHandle;
use std::path::Path;
use std::path::PathBuf;
use windows_sys::Win32::Foundation as foundation;
use windows_sys::Win32::Security as win_security;
use windows_sys::Win32::Storage::FileSystem as filesystem;

const MAX_SECRET_BYTES: u64 = 65_536;
const SANDBOX_USERS_GROUP: &str = "CodexSandboxUsers";

/// Retained directory and ancestor handles; no public path or raw-handle escape.
pub struct ProtectedCredentialStore {
    path: PathBuf,
    directory: File,
    parents: Vec<File>,
    trusted: [Vec<u32>; 3],
}

/// The original file handle and immutable bytes stay with the credential owner.
pub struct ProtectedCredentialFile {
    path: PathBuf,
    file: File,
    store: ProtectedCredentialStore,
    identity: [u32; 3],
    first_write_available: bool,
    snapshot: Option<Vec<u8>>,
    refused: bool,
}

pub enum ProtectedCredentialState {
    Existing(ProtectedCredentialFile),
    Vacant(ProtectedCredentialStore),
}

impl ProtectedCredentialStore {
    fn open(codex_home: &Path, real_user: Option<&str>, create: bool) -> Result<Option<Self>> {
        let presence = if create {
            HomePresence::Existing
        } else {
            HomePresence::AllowAbsent
        };
        let Some((home, parents)) = retain_local_home(codex_home, presence)? else {
            return Ok(None);
        };
        // Establish a local, non-reparse ancestor chain before any path-based
        // namespace check, and keep those original directory handles alive.
        crate::cap::require_fresh_filesystem_namespace(&home)?;
        let trusted = trusted_sids(real_user)?;
        let path = sandbox_secrets_dir(&home);
        let directory = match open_directory(&path) {
            Ok(file) => file,
            Err(error)
                if error
                    .downcast_ref::<std::io::Error>()
                    .is_some_and(|io| matches!(io.raw_os_error(), Some(2 | 3))) =>
            {
                if !create {
                    return Ok(None);
                }
                let descriptor = descriptor(&trusted, /*directory*/ true)?;
                let attributes = win_security::SECURITY_ATTRIBUTES {
                    nLength: size_of::<win_security::SECURITY_ATTRIBUTES>() as u32,
                    lpSecurityDescriptor: descriptor.0,
                    bInheritHandle: 0,
                };
                check(unsafe {
                    filesystem::CreateDirectoryW(to_wide(path.as_os_str()).as_ptr(), &attributes)
                })
                .context(
                    "create protected credential directory without adopting an existing object",
                )?;
                open_directory(&path)?
            }
            Err(error) => return Err(error),
        };
        verify_security(&directory, /*directory*/ true, &trusted)?;
        let store = Self {
            path,
            directory,
            parents,
            trusted,
        };
        store.verify()?;
        Ok(Some(store))
    }

    fn verify(&self) -> Result<()> {
        ensure!(
            !self.parents.is_empty(),
            "credential ancestor custody was lost"
        );
        for parent in &self.parents {
            object_state(parent, /*directory*/ true)?;
        }
        let expected = object_state(&self.directory, /*directory*/ true)?;
        ensure!(
            object_state(&open_directory(&self.path)?, /*directory*/ true)?.identity
                == expected.identity,
            "credential directory path no longer names the retained object"
        );
        verify_security(&self.directory, /*directory*/ true, &self.trusted)
    }

    fn users_path(&self) -> Result<PathBuf> {
        let home = self.path.parent().context("credential home is absent")?;
        Ok(sandbox_users_path(home))
    }

    fn open_existing(self) -> Result<ProtectedCredentialState> {
        self.verify()?;
        let path = self.users_path()?;
        let file = match OpenOptions::new()
            .access_mode(foundation::GENERIC_READ | filesystem::READ_CONTROL)
            .share_mode(filesystem::FILE_SHARE_READ)
            .custom_flags(filesystem::FILE_FLAG_OPEN_REPARSE_POINT)
            .open(&path)
        {
            Ok(file) => file,
            Err(error) if error.raw_os_error() == Some(foundation::ERROR_FILE_NOT_FOUND as i32) => {
                return Ok(ProtectedCredentialState::Vacant(self));
            }
            Err(error) => return Err(error).context("open protected sandbox credentials"),
        };
        let identity = object_state(&file, /*directory*/ false)?.identity;
        let mut value = ProtectedCredentialFile {
            path,
            file,
            store: self,
            identity,
            first_write_available: false,
            snapshot: None,
            refused: false,
        };
        value.read_bytes()?;
        Ok(ProtectedCredentialState::Existing(value))
    }

    pub fn create_users_file(self) -> Result<ProtectedCredentialFile> {
        self.verify()?;
        let path = self.users_path()?;
        let descriptor = descriptor(&self.trusted, /*directory*/ false)?;
        let attributes = win_security::SECURITY_ATTRIBUTES {
            nLength: size_of::<win_security::SECURITY_ATTRIBUTES>() as u32,
            lpSecurityDescriptor: descriptor.0,
            bInheritHandle: 0,
        };
        let handle = unsafe {
            filesystem::CreateFileW(
                to_wide(path.as_os_str()).as_ptr(),
                foundation::GENERIC_READ | foundation::GENERIC_WRITE | filesystem::READ_CONTROL,
                filesystem::FILE_SHARE_READ,
                &attributes,
                filesystem::CREATE_NEW,
                filesystem::FILE_ATTRIBUTE_NORMAL | filesystem::FILE_FLAG_OPEN_REPARSE_POINT,
                /*htemplatefile*/ 0,
            )
        };
        if handle == foundation::INVALID_HANDLE_VALUE {
            return Err(std::io::Error::last_os_error())
                .context("CREATE_NEW protected sandbox credentials");
        }
        let file = unsafe { File::from_raw_handle(handle as _) };
        let identity = object_state(&file, /*directory*/ false)?.identity;
        let value = ProtectedCredentialFile {
            path,
            file,
            store: self,
            identity,
            first_write_available: true,
            snapshot: None,
            refused: false,
        };
        value.verify_current()?;
        ensure!(
            object_state(&value.file, /*directory*/ false)?.bytes == 0,
            "new credential file is not empty"
        );
        Ok(value)
    }
}

impl ProtectedCredentialFile {
    fn verify_current(&self) -> Result<()> {
        self.store.verify()?;
        let state = object_state(&self.file, /*directory*/ false)?;
        ensure!(
            state.identity == self.identity && state.bytes <= MAX_SECRET_BYTES,
            "credential object identity or byte bound changed"
        );
        let named = OpenOptions::new()
            .access_mode(filesystem::READ_CONTROL | filesystem::FILE_READ_ATTRIBUTES)
            .share_mode(filesystem::FILE_SHARE_READ | filesystem::FILE_SHARE_WRITE)
            .custom_flags(filesystem::FILE_FLAG_OPEN_REPARSE_POINT)
            .open(&self.path)?;
        ensure!(
            object_state(&named, /*directory*/ false)?.identity == self.identity,
            "credential path no longer names the retained file"
        );
        verify_security(&self.file, /*directory*/ false, &self.store.trusted)
    }

    fn read_current_bytes(&mut self) -> Result<Vec<u8>> {
        self.verify_current()?;
        let before = object_state(&self.file, /*directory*/ false)?;
        self.file.seek(SeekFrom::Start(0))?;
        let mut raw = Vec::with_capacity(before.bytes as usize);
        (&mut self.file)
            .take(MAX_SECRET_BYTES + 1)
            .read_to_end(&mut raw)?;
        ensure!(
            raw.len() as u64 == before.bytes
                && object_state(&self.file, /*directory*/ false)? == before,
            "credential bytes changed while the original handle was read"
        );
        self.verify_current()?;
        if let Some(snapshot) = &self.snapshot {
            ensure!(snapshot == &raw, "retained credential bytes changed");
        }
        Ok(raw)
    }

    fn read_bytes(&mut self) -> Result<Vec<u8>> {
        ensure!(!self.refused, "credential owner was previously refused");
        self.refused = true;
        let raw = self.read_current_bytes()?;
        if self.snapshot.is_none() {
            self.snapshot = Some(raw.clone());
        }
        self.refused = false;
        Ok(raw)
    }

    pub fn write_new_users(&mut self, raw: &[u8]) -> Result<()> {
        ensure!(!self.refused, "credential owner was previously refused");
        self.refused = true;
        ensure!(
            self.first_write_available && !raw.is_empty() && raw.len() as u64 <= MAX_SECRET_BYTES,
            "credential write is not the original bounded CREATE_NEW operation"
        );
        self.first_write_available = false;
        let _users = parse_users(raw)?;
        self.verify_current()?;
        ensure!(
            object_state(&self.file, /*directory*/ false)?.bytes == 0,
            "credential first-write file is not empty"
        );
        self.file.seek(SeekFrom::Start(0))?;
        self.file.write_all(raw)?;
        self.file.sync_all()?;
        let observed = self.read_current_bytes()?;
        ensure!(
            observed == raw,
            "credential same-handle durable readback differs"
        );
        self.snapshot = Some(observed);
        self.refused = false;
        Ok(())
    }

    fn validated_records(&mut self) -> Result<(SandboxUsersFile, SecretText, SecretText)> {
        ensure!(!self.refused, "credential owner was previously refused");
        self.refused = true;
        let raw = self.read_current_bytes()?;
        let users = parse_users(&raw)?;
        let offline = validate_record(&users.offline, &self.store.trusted[0])?;
        let online = validate_record(&users.online, &self.store.trusted[0])?;
        self.verify_current()?;
        self.refused = false;
        Ok((users, offline, online))
    }

    pub fn verify_existing_accounts(&mut self) -> Result<()> {
        self.validated_records().map(drop)
    }

    pub(crate) fn retain_selected(
        codex_home: &Path,
        username: &str,
        password: &str,
    ) -> Result<Self> {
        let mut file =
            existing_file(codex_home)?.context("protected sandbox credentials are absent")?;
        let (users, offline, online) = file.validated_records()?;
        let matches = (username == users.offline.username && password == offline.0)
            || (username == users.online.username && password == online.0);
        ensure!(
            matches,
            "selected credentials differ from the retained native identities"
        );
        Ok(file)
    }
}

pub fn prepare_protected_sandbox_credentials(
    codex_home: &Path,
    real_user: &str,
) -> Result<ProtectedCredentialState> {
    (|| {
        ProtectedCredentialStore::open(codex_home, Some(real_user), /*create*/ true)?
            .context("protected credential directory is absent")?
            .open_existing()
    })()
    .map_err(|error: anyhow::Error| {
        fail(
            SetupErrorCode::HelperSandboxLockFailed,
            format!("protected credential preparation failed: {error:#}"),
        )
    })
}

fn existing_file(codex_home: &Path) -> Result<Option<ProtectedCredentialFile>> {
    // Only genuine absence can request initial provisioning; no invalid object is removed.
    let Some(store) =
        ProtectedCredentialStore::open(codex_home, /*real_user*/ None, /*create*/ false)?
    else {
        return Ok(None);
    };
    match store.open_existing()? {
        ProtectedCredentialState::Existing(file) => Ok(Some(file)),
        ProtectedCredentialState::Vacant(_) => Ok(None),
    }
}

fn parse_users(raw: &[u8]) -> Result<SandboxUsersFile> {
    let users: SandboxUsersFile =
        serde_json::from_slice(raw).context("parse retained sandbox credentials")?;
    ensure!(
        users.version_matches()
            && users.offline.username == OFFLINE_USERNAME
            && users.online.username == ONLINE_USERNAME,
        "credential version or fixed local account names do not match"
    );
    Ok(users)
}

pub(crate) fn read_protected_users(codex_home: &Path) -> Result<Option<SandboxUsersFile>> {
    let Some(mut file) = existing_file(codex_home)? else {
        return Ok(None);
    };
    parse_users(&file.read_bytes()?).map(Some)
}

pub fn verify_protected_sandbox_credentials(codex_home: &Path, real_user: &str) -> Result<()> {
    let store = ProtectedCredentialStore::open(codex_home, Some(real_user), /*create*/ false)?
        .context("protected credential directory is absent")?;
    match store.open_existing()? {
        ProtectedCredentialState::Existing(mut file) => file.verify_existing_accounts(),
        ProtectedCredentialState::Vacant(_) => anyhow::bail!("protected credential file is absent"),
    }
}

pub fn verify_sandbox_credential_owner(real_user: &str) -> Result<()> {
    require_primary_user_name(real_user)
}

pub(crate) fn verified_identity(
    codex_home: &Path,
    identity: SandboxNetworkIdentity,
) -> Result<Option<(String, String)>> {
    let Some(mut file) = existing_file(codex_home)? else {
        return Ok(None);
    };
    let (users, offline, online) = file.validated_records()?;
    let chosen = match identity {
        SandboxNetworkIdentity::Offline => (users.offline.username, offline.0.clone()),
        SandboxNetworkIdentity::Online => (users.online.username, online.0.clone()),
    };
    Ok(Some(chosen))
}

#[cfg(test)]
#[path = "credential_store_tests.rs"]
mod tests;
