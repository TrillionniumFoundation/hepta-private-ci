#[cfg(unix)]
use super::BufRead;
#[cfg(unix)]
use super::BufReader;
#[cfg(unix)]
use super::Component;
use super::Digest32;
#[cfg(unix)]
use super::File;
#[cfg(unix)]
use super::MAX_BYTES;
#[cfg(unix)]
use super::MAX_ROW;
#[cfg(unix)]
use super::Mutex;
use super::NduPublicationErrorV1;
use super::NduPublicationOwnerV1;
use super::NduSnapshotRefV1;
use super::Path;
#[cfg(unix)]
use super::PathBuf;
#[cfg(unix)]
use super::PendingCutover;
#[cfg(unix)]
use super::Read;
#[cfg(unix)]
use super::State;
#[cfg(unix)]
use super::Write;
#[cfg(unix)]
use super::control_owner_file_identity;
#[cfg(unix)]
use super::control_parent_dir_identity;
#[cfg(unix)]
use super::decode;
#[cfg(unix)]
use super::event_hash;
#[cfg(unix)]
use super::fs;
#[cfg(unix)]
use super::validate_replay;

impl NduPublicationOwnerV1 {
    #[cfg(unix)]
    pub fn open_production(
        path: &Path,
        snapshot: NduSnapshotRefV1,
        canonical_checkpoint: Digest32,
    ) -> Result<Self, NduPublicationErrorV1> {
        // Public production entry has no caller-supplied hook. Only test code
        // can inject an exact post-dirfd rebind, never an authorization.
        Self::open_production_with_directory_hook(path, snapshot, canonical_checkpoint, || {})
    }

    #[cfg(unix)]
    pub(super) fn open_production_with_directory_hook(
        path: &Path,
        snapshot: NduSnapshotRefV1,
        canonical_checkpoint: Digest32,
        after_directory_pinned: impl FnOnce(),
    ) -> Result<Self, NduPublicationErrorV1> {
        use rustix::fs::Mode;
        use rustix::fs::OFlags;
        use rustix::fs::{self as unixfs};
        use std::os::unix::fs::MetadataExt;
        use std::os::unix::fs::PermissionsExt;
        snapshot
            .validate()
            .map_err(|_| NduPublicationErrorV1::Invalid)?;
        if !path.is_absolute()
            || path.file_name().is_none()
            || path
                .components()
                .any(|c| matches!(c, Component::CurDir | Component::ParentDir))
        {
            return Err(NduPublicationErrorV1::UnsafePath);
        }
        let parent = path.parent().ok_or(NduPublicationErrorV1::UnsafePath)?;
        // symlink_metadata(parent) only checks the final path component.
        // A symlink in an EARLIER ancestor can alias the same private WAL
        // and owner-lock under a second, non-canonical name. Refuse such
        // aliases before creating, reading or locking either durable file.
        // This bootstrap check is not a substitute for independent custody
        // or kernel-anchored openat protection against privileged path races.
        if parent
            .canonicalize()
            .map_err(|_| NduPublicationErrorV1::UnsafePath)?
            != parent
        {
            return Err(NduPublicationErrorV1::UnsafePath);
        }
        let dir = fs::symlink_metadata(parent)?;
        if !dir.is_dir() || dir.file_type().is_symlink() || dir.permissions().mode() & 0o077 != 0 {
            return Err(NduPublicationErrorV1::UnsafePath);
        }
        // Pin the actual private directory before resolving either child.
        // Safe rustix::openat uses this FD instead of reopening mutable
        // absolute pathnames, preserving the crate's forbid(unsafe_code).
        let parent_dir = File::from(
            unixfs::open(
                parent,
                OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
                Mode::empty(),
            )
            .map_err(|_| NduPublicationErrorV1::UnsafePath)?,
        );
        control_parent_dir_identity(&parent_dir, parent)?;
        // Deterministic fault-injection point for tests: production always
        // supplies an empty closure and still rechecks parent identity.
        after_directory_pinned();
        let preexisting = match fs::symlink_metadata(path) {
            Ok(meta)
                if !meta.file_type().is_file()
                    || meta.permissions().mode() & 0o077 != 0
                    || meta.nlink() != 1 =>
            {
                return Err(NduPublicationErrorV1::UnsafePath);
            }
            Ok(_) => true,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
            Err(error) => return Err(error.into()),
        };
        // The marker must either already accompany an existing WAL, or
        // neither path may exist on a first bootstrap. Do not adopt a removed
        // journal, a removed marker, or legacy history lacking identity.
        let mut lock_name = path.as_os_str().to_os_string();
        lock_name.push(".owner-lock");
        let lock_path = PathBuf::from(lock_name);
        let lock_existed = match fs::symlink_metadata(&lock_path) {
            Ok(meta)
                if !meta.file_type().is_file()
                    || meta.permissions().mode() & 0o077 != 0
                    || meta.nlink() != 1 =>
            {
                return Err(NduPublicationErrorV1::UnsafePath);
            }
            Ok(_) => true,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
            Err(error) => return Err(error.into()),
        };
        if preexisting != lock_existed {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        let mut lock_flags = OFlags::RDWR | OFlags::NOFOLLOW | OFlags::CLOEXEC;
        if !preexisting {
            lock_flags |= OFlags::CREATE | OFlags::EXCL;
        }
        let private_mode = Mode::from_bits_truncate(0o600);
        let mut owner_lock = File::from(
            unixfs::openat(
                &parent_dir,
                lock_path
                    .file_name()
                    .ok_or(NduPublicationErrorV1::UnsafePath)?,
                lock_flags,
                private_mode,
            )
            .map_err(|_| NduPublicationErrorV1::Indeterminate)?,
        );
        control_owner_file_identity(&owner_lock, &lock_path)?;
        control_parent_dir_identity(&parent_dir, parent)?;
        owner_lock
            .try_lock()
            .map_err(|_| NduPublicationErrorV1::WriterUnavailable)?;
        if !preexisting {
            // A crash after this fsync but before genesis is quarantined
            // by the original marker rather than silently rebootstrapped.
            parent_dir.sync_all()?;
        }

        let mut journal_flags = OFlags::RDWR | OFlags::APPEND | OFlags::NOFOLLOW | OFlags::CLOEXEC;
        if !preexisting {
            journal_flags |= OFlags::CREATE | OFlags::EXCL;
        }
        let file = File::from(
            unixfs::openat(
                &parent_dir,
                path.file_name().ok_or(NduPublicationErrorV1::UnsafePath)?,
                journal_flags,
                private_mode,
            )
            .map_err(|_| NduPublicationErrorV1::Indeterminate)?,
        );
        let (journal_device, journal_inode) = control_owner_file_identity(&file, path)?;
        control_parent_dir_identity(&parent_dir, parent)?;
        file.try_lock()
            .map_err(|_| NduPublicationErrorV1::WriterUnavailable)?;
        let expected_marker = format!("NDUW1|{journal_device}|{journal_inode}\n");
        if preexisting {
            let mut recorded = Vec::new();
            owner_lock
                .try_clone()?
                .take(256)
                .read_to_end(&mut recorded)?;
            if recorded != expected_marker.as_bytes() {
                return Err(NduPublicationErrorV1::Indeterminate);
            }
        } else {
            owner_lock.write_all(expected_marker.as_bytes())?;
            owner_lock.sync_all()?;
            parent_dir.sync_all()?;
            control_parent_dir_identity(&parent_dir, parent)?;
        }
        let mut reader = BufReader::new(file.try_clone()?);
        let mut row = Vec::new();
        let mut sequence = 0u64;
        let mut head = Digest32::ZERO;
        let mut latest = None;
        let mut checkpoint = Digest32::ZERO;
        let mut pending = None;
        let mut last_cns_original_receipt_binding = None;
        let mut bytes = 0u64;
        loop {
            row.clear();
            let read = (&mut reader)
                .take((MAX_ROW + 1) as u64)
                .read_until(b'\n', &mut row)?;
            if read == 0 {
                break;
            }
            bytes = bytes
                .checked_add(read as u64)
                .ok_or(NduPublicationErrorV1::Capacity)?;
            if read > MAX_ROW || bytes > MAX_BYTES || row.pop() != Some(b'\n') {
                return Err(NduPublicationErrorV1::Corrupt);
            }
            let text = std::str::from_utf8(&row).map_err(|_| NduPublicationErrorV1::Corrupt)?;
            let e = decode(text)?;
            if e.sequence
                != sequence
                    .checked_add(1)
                    .ok_or(NduPublicationErrorV1::Corrupt)?
                || e.previous != head
                || e.head != event_hash(&e)
            {
                return Err(NduPublicationErrorV1::Corrupt);
            }
            validate_replay(&e, latest, checkpoint, pending)?;
            sequence = e.sequence;
            head = e.head;
            match e.kind {
                'B' => {
                    pending = Some(PendingCutover {
                        successor: e.snapshot,
                        previous_checkpoint: e.before,
                        migrated_checkpoint: e.after,
                    });
                }
                'C' => {
                    pending = None;
                    latest = Some(e.snapshot);
                    checkpoint = e.after;
                    last_cns_original_receipt_binding = (!e.read.is_zero()).then_some(e.read);
                }
                _ => {
                    latest = Some(e.snapshot);
                    checkpoint = e.after;
                }
            }
        }
        // A Begin without an original committed successor is ambiguous.
        // In particular, do not replay an external effect or trust an old
        // canonical checkpoint to reset this owner's anti-rollback frontier.
        if pending.is_some() {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        // An existing zero-byte file could be a truncated ledger. Never treat
        // it as a first bootstrap or silently erase the rollback evidence.
        if preexisting && latest.is_none() {
            return Err(NduPublicationErrorV1::Corrupt);
        }
        let canonical = snapshot
            .semantic_digest()
            .map_err(|_| NduPublicationErrorV1::Invalid)?;
        if latest.is_some() && (latest != Some(canonical) || checkpoint != canonical_checkpoint) {
            return Err(NduPublicationErrorV1::Stale);
        }
        let mut state = State {
            file,
            owner_lock,
            journal_path: path.to_path_buf(),
            lock_path,
            snapshot,
            checkpoint,
            sequence,
            head,
            bytes,
            poisoned: false,
            pending_cutover: false,
            last_cns_original_receipt_binding,
        };
        state.verify_original_paths(state.bytes, state.sequence, state.head)?;
        if latest.is_none() {
            state.append(
                'G',
                canonical,
                Digest32::ZERO,
                canonical_checkpoint,
                Digest32::ZERO,
                Digest32::ZERO,
            )?;
        }
        parent_dir.sync_all()?;
        control_parent_dir_identity(&parent_dir, parent)?;
        Ok(Self {
            state: Mutex::new(state),
        })
    }

    #[cfg(not(unix))]
    pub fn open_production(
        _path: &Path,
        _snapshot: NduSnapshotRefV1,
        _checkpoint: Digest32,
    ) -> Result<Self, NduPublicationErrorV1> {
        Err(NduPublicationErrorV1::Unsupported)
    }
}
