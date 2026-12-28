//! Persistent nonce/revocation owner. OS locks are released on process death.
//!
//! Revocation/trust state is a small atomic snapshot. Replay claims use a
//! fixed-width append-only journal so the dispatch hot path does not rewrite an
//! ever-growing JSON set.

use super::FinalUseAuthenticationProfile;
use super::FinalUseError;
use super::FinalUseRevocations;
use super::MAX_CLAIMS;
use super::State;
use super::valid_head_with_profile;
use serde::Deserialize;
use serde::Serialize;
use std::collections::BTreeSet;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
#[cfg(unix)]
use std::sync::Mutex;
#[cfg(not(unix))]
use std::sync::atomic::AtomicU64;
#[cfg(not(unix))]
use std::sync::atomic::Ordering;

#[cfg(target_os = "linux")]
#[path = "final_use_root_observer.rs"]
mod root_observer;
#[cfg(target_os = "linux")]
pub use root_observer::RootFinalUseObserverV1;

#[cfg(windows)]
#[path = "final_use_store_windows.rs"]
mod windows;

#[path = "final_use_store_io.rs"]
mod io;
use io::Directory;

const STATE_SCHEMA_V1: u32 = 1;
const STATE_SCHEMA_V2: u32 = 2;
const STATE_SCHEMA_V3: u32 = 3;
const STATE_SCHEMA_PQ_V4: u32 = 4;
const CLAIM_FRAME_BYTES: usize = 8 + 32;

#[derive(Deserialize)]
struct StoredHeader {
    schema: u32,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct StoredV1 {
    schema: u32,
    signer_id: String,
    verifying_key: [u8; 32],
    state: State,
}

// Schema 2 was independently used by the key-ring snapshot and the
// single-key journal. Distinct fields make both legacy formats unambiguous.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredV2 {
    schema: u32,
    signer_id: String,
    issuer_trust_sha256: [u8; 32],
    state: State,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredJournalV2 {
    schema: u32,
    signer_id: String,
    verifying_key: [u8; 32],
    head: FinalUseRevocations,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct StoredV3 {
    schema: u32,
    signer_id: String,
    trust: StoreTrust,
    head: FinalUseRevocations,
}

#[derive(Clone, Copy, Deserialize, Eq, PartialEq, Serialize)]
pub(super) enum StoreTrust {
    SingleKey([u8; 32]),
    IssuerKeyRing([u8; 32]),
    ControlledProfileV1([u8; 32]),
    PqIssuerKeyRing([u8; 32]),
}

impl StoreTrust {
    fn profile(self) -> FinalUseAuthenticationProfile {
        match self {
            Self::SingleKey(_) | Self::IssuerKeyRing(_) | Self::ControlledProfileV1(_) => {
                FinalUseAuthenticationProfile::ClassicalV1
            }
            Self::PqIssuerKeyRing(_) => FinalUseAuthenticationProfile::MlDsa65V2,
        }
    }

    fn schema(self) -> u32 {
        match self {
            Self::SingleKey(_) | Self::IssuerKeyRing(_) | Self::ControlledProfileV1(_) => {
                STATE_SCHEMA_V3
            }
            Self::PqIssuerKeyRing(_) => STATE_SCHEMA_PQ_V4,
        }
    }
}

pub(super) struct Store {
    root: Directory,
    signer_id: String,
    trust: StoreTrust,
    #[cfg(unix)]
    claims: Mutex<Option<ClaimJournal>>,
    // Preserve the original non-Unix expected-length fence alongside the
    // Unix retained journal. The authority state mutex serializes mutations.
    #[cfg(not(unix))]
    claim_journal_bytes: AtomicU64,
    _lock: Option<File>,
}

#[cfg(unix)]
struct ClaimJournal {
    file: File,
    durable_length: u64,
}

#[cfg(unix)]
impl ClaimJournal {
    fn revalidate(&self, root: &File) -> Result<(), FinalUseError> {
        use std::os::unix::fs::MetadataExt;
        let retained = self
            .file
            .metadata()
            .map_err(|_| FinalUseError::Unavailable)?;
        let named = open_private(root, "authority.claims", Access::Read)?
            .metadata()
            .map_err(|_| FinalUseError::Unavailable)?;
        if retained.dev() != named.dev()
            || retained.ino() != named.ino()
            || retained.len() != self.durable_length
            || named.len() != self.durable_length
        {
            return Err(FinalUseError::Unavailable);
        }
        Ok(())
    }
}

impl Store {
    #[cfg(windows)]
    pub(super) fn open_windows(
        directory: crate::windows_private_owner::PrivateStoreDirectory,
        signer_id: &str,
        trust: StoreTrust,
        initial: FinalUseRevocations,
        frontier: &dyn crate::AuthorityFrontierStore<super::FinalUseFrontier>,
    ) -> Result<(Self, State), FinalUseError> {
        if !matches!(
            trust,
            StoreTrust::SingleKey(_) | StoreTrust::IssuerKeyRing(_)
        ) {
            return Err(FinalUseError::InvalidTrust);
        }
        Self::open_locked(
            io::LockedDirectory::from_windows(directory)?,
            signer_id,
            trust,
            initial,
            /*allow_startup_head_advance*/ false,
            Some(frontier),
        )
    }

    pub(super) fn open_pq_key_ring_exact(
        root: &Path,
        signer_id: &str,
        issuer_trust_sha256: [u8; 32],
        initial: FinalUseRevocations,
    ) -> Result<(Self, State), FinalUseError> {
        Self::open_inner(
            root,
            signer_id,
            StoreTrust::PqIssuerKeyRing(issuer_trust_sha256),
            initial,
            /*allow_startup_head_advance*/ false,
        )
    }

    /// Explicit Windows owners retain the same marker and namespace checks.
    /// Ordinary path owners keep their existing platform I/O contract.
    #[cfg(windows)]
    pub(super) fn revalidate_owner(&self) -> Result<(), FinalUseError> {
        match &self.root {
            Directory::Path(_) => Ok(()),
            Directory::Explicit(owner) => owner
                .revalidate_shared()
                .map_err(|_| FinalUseError::Unavailable),
        }
    }

    /// Permanently fence a replaced or resized live journal.
    #[cfg(unix)]
    pub(super) fn revalidate_owner(&self) -> Result<(), FinalUseError> {
        let mut claims = self.claims.lock().map_err(|_| FinalUseError::Unavailable)?;
        let journal = claims.take().ok_or(FinalUseError::Unavailable)?;
        journal.revalidate(&self.root)?;
        *claims = Some(journal);
        Ok(())
    }

    pub(super) fn open(
        root: &Path,
        signer_id: &str,
        verifying_key: [u8; 32],
        initial: FinalUseRevocations,
    ) -> Result<(Self, State), FinalUseError> {
        Self::open_inner(
            root,
            signer_id,
            StoreTrust::SingleKey(verifying_key),
            initial,
            /*allow_startup_head_advance*/ true,
        )
    }

    pub(super) fn open_exact(
        root: &Path,
        signer_id: &str,
        verifying_key: [u8; 32],
        initial: FinalUseRevocations,
    ) -> Result<(Self, State), FinalUseError> {
        Self::open_inner(
            root,
            signer_id,
            StoreTrust::SingleKey(verifying_key),
            initial,
            /*allow_startup_head_advance*/ false,
        )
    }

    pub(super) fn open_key_ring_exact(
        root: &Path,
        signer_id: &str,
        issuer_trust_sha256: [u8; 32],
        initial: FinalUseRevocations,
    ) -> Result<(Self, State), FinalUseError> {
        Self::open_inner(
            root,
            signer_id,
            StoreTrust::IssuerKeyRing(issuer_trust_sha256),
            initial,
            /*allow_startup_head_advance*/ false,
        )
    }

    pub(super) fn open_control_profile_exact(
        root: &Path,
        signer_id: &str,
        profile_sha256: [u8; 32],
        initial: FinalUseRevocations,
    ) -> Result<(Self, State), FinalUseError> {
        Self::open_inner(
            root,
            signer_id,
            StoreTrust::ControlledProfileV1(profile_sha256),
            initial,
            /*allow_startup_head_advance*/ false,
        )
    }

    fn open_inner(
        root: &Path,
        signer_id: &str,
        trust: StoreTrust,
        initial: FinalUseRevocations,
        allow_startup_head_advance: bool,
    ) -> Result<(Self, State), FinalUseError> {
        Self::open_locked(
            io::lock_directory(root)?,
            signer_id,
            trust,
            initial,
            allow_startup_head_advance,
            #[cfg(windows)]
            /*frontier*/
            None,
        )
    }

    fn open_locked(
        opened: io::LockedDirectory,
        signer_id: &str,
        trust: StoreTrust,
        initial: FinalUseRevocations,
        allow_startup_head_advance: bool,
        #[cfg(windows)] frontier: Option<
            &dyn crate::AuthorityFrontierStore<super::FinalUseFrontier>,
        >,
    ) -> Result<(Self, State), FinalUseError> {
        let initialized = opened.initialized;
        let store = Self {
            root: opened.root,
            signer_id: signer_id.to_owned(),
            trust,
            #[cfg(unix)]
            claims: Mutex::new(None),
            #[cfg(not(unix))]
            claim_journal_bytes: AtomicU64::default(),
            _lock: opened.lock,
        };
        let has_state = entry_exists(&store.root, "authority.json")?;
        let mut state = if has_state {
            let bytes = read_bounded(&store.root, "authority.json", 8 * 1024 * 1024)?;
            let header: StoredHeader =
                serde_json::from_slice(&bytes).map_err(|_| FinalUseError::InvalidTrust)?;
            let (mut state, legacy_snapshot) = match (trust, header.schema) {
                (StoreTrust::SingleKey(verifying_key), STATE_SCHEMA_V1) => {
                    let stored: StoredV1 =
                        serde_json::from_slice(&bytes).map_err(|_| FinalUseError::InvalidTrust)?;
                    if stored.signer_id != signer_id || stored.verifying_key != verifying_key {
                        return Err(FinalUseError::InvalidTrust);
                    }
                    (stored.state, true)
                }
                (StoreTrust::IssuerKeyRing(issuer_trust_sha256), STATE_SCHEMA_V2) => {
                    let stored: StoredV2 =
                        serde_json::from_slice(&bytes).map_err(|_| FinalUseError::InvalidTrust)?;
                    if stored.schema != STATE_SCHEMA_V2
                        || stored.signer_id != signer_id
                        || stored.issuer_trust_sha256 != issuer_trust_sha256
                    {
                        return Err(FinalUseError::InvalidTrust);
                    }
                    (stored.state, true)
                }
                (StoreTrust::SingleKey(verifying_key), STATE_SCHEMA_V2) => {
                    let stored: StoredJournalV2 =
                        serde_json::from_slice(&bytes).map_err(|_| FinalUseError::InvalidTrust)?;
                    if stored.schema != STATE_SCHEMA_V2
                        || stored.signer_id != signer_id
                        || stored.verifying_key != verifying_key
                    {
                        return Err(FinalUseError::InvalidTrust);
                    }
                    (
                        State {
                            used_nonces: store.read_claims(stored.head.authority_epoch)?,
                            head: stored.head,
                            failed: false,
                        },
                        false,
                    )
                }
                (
                    StoreTrust::SingleKey(_)
                    | StoreTrust::IssuerKeyRing(_)
                    | StoreTrust::ControlledProfileV1(_),
                    STATE_SCHEMA_V3,
                )
                | (StoreTrust::PqIssuerKeyRing(_), STATE_SCHEMA_PQ_V4) => {
                    let stored: StoredV3 =
                        serde_json::from_slice(&bytes).map_err(|_| FinalUseError::InvalidTrust)?;
                    if stored.signer_id != signer_id || stored.trust != trust {
                        return Err(FinalUseError::InvalidTrust);
                    }
                    (
                        State {
                            used_nonces: store.read_claims(stored.head.authority_epoch)?,
                            head: stored.head,
                            failed: false,
                        },
                        false,
                    )
                }
                _ => return Err(FinalUseError::InvalidTrust),
            };
            if !valid_head_with_profile(&state.head, trust.profile())
                || state.used_nonces.len() > MAX_CLAIMS
            {
                return Err(FinalUseError::InvalidTrust);
            }
            state.failed = false;
            #[cfg(windows)]
            io::validate_windows_prewrite(&state, &initial, signer_id, trust.profile(), frontier)?;
            if header.schema != trust.schema() {
                // Publish a complete legacy nonce set before its journal-based
                // snapshot. Retrying an interrupted migration is idempotent.
                if legacy_snapshot {
                    store.replace_claims(state.head.authority_epoch, &state.used_nonces)?;
                }
                store.persist_snapshot(&state.head)?;
            }
            state
        } else {
            // Once initialized, absence is data loss, never permission to
            // reset the replay registry. An interrupted first start also
            // fails closed and needs explicit owner recovery.
            if initialized {
                return Err(FinalUseError::InvalidTrust);
            }
            let state = State {
                head: initial.clone(),
                used_nonces: Default::default(),
                failed: false,
            };
            #[cfg(windows)]
            io::validate_windows_prewrite(&state, &initial, signer_id, trust.profile(), frontier)?;
            store.replace_claims(initial.authority_epoch, &state.used_nonces)?;
            store.persist_snapshot(&initial)?;
            state
        };

        if allow_startup_head_advance {
            if initial.authority_epoch >= state.head.authority_epoch
                && initial.revision > state.head.revision
                && (initial.authority_epoch > state.head.authority_epoch
                    || initial
                        .revoked_grant_ids
                        .is_superset(&state.head.revoked_grant_ids))
            {
                if initial.authority_epoch > state.head.authority_epoch {
                    state.used_nonces.clear();
                }
                state.head = initial;
                store.persist(&state)?;
            } else if state.head.authority_epoch < initial.authority_epoch
                || state.head.revision < initial.revision
                || (state.head.authority_epoch == initial.authority_epoch
                    && !state
                        .head
                        .revoked_grant_ids
                        .is_superset(&initial.revoked_grant_ids))
            {
                return Err(FinalUseError::InvalidTrust);
            }
        } else if state.head != initial {
            return Err(FinalUseError::InvalidTrust);
        }

        Ok((store, state))
    }

    /// Persist a revocation/epoch transition. This path is not the per-claim
    /// hot path, so it may compact the claim journal to the current epoch.
    pub(super) fn persist(&self, state: &State) -> Result<(), FinalUseError> {
        #[cfg(unix)]
        self.revalidate_owner()?;
        self.persist_snapshot(&state.head)?;
        self.replace_claims(state.head.authority_epoch, &state.used_nonces)
    }

    /// Durably burn one nonce. The fixed frame makes claim persistence O(1)
    /// in the number of prior claims.
    pub(super) fn append_claim(
        &self,
        authority_epoch: u64,
        nonce: [u8; 32],
    ) -> Result<(), FinalUseError> {
        if authority_epoch == 0 || nonce == [0; 32] {
            return Err(FinalUseError::InvalidTrust);
        }
        #[cfg(unix)]
        let mut claims = self.claims.lock().map_err(|_| FinalUseError::Unavailable)?;
        #[cfg(unix)]
        let mut journal = claims.take().ok_or(FinalUseError::Unavailable)?;
        #[cfg(unix)]
        journal.revalidate(&self.root)?;
        #[cfg(unix)]
        let file = &mut journal.file;
        #[cfg(not(unix))]
        let mut file = open_private(&self.root, "authority.claims", Access::Write)?;
        #[cfg(unix)]
        if file
            .seek(SeekFrom::End(0))
            .map_err(|_| FinalUseError::Unavailable)?
            != journal.durable_length
        {
            return Err(FinalUseError::Unavailable);
        }
        #[cfg(not(unix))]
        let next = {
            let expected = self.claim_journal_bytes.load(Ordering::Relaxed);
            let observed = file
                .seek(SeekFrom::End(0))
                .map_err(|_| FinalUseError::Unavailable)?;
            if observed != expected {
                return Err(FinalUseError::InvalidTrust);
            }
            expected
                .checked_add(
                    u64::try_from(CLAIM_FRAME_BYTES).map_err(|_| FinalUseError::InvalidTrust)?,
                )
                .ok_or(FinalUseError::InvalidTrust)?
        };
        file.write_all(&authority_epoch.to_be_bytes())
            .and_then(|()| file.write_all(&nonce))
            .and_then(|()| file.sync_all())
            .map_err(|_| FinalUseError::Unavailable)?;
        #[cfg(unix)]
        {
            journal.durable_length = journal
                .durable_length
                .checked_add(CLAIM_FRAME_BYTES as u64)
                .ok_or(FinalUseError::Unavailable)?;
            journal.revalidate(&self.root)?;
            *claims = Some(journal);
        }
        #[cfg(not(unix))]
        self.claim_journal_bytes.store(next, Ordering::Relaxed);
        Ok(())
    }

    /// Persist one bounded group in the unchanged fixed-width nonce format.
    /// The retained journal checks and one fsync cover the complete append.
    pub(super) fn append_claims(
        &self,
        authority_epoch: u64,
        nonces: &[[u8; 32]],
    ) -> Result<(), FinalUseError> {
        if authority_epoch == 0
            || nonces.is_empty()
            || nonces.len() > super::MAX_BATCH_CLAIMS
            || nonces.contains(&[0; 32])
            || nonces.iter().collect::<BTreeSet<_>>().len() != nonces.len()
        {
            return Err(FinalUseError::InvalidTrust);
        }
        let mut bytes = Vec::with_capacity(nonces.len() * CLAIM_FRAME_BYTES);
        for nonce in nonces {
            bytes.extend_from_slice(&authority_epoch.to_be_bytes());
            bytes.extend_from_slice(nonce);
        }
        #[cfg(unix)]
        let mut claims = self.claims.lock().map_err(|_| FinalUseError::Unavailable)?;
        #[cfg(unix)]
        let mut journal = claims.take().ok_or(FinalUseError::Unavailable)?;
        #[cfg(unix)]
        journal.revalidate(&self.root)?;
        #[cfg(unix)]
        let file = &mut journal.file;
        #[cfg(not(unix))]
        let mut file = open_private(&self.root, "authority.claims", Access::Write)?;
        #[cfg(unix)]
        if file
            .seek(SeekFrom::End(0))
            .map_err(|_| FinalUseError::Unavailable)?
            != journal.durable_length
        {
            return Err(FinalUseError::Unavailable);
        }
        #[cfg(not(unix))]
        let next = {
            let expected = self.claim_journal_bytes.load(Ordering::Relaxed);
            let observed = file
                .seek(SeekFrom::End(0))
                .map_err(|_| FinalUseError::Unavailable)?;
            if observed != expected {
                return Err(FinalUseError::InvalidTrust);
            }
            expected
                .checked_add(u64::try_from(bytes.len()).map_err(|_| FinalUseError::InvalidTrust)?)
                .ok_or(FinalUseError::InvalidTrust)?
        };
        file.write_all(&bytes)
            .and_then(|()| file.sync_all())
            .map_err(|_| FinalUseError::Unavailable)?;
        #[cfg(unix)]
        {
            journal.durable_length = journal
                .durable_length
                .checked_add(bytes.len() as u64)
                .ok_or(FinalUseError::Unavailable)?;
            journal.revalidate(&self.root)?;
            *claims = Some(journal);
        }
        #[cfg(not(unix))]
        self.claim_journal_bytes.store(next, Ordering::Relaxed);
        Ok(())
    }

    pub(super) fn verify_persisted_state(&self, state: &State) -> Result<(), FinalUseError> {
        #[cfg(unix)]
        self.revalidate_owner()?;
        let bytes = read_bounded(&self.root, "authority.json", 8 * 1024 * 1024)?;
        let stored: StoredV3 =
            serde_json::from_slice(&bytes).map_err(|_| FinalUseError::InvalidTrust)?;
        if stored.schema != self.trust.schema()
            || stored.signer_id != self.signer_id
            || stored.trust != self.trust
            || stored.head != state.head
            || !valid_head_with_profile(&stored.head, self.trust.profile())
        {
            return Err(FinalUseError::InvalidTrust);
        }
        let claims = read_bounded(
            &self.root,
            "authority.claims",
            (MAX_CLAIMS + 1) * CLAIM_FRAME_BYTES,
        )?;
        if decode_claims(&claims, state.head.authority_epoch)? != state.used_nonces {
            return Err(FinalUseError::AntiRollbackViolation);
        }
        #[cfg(unix)]
        self.revalidate_owner()?;
        Ok(())
    }

    fn persist_snapshot(&self, head: &FinalUseRevocations) -> Result<(), FinalUseError> {
        let stored = StoredV3 {
            schema: self.trust.schema(),
            signer_id: self.signer_id.clone(),
            trust: self.trust,
            head: head.clone(),
        };
        let bytes = serde_json::to_vec(&stored).map_err(|_| FinalUseError::Unavailable)?;
        let mut file = open_private(&self.root, "authority.next", Access::Create)?;
        file.set_len(/*size*/ 0)
            .map_err(|_| FinalUseError::Unavailable)?;
        file.write_all(&bytes)
            .and_then(|()| file.sync_all())
            .map_err(|_| FinalUseError::Unavailable)?;
        replace_state(&self.root, &file)?;
        io::sync_directory(&self.root)
    }

    fn read_claims(&self, authority_epoch: u64) -> Result<BTreeSet<[u8; 32]>, FinalUseError> {
        if !entry_exists(&self.root, "authority.claims")? {
            return Err(FinalUseError::InvalidTrust);
        }
        let maximum = MAX_CLAIMS
            .checked_mul(CLAIM_FRAME_BYTES)
            .and_then(|value| value.checked_add(CLAIM_FRAME_BYTES))
            .ok_or(FinalUseError::InvalidTrust)?;
        #[cfg(unix)]
        let mut file = open_private(&self.root, "authority.claims", Access::Write)?;
        #[cfg(unix)]
        let bytes = {
            let mut bytes = Vec::new();
            Read::by_ref(&mut file)
                .take(u64::try_from(maximum).map_err(|_| FinalUseError::InvalidTrust)? + 1)
                .read_to_end(&mut bytes)
                .map_err(|_| FinalUseError::Unavailable)?;
            if bytes.len() > maximum {
                return Err(FinalUseError::InvalidTrust);
            }
            bytes
        };
        #[cfg(not(unix))]
        let bytes = read_bounded(&self.root, "authority.claims", maximum)?;
        let claims = decode_claims(&bytes, authority_epoch)?;
        #[cfg(unix)]
        {
            let journal = ClaimJournal {
                file,
                durable_length: bytes.len() as u64,
            };
            journal.revalidate(&self.root)?;
            *self.claims.lock().map_err(|_| FinalUseError::Unavailable)? = Some(journal);
        }
        #[cfg(not(unix))]
        self.claim_journal_bytes.store(
            u64::try_from(bytes.len()).map_err(|_| FinalUseError::InvalidTrust)?,
            Ordering::Relaxed,
        );
        Ok(claims)
    }

    fn replace_claims(
        &self,
        authority_epoch: u64,
        claims: &BTreeSet<[u8; 32]>,
    ) -> Result<(), FinalUseError> {
        if authority_epoch == 0 || claims.len() > MAX_CLAIMS || claims.contains(&[0; 32]) {
            return Err(FinalUseError::InvalidTrust);
        }
        let next_bytes = claims
            .len()
            .checked_mul(CLAIM_FRAME_BYTES)
            .and_then(|value| u64::try_from(value).ok())
            .ok_or(FinalUseError::InvalidTrust)?;
        #[cfg(unix)]
        let mut current = self.claims.lock().map_err(|_| FinalUseError::Unavailable)?;
        #[cfg(unix)]
        if let Some(journal) = current.take() {
            journal.revalidate(&self.root)?;
        }
        let mut file = open_private(&self.root, "authority.claims.next", Access::Create)?;
        file.set_len(/*size*/ 0)
            .map_err(|_| FinalUseError::Unavailable)?;
        for nonce in claims {
            if *nonce == [0; 32] {
                return Err(FinalUseError::InvalidTrust);
            }
            file.write_all(&authority_epoch.to_be_bytes())
                .and_then(|()| file.write_all(nonce))
                .map_err(|_| FinalUseError::Unavailable)?;
        }
        file.sync_all().map_err(|_| FinalUseError::Unavailable)?;
        replace_claims(&self.root, &file)?;
        io::sync_directory(&self.root)?;
        #[cfg(unix)]
        {
            let journal = ClaimJournal {
                file,
                durable_length: next_bytes,
            };
            journal.revalidate(&self.root)?;
            *current = Some(journal);
        }
        #[cfg(not(unix))]
        self.claim_journal_bytes
            .store(next_bytes, Ordering::Relaxed);
        Ok(())
    }
}

fn decode_claims(bytes: &[u8], authority_epoch: u64) -> Result<BTreeSet<[u8; 32]>, FinalUseError> {
    if !bytes.len().is_multiple_of(CLAIM_FRAME_BYTES) {
        return Err(FinalUseError::InvalidTrust);
    }
    let mut claims = BTreeSet::new();
    for frame in bytes.as_chunks::<CLAIM_FRAME_BYTES>().0 {
        let mut epoch_bytes = [0u8; 8];
        epoch_bytes.copy_from_slice(&frame[..8]);
        let epoch = u64::from_be_bytes(epoch_bytes);
        if epoch == 0 || epoch > authority_epoch {
            return Err(FinalUseError::InvalidTrust);
        }
        if epoch == authority_epoch {
            let mut nonce = [0u8; 32];
            nonce.copy_from_slice(&frame[8..]);
            if nonce == [0; 32] || !claims.insert(nonce) {
                return Err(FinalUseError::InvalidTrust);
            }
        }
    }
    if claims.len() > MAX_CLAIMS {
        return Err(FinalUseError::InvalidTrust);
    }
    Ok(claims)
}

fn read_bounded(
    directory: &Directory,
    name: &str,
    maximum: usize,
) -> Result<Vec<u8>, FinalUseError> {
    let mut bytes = Vec::new();
    open_private(directory, name, Access::Read)?
        .take(u64::try_from(maximum).map_err(|_| FinalUseError::InvalidTrust)? + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| FinalUseError::Unavailable)?;
    if bytes.len() > maximum {
        return Err(FinalUseError::InvalidTrust);
    }
    Ok(bytes)
}

enum Access {
    Read,
    Write,
    Create,
}

#[cfg(unix)]
fn prepare_directory(root: &Path) -> Result<File, FinalUseError> {
    use std::os::unix::fs::DirBuilderExt;
    use std::os::unix::fs::MetadataExt;
    if let Err(error) = std::fs::DirBuilder::new().mode(0o700).create(root)
        && error.kind() != std::io::ErrorKind::AlreadyExists
    {
        return Err(FinalUseError::Unavailable);
    }
    let directory: File = rustix::fs::open(
        root,
        rustix::fs::OFlags::RDONLY
            | rustix::fs::OFlags::DIRECTORY
            | rustix::fs::OFlags::NOFOLLOW
            | rustix::fs::OFlags::CLOEXEC,
        rustix::fs::Mode::empty(),
    )
    .map_err(|_| FinalUseError::UnsafeStateDirectory)?
    .into();
    let metadata = directory
        .metadata()
        .map_err(|_| FinalUseError::Unavailable)?;
    if !metadata.is_dir()
        || metadata.mode() & 0o077 != 0
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(FinalUseError::UnsafeStateDirectory);
    }
    Ok(directory)
}

#[cfg(unix)]
fn open_private(directory: &File, name: &str, access: Access) -> Result<File, FinalUseError> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::os::unix::fs::MetadataExt;
    let flags = match access {
        Access::Read => OFlags::RDONLY,
        Access::Write => OFlags::RDWR,
        Access::Create => OFlags::RDWR | OFlags::CREATE,
    } | OFlags::NOFOLLOW
        | OFlags::CLOEXEC
        | OFlags::NONBLOCK;
    let file: File = rustix::fs::openat(directory, name, flags, Mode::RUSR | Mode::WUSR)
        .map_err(|_| FinalUseError::Unavailable)?
        .into();
    let metadata = file.metadata().map_err(|_| FinalUseError::Unavailable)?;
    if !metadata.is_file()
        || metadata.mode() & 0o077 != 0
        || metadata.nlink() != 1
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(FinalUseError::UnsafeStateDirectory);
    }
    Ok(file)
}

#[cfg(windows)]
fn prepare_directory(root: &Path) -> Result<File, FinalUseError> {
    windows::prepare_directory(root)
}
#[cfg(windows)]
fn open_private<'owner>(
    directory: &'owner Directory,
    name: &str,
    access: Access,
) -> Result<io::StoreFile<'owner>, FinalUseError> {
    io::open_private(directory, name, access)
}
#[cfg(all(not(unix), not(windows)))]
fn prepare_directory(_root: &Path) -> Result<File, FinalUseError> {
    Err(FinalUseError::UnsafeStateDirectory)
}
#[cfg(all(not(unix), not(windows)))]
fn open_private(_directory: &File, _name: &str, _access: Access) -> Result<File, FinalUseError> {
    Err(FinalUseError::UnsafeStateDirectory)
}

#[cfg(unix)]
fn entry_exists(directory: &File, name: &str) -> Result<bool, FinalUseError> {
    match rustix::fs::statat(directory, name, rustix::fs::AtFlags::SYMLINK_NOFOLLOW) {
        Ok(_) => Ok(true),
        Err(rustix::io::Errno::NOENT) => Ok(false),
        Err(_) => Err(FinalUseError::Unavailable),
    }
}

#[cfg(unix)]
fn replace_state(directory: &File, _stage: &File) -> Result<(), FinalUseError> {
    rustix::fs::renameat(directory, "authority.next", directory, "authority.json")
        .map_err(|_| FinalUseError::Unavailable)
}

#[cfg(unix)]
fn replace_claims(directory: &File, _stage: &File) -> Result<(), FinalUseError> {
    rustix::fs::renameat(
        directory,
        "authority.claims.next",
        directory,
        "authority.claims",
    )
    .map_err(|_| FinalUseError::Unavailable)
}

#[cfg(windows)]
fn entry_exists(directory: &Directory, name: &str) -> Result<bool, FinalUseError> {
    io::entry_exists(directory, name)
}
#[cfg(windows)]
fn replace_state(directory: &Directory, stage: &io::StoreFile<'_>) -> Result<(), FinalUseError> {
    io::replace_state(directory, stage)
}
#[cfg(windows)]
fn replace_claims(directory: &Directory, stage: &io::StoreFile<'_>) -> Result<(), FinalUseError> {
    io::replace_claims(directory, stage)
}
#[cfg(all(not(unix), not(windows)))]
fn entry_exists(_directory: &File, _name: &str) -> Result<bool, FinalUseError> {
    Err(FinalUseError::UnsafeStateDirectory)
}
#[cfg(all(not(unix), not(windows)))]
fn replace_state(_directory: &File, _stage: &File) -> Result<(), FinalUseError> {
    Err(FinalUseError::UnsafeStateDirectory)
}
#[cfg(all(not(unix), not(windows)))]
fn replace_claims(_directory: &File, _stage: &File) -> Result<(), FinalUseError> {
    Err(FinalUseError::UnsafeStateDirectory)
}

#[cfg(all(test, unix))]
#[path = "final_use_store_tests.rs"]
mod tests;
