//! Fail-closed Agentd bootstrap for a durable Neuron model-effect intent.
//!
//! A caller-supplied File alone cannot attest safe path ownership or durable
//! directory publication. This host boundary checks the protected file name,
//! exclusive journal replay and the parent directory fsync before any effect.
//! An unresolved Prepare remains quarantined by the journal; no caller digest
//! can reconcile it and no new Final-use nonce can replay its business tick.

use std::io;
use std::path::Path;

use codex_hepta_neuron::DurableNeuronEffectIntentV1;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::NeuronEffectIntentErrorV1;
use codex_hepta_types::Generation;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NeuronEffectBootstrapErrorV1 {
    InvalidPath,
    ScopeMismatch,
    UnsafeDirectory,
    UnsafeFile,
    UnsupportedPlatform,
    Journal(NeuronEffectIntentErrorV1),
    Io(io::ErrorKind),
}

impl std::fmt::Display for NeuronEffectBootstrapErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for NeuronEffectBootstrapErrorV1 {}

impl From<io::Error> for NeuronEffectBootstrapErrorV1 {
    fn from(error: io::Error) -> Self {
        Self::Io(error.kind())
    }
}

impl From<NeuronEffectIntentErrorV1> for NeuronEffectBootstrapErrorV1 {
    fn from(error: NeuronEffectIntentErrorV1) -> Self {
        Self::Journal(error)
    }
}

/// Require the independently recovered sparse journal to have the same
/// subject/objective as the separate durable model-effect intent. Validate
/// before creating or opening the intent journal, not after effect admission.
#[cfg(any(unix, test))]
pub(crate) fn verify_neuron_effect_scope_v1(
    runtime_scope: JournalScope,
    intent_scope: JournalScope,
) -> Result<(), NeuronEffectBootstrapErrorV1> {
    if runtime_scope != intent_scope
        || runtime_scope.scope_digest.is_zero()
        || runtime_scope.objective_digest.is_zero()
    {
        return Err(NeuronEffectBootstrapErrorV1::ScopeMismatch);
    }
    Ok(())
}

/// Reopen or create one scope/generation-specific intent journal. A new file
/// is named durably before the returned owner may serve; a recovered Prepare
/// continues to reject every new tick until independent reconciliation.
///
/// The host must supply an already provisioned owner-only directory. This
/// path intentionally does not create directories, follow symlinks or
/// downgrade to an in-memory journal on unsupported platforms.
#[cfg(unix)]
pub fn bootstrap_durable_neuron_effect_intent_v1(
    path: &Path,
    scope: JournalScope,
    generation: Generation,
    max_records: usize,
) -> Result<DurableNeuronEffectIntentV1, NeuronEffectBootstrapErrorV1> {
    if scope.scope_digest.is_zero() || scope.objective_digest.is_zero() {
        return Err(NeuronEffectBootstrapErrorV1::InvalidPath);
    }
    let (file, directory) = open_owned_neuron_journal_v1(path, /*append*/ false)?;
    let mut owner = DurableNeuronEffectIntentV1::open(file, scope, generation, max_records)?;
    owner.bind_owner_path(path)?;
    directory.sync_all()?;
    owner.verify_bound_owner_path()?;
    Ok(owner)
}

/// Open relative to the checked directory descriptor. The final component is
/// never followed, including when it changes between metadata and open.
/// Returning the same directory handle also pins the later directory fsync.
#[cfg(unix)]
pub(crate) fn open_owned_neuron_journal_v1(
    path: &Path,
    append: bool,
) -> Result<(std::fs::File, std::fs::File), NeuronEffectBootstrapErrorV1> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::fs;
    use std::fs::File;
    use std::os::unix::ffi::OsStrExt;
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;

    if !path.is_absolute()
        || path.file_name().is_none()
        || path
            .as_os_str()
            .as_bytes()
            .split(|byte| *byte == b'/')
            .any(|part| part == b"." || part == b"..")
    {
        return Err(NeuronEffectBootstrapErrorV1::InvalidPath);
    }
    let parent = path
        .parent()
        .ok_or(NeuronEffectBootstrapErrorV1::InvalidPath)?;
    let filename = path
        .file_name()
        .ok_or(NeuronEffectBootstrapErrorV1::InvalidPath)?;
    // SAFETY: geteuid takes no pointers and only reads the process identity.
    let owner_uid = unsafe { libc::geteuid() };
    let prior_directory = fs::symlink_metadata(parent)?;
    let private_directory = |metadata: &fs::Metadata| {
        metadata.is_dir()
            && !metadata.file_type().is_symlink()
            && metadata.uid() == owner_uid
            && metadata.permissions().mode() & 0o077 == 0
    };
    if !private_directory(&prior_directory) {
        return Err(NeuronEffectBootstrapErrorV1::UnsafeDirectory);
    }
    let directory = File::from(
        rustix::fs::openat(
            rustix::fs::CWD,
            parent,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(io::Error::from)?,
    );
    let held_directory = directory.metadata()?;
    if !private_directory(&held_directory)
        || held_directory.dev() != prior_directory.dev()
        || held_directory.ino() != prior_directory.ino()
    {
        return Err(NeuronEffectBootstrapErrorV1::UnsafeDirectory);
    }
    let private_file = |metadata: &fs::Metadata| {
        metadata.is_file()
            && metadata.uid() == owner_uid
            && metadata.nlink() == 1
            && metadata.permissions().mode() & 0o077 == 0
    };
    match fs::symlink_metadata(path) {
        Ok(metadata) if !private_file(&metadata) => {
            return Err(NeuronEffectBootstrapErrorV1::UnsafeFile);
        }
        Ok(_) => {}
        Err(error) if error.kind() == io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    let mut flags =
        OFlags::RDWR | OFlags::CREATE | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK;
    if append {
        flags |= OFlags::APPEND;
    }
    let file = File::from(
        rustix::fs::openat(&directory, filename, flags, Mode::RUSR | Mode::WUSR)
            .map_err(io::Error::from)?,
    );
    let opened = file.metadata()?;
    let named = fs::symlink_metadata(path)?;
    let named_directory = fs::symlink_metadata(parent)?;
    if !private_directory(&named_directory)
        || named_directory.dev() != held_directory.dev()
        || named_directory.ino() != held_directory.ino()
    {
        return Err(NeuronEffectBootstrapErrorV1::UnsafeDirectory);
    }
    if !private_file(&opened)
        || !private_file(&named)
        || opened.dev() != named.dev()
        || opened.ino() != named.ino()
    {
        return Err(NeuronEffectBootstrapErrorV1::UnsafeFile);
    }
    Ok((file, directory))
}

/// Recheck a named journal against the descriptors retained by its host.
#[cfg(unix)]
pub(crate) fn verify_owned_neuron_journal_v1(
    path: &Path,
    file: &std::fs::File,
    directory: &std::fs::File,
) -> Result<(), NeuronEffectBootstrapErrorV1> {
    use std::fs;
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;
    let parent = path
        .parent()
        .ok_or(NeuronEffectBootstrapErrorV1::InvalidPath)?;
    // SAFETY: geteuid takes no pointers and only reads the process identity.
    let uid = unsafe { libc::geteuid() };
    let held_dir = directory.metadata()?;
    let named_dir = fs::symlink_metadata(parent)?;
    if !held_dir.is_dir()
        || !named_dir.is_dir()
        || held_dir.uid() != uid
        || named_dir.uid() != uid
        || held_dir.permissions().mode() & 0o077 != 0
        || named_dir.permissions().mode() & 0o077 != 0
        || held_dir.dev() != named_dir.dev()
        || held_dir.ino() != named_dir.ino()
    {
        return Err(NeuronEffectBootstrapErrorV1::UnsafeDirectory);
    }
    let held = file.metadata()?;
    let named = fs::symlink_metadata(path)?;
    if !held.is_file()
        || !named.is_file()
        || held.uid() != uid
        || named.uid() != uid
        || held.nlink() != 1
        || named.nlink() != 1
        || held.permissions().mode() & 0o077 != 0
        || named.permissions().mode() & 0o077 != 0
        || held.dev() != named.dev()
        || held.ino() != named.ino()
    {
        return Err(NeuronEffectBootstrapErrorV1::UnsafeFile);
    }
    Ok(())
}

/// No audited owner-only directory and directory-entry durability contract
/// exists here for non-Unix platforms. Reject instead of pretending ready.
#[cfg(not(unix))]
pub fn bootstrap_durable_neuron_effect_intent_v1(
    _path: &Path,
    _scope: JournalScope,
    _generation: Generation,
    _max_records: usize,
) -> Result<DurableNeuronEffectIntentV1, NeuronEffectBootstrapErrorV1> {
    Err(NeuronEffectBootstrapErrorV1::UnsupportedPlatform)
}

#[cfg(test)]
#[path = "neuron_effect_bootstrap_tests.rs"]
mod tests;
