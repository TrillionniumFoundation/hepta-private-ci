//! Actual descriptor identity and same-process exclusion, before any flock.
use super::RidgeReadoutErrorV1 as Error;
use codex_hepta_types::Digest32;
use std::collections::BTreeSet;
use std::fs::File;
use std::fs::TryLockError;
use std::sync::Mutex;
use std::sync::OnceLock;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct Identity([u64; 3]);
fn identity(file: &File) -> Result<Identity, Error> {
    if !file.metadata()?.is_file() {
        return Err(Error::Binding("regular file required"));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let meta = file.metadata()?;
        if meta.nlink() != 1 || meta.mode() & 0o777 != 0o600 {
            return Err(Error::Binding("private single-link file required"));
        }
        Ok(Identity([1, meta.dev(), meta.ino()]))
    }
    #[cfg(windows)]
    {
        let info = winapi_util::file::information(file)?;
        if info.number_of_links() != 1 || info.file_attributes() & 0x400 != 0 {
            return Err(Error::Binding("single regular Windows file required"));
        }
        Ok(Identity([
            2,
            u64::from(info.volume_serial_number()),
            info.file_index(),
        ]))
    }
    #[cfg(not(any(unix, windows)))]
    {
        Err(Error::Binding("unsupported file identity platform"))
    }
}
fn active() -> &'static Mutex<BTreeSet<Identity>> {
    static ACTIVE: OnceLock<Mutex<BTreeSet<Identity>>> = OnceLock::new();
    ACTIVE.get_or_init(|| Mutex::new(BTreeSet::new()))
}
pub(super) struct PairLease {
    identities: [Identity; 2],
    pub(super) digest: Digest32,
}
impl PairLease {
    pub(super) fn acquire(journal: &File, witness: &File) -> Result<Self, Error> {
        let identities = [identity(journal)?, identity(witness)?];
        if identities[0] == identities[1] {
            return Err(Error::Binding("journal and witness must differ"));
        }
        let mut held = active()
            .lock()
            .map_err(|_| Error::Binding("file registry poisoned"))?;
        if identities.iter().any(|id| held.contains(id)) {
            return Err(Error::Busy);
        }
        let mut bytes = Vec::new();
        for id in identities {
            for value in id.0 {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
        held.extend(identities);
        Ok(Self {
            identities,
            digest: Digest32::of_parts(&[b"hepta.ridge-readout.actual-file-pair.v1", &bytes]),
        })
    }
}
impl Drop for PairLease {
    fn drop(&mut self) {
        if let Ok(mut held) = active().lock() {
            for id in self.identities {
                held.remove(&id);
            }
        }
    }
}
pub(super) struct LockedJournal(pub(super) File);
impl LockedJournal {
    pub(super) fn acquire(file: File) -> Result<Self, Error> {
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(Error::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }
}
impl Drop for LockedJournal {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}
