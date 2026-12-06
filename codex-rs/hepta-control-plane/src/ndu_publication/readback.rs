use super::Digest32;
use super::NduPublicationErrorV1;
use super::NduPublicationLocalFrontierV1;
use super::NduPublicationOwnerV1;
#[cfg(unix)]
use super::control_owner_file_identity;
#[cfg(unix)]
use super::original_cns_receipt_binding;

impl NduPublicationOwnerV1 {
    /// Original Control owner Actor readback. Scans and replays only already
    /// fsynced WAL bytes from its pinned file descriptor; does not flush
    /// staging, seek the shared descriptor, issue signatures or mutate CNS.
    /// An unresolved B/C handoff and any earlier-prefix corruption deny.
    #[cfg(unix)]
    pub fn read_original_local_frontier_v1(
        &self,
    ) -> Result<NduPublicationLocalFrontierV1, NduPublicationErrorV1> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| NduPublicationErrorV1::Poisoned)?;
        if state.poisoned {
            return Err(NduPublicationErrorV1::Poisoned);
        }
        if let Err(error) = state.verify_original_paths(state.bytes, state.sequence, state.head) {
            state.poisoned = true;
            return Err(error);
        }
        if state.pending_cutover {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        if let Err(error) = state.verify_original_full_history() {
            state.poisoned = true;
            return Err(error);
        }
        let identities =
            control_owner_file_identity(&state.file, &state.journal_path).and_then(|wal| {
                control_owner_file_identity(&state.owner_lock, &state.lock_path)
                    .map(|marker| (wal, marker))
            });
        let ((wal_device, wal_inode), (marker_device, marker_inode)) = match identities {
            Ok(identities) => identities,
            Err(error) => {
                state.poisoned = true;
                return Err(error);
            }
        };
        if let Err(error) = state.verify_original_paths(state.bytes, state.sequence, state.head) {
            state.poisoned = true;
            return Err(error);
        }
        Ok(NduPublicationLocalFrontierV1 {
            snapshot: state.snapshot.clone(),
            checkpoint: state.checkpoint,
            sequence: state.sequence,
            head: state.head,
            wal_bytes: state.bytes,
            wal_device,
            wal_inode,
            marker_device,
            marker_inode,
            original_cns_receipt_binding: state.last_cns_original_receipt_binding,
        })
    }

    #[cfg(not(unix))]
    pub fn read_original_local_frontier_v1(
        &self,
    ) -> Result<NduPublicationLocalFrontierV1, NduPublicationErrorV1> {
        Err(NduPublicationErrorV1::Unsupported)
    }

    /// Read-only reference for independent Observer verification of the
    /// original signed CNS commit. This is a digest of exact runtime-owner
    /// receipt bytes, NOT an attestation, capability, or physical state proof.
    /// The Observer still needs original pinned signature and live readback.
    pub fn last_cns_original_receipt_binding(
        &self,
    ) -> Result<Option<Digest32>, NduPublicationErrorV1> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| NduPublicationErrorV1::Poisoned)?;
        if state.poisoned {
            return Err(NduPublicationErrorV1::Poisoned);
        }
        if let Err(error) = state.verify_original_paths(state.bytes, state.sequence, state.head) {
            state.poisoned = true;
            return Err(error);
        }
        if state.pending_cutover {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        Ok(state.last_cns_original_receipt_binding)
    }

    /// Compatibility read-only check. The returned equality is never an
    /// independent signed CNS runtime receipt or a physical cutover grant.
    /// Preserve the original public Result<(), _> API for existing readers.
    pub fn verify_original_cns_receipt_binding(
        &self,
        externally_verified_original_receipt_bytes: &[u8],
    ) -> Result<(), NduPublicationErrorV1> {
        self.verify_original_cns_receipt_frontier_v1(externally_verified_original_receipt_bytes)
            .map(|_| ())
    }

    /// Atomic original Control WAL readback for an independently authenticated
    /// CNS receipt. Signature verification and live route proof are owned by
    /// the external CNS witness; this output itself is LOCAL and UNSIGNED.
    /// Control Commit's immutable WAL evidence link. The caller must have
    /// *already verified* the original runtime key, exact commit identity and
    /// fresh serving-state readback. This byte comparison does none of those
    /// authorizations and cannot itself activate a split.
    #[cfg(unix)]
    pub fn verify_original_cns_receipt_frontier_v1(
        &self,
        externally_verified_original_receipt_bytes: &[u8],
    ) -> Result<NduPublicationLocalFrontierV1, NduPublicationErrorV1> {
        // A separate last_binding() call would release the Control mutex
        // before comparing bytes, allowing a new fsynced C record between
        // the two reads. Compare against exactly one locked live frontier.
        let mut state = self
            .state
            .lock()
            .map_err(|_| NduPublicationErrorV1::Poisoned)?;
        if state.poisoned {
            return Err(NduPublicationErrorV1::Poisoned);
        }
        if let Err(error) = state.verify_original_paths(state.bytes, state.sequence, state.head) {
            state.poisoned = true;
            return Err(error);
        }
        if state.pending_cutover {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        // A valid terminal row is not proof of an unmodified older prefix.
        // The signed original CNS/Control join must replay the real Control
        // history before accepting the cached Commit receipt binding.
        if let Err(error) = state.verify_original_full_history() {
            state.poisoned = true;
            return Err(error);
        }
        let expected = state
            .last_cns_original_receipt_binding
            .ok_or(NduPublicationErrorV1::Stale)?;
        let observed = original_cns_receipt_binding(externally_verified_original_receipt_bytes)?;
        if expected != observed {
            return Err(NduPublicationErrorV1::Stale);
        }
        // The checksum was computed while holding the Control mutex. A
        // concurrent pathname replacement is still possible; recheck the
        // original WAL and persistent writer lock before reporting equality.
        if let Err(error) = state.verify_original_paths(state.bytes, state.sequence, state.head) {
            state.poisoned = true;
            return Err(error);
        }
        let identities =
            control_owner_file_identity(&state.file, &state.journal_path).and_then(|wal| {
                control_owner_file_identity(&state.owner_lock, &state.lock_path)
                    .map(|marker| (wal, marker))
            });
        let ((wal_device, wal_inode), (marker_device, marker_inode)) = match identities {
            Ok(identities) => identities,
            Err(error) => {
                state.poisoned = true;
                return Err(error);
            }
        };
        Ok(NduPublicationLocalFrontierV1 {
            snapshot: state.snapshot.clone(),
            checkpoint: state.checkpoint,
            sequence: state.sequence,
            head: state.head,
            wal_bytes: state.bytes,
            wal_device,
            wal_inode,
            marker_device,
            marker_inode,
            original_cns_receipt_binding: state.last_cns_original_receipt_binding,
        })
    }

    #[cfg(not(unix))]
    pub fn verify_original_cns_receipt_frontier_v1(
        &self,
        _externally_verified_original_receipt_bytes: &[u8],
    ) -> Result<NduPublicationLocalFrontierV1, NduPublicationErrorV1> {
        Err(NduPublicationErrorV1::Unsupported)
    }
}
