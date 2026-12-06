//! Durable single-scope Control ledger. NDU route cutover and checkpoint
//! publication share one exclusive owner lock, journal and fsync boundary.
//! A separate CNS route writer bypassing this owner is not atomic.

use std::fs::File;
#[cfg(unix)]
use std::fs::{self};
#[cfg(unix)]
use std::io::BufRead;
#[cfg(unix)]
use std::io::BufReader;
#[cfg(unix)]
use std::io::Read;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::FileExt;
#[cfg(unix)]
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
#[cfg(unix)]
use std::str::FromStr;
use std::sync::Mutex;

use codex_hepta_types::Digest32;
use codex_hepta_types::NduSnapshotRefV1;

const MAX_BYTES: u64 = 64 * 1024 * 1024;
const MAX_ROW: usize = 2048;
// An original "NDUW1|<u64 device>|<u64 inode>\n" marker fits within 48 bytes.
// Fixed stack storage avoids heap allocation in the hot Neuron CAS lane.
#[cfg(unix)]
const MAX_CONTROL_OWNER_MARKER_BYTES: usize = 64;
const DOMAIN: &[u8] = b"hepta.control.ndu-publication.v1";

use crate::ndu_publication_contract::NduPublicationErrorV1;
use crate::ndu_publication_contract::NduPublicationLocalFrontierV1;
use crate::ndu_publication_contract::NduPublicationPendingBeginV1;

#[cfg(unix)]
mod identity;
mod inspector;
mod journal;
mod opening;
mod readback;
mod state;

#[cfg(all(unix, test))]
use identity::control_original_owner_uid_matches_euid;
#[cfg(unix)]
use identity::control_owner_file_identity;
#[cfg(unix)]
use identity::control_parent_dir_identity;
#[cfg(unix)]
use identity::encode_control_owner_marker_v1;
use journal::Event;
#[cfg(unix)]
use journal::PendingCutover;
#[cfg(unix)]
use journal::decode;
use journal::event_hash;
use journal::original_cns_receipt_binding;
#[cfg(unix)]
use journal::validate_replay;
use state::State;

/// Per-scope durable Control owner. A canonical recovered snapshot and
/// checkpoint MUST be independently authenticated before opening this journal.
#[derive(Debug)]
pub struct NduPublicationOwnerV1 {
    state: Mutex<State>,
}

impl NduPublicationOwnerV1 {
    pub fn current(&self) -> Result<(NduSnapshotRefV1, Digest32), NduPublicationErrorV1> {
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
        Ok((state.snapshot.clone(), state.checkpoint))
    }

    /// Compatibility-only name. The old single-phase API could write a
    /// successful route cutover without a durable pre-effect Prepare, which
    /// left an ambiguous crash window and bypassed the Neuron Control lane.
    /// It is permanently non-authorizing; callers must migrate to the
    /// separately reviewed fsynced Begin/physical-effect/Commit protocol.
    #[deprecated(note = "single-phase CNS publication is denied; use guarded durable handoff")]
    pub fn publish_cutover(
        &self,
        _expected: &NduSnapshotRefV1,
        _expected_checkpoint: Digest32,
        _next: NduSnapshotRefV1,
        _migrated_checkpoint: Digest32,
    ) -> Result<Digest32, NduPublicationErrorV1> {
        Err(NduPublicationErrorV1::Unsupported)
    }

    /// Transactional adapter for a *real* external CNS owner. Write a
    /// durable, fsynced Begin first, while holding the SAME Control mutex
    /// used by Neuron checkpoint CAS. A sticky pending fence then allows
    /// releasing that mutex before slow external I/O; all competing Neuron
    /// CAS and Control reads return Indeterminate until Commit is durable.
    /// The trusted caller must execute the real runtime cutover, verify
    /// its ORIGINAL signed receipt against independently pinned runtime
    /// authority, perform a fresh durable readback and return the exact original
    /// receipt bytes in the closure. Control records their domain-separated
    /// digest in C to bind the WAL to that external evidence; this hash is
    /// NOT itself proof of signature validity or production authorization.
    /// An empty, truncated or oversized receipt leaves Begin unresolved.
    ///
    /// Any failure or crash after Begin permanently quarantines this owner
    /// until an independently witnessed reconciliation; neither route nor
    /// model effects may be automatically retried on restart.
    /// Research-only Control WAL exercised with explicit test fixtures. Do
    /// not expose a public closure that can self-assert unsigned CNS success:
    /// real activation requires a separately reviewed original-owner signed
    /// receipt verifier and an atomic Final-use/Control integration.
    #[cfg(test)]
    pub(crate) fn publish_cutover_with_external_effect<T, E: std::fmt::Display>(
        &self,
        expected: &NduSnapshotRefV1,
        expected_checkpoint: Digest32,
        next: NduSnapshotRefV1,
        migrated_checkpoint: Digest32,
        apply_original_runtime_once: impl FnOnce() -> Result<(T, Vec<u8>), E>,
    ) -> Result<(T, Digest32), NduPublicationErrorV1> {
        next.validate()
            .map_err(|_| NduPublicationErrorV1::Invalid)?;
        if migrated_checkpoint.is_zero() {
            return Err(NduPublicationErrorV1::Invalid);
        }
        let mut state = self
            .state
            .lock()
            .map_err(|_| NduPublicationErrorV1::Poisoned)?;
        if state.poisoned {
            return Err(NduPublicationErrorV1::Poisoned);
        }
        if state.pending_cutover {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        if state.snapshot != *expected
            || state.checkpoint != expected_checkpoint
            || next.scope_id != expected.scope_id
            // A new NDU owner or policy needs an independently signed
            // handoff protocol. Until then never silently change trust roots.
            || next.owner_id != expected.owner_id
            || next.policy_digest != expected.policy_digest
            || next.generation < expected.generation
            || next.route_fence <= expected.route_fence
            || next.revocation_epoch < expected.revocation_epoch
        {
            return Err(NduPublicationErrorV1::Stale);
        }
        let successor = next
            .semantic_digest()
            .map_err(|_| NduPublicationErrorV1::Invalid)?;
        // Reserve two WAL sequences and the maximum bytes of BOTH Begin and
        // Commit before the original external CNS effect. A known exhausted
        // journal must never accept a Begin it cannot safely resolve.
        if state.sequence.checked_add(2).is_none()
            || state
                .bytes
                .checked_add(2 * MAX_ROW as u64)
                .is_none_or(|total| total > MAX_BYTES)
        {
            return Err(NduPublicationErrorV1::Capacity);
        }
        // A failed fsync makes the business effect inadmissible; do not run
        // the closure until Begin itself has been durably committed.
        state.append(
            'B',
            successor,
            expected_checkpoint,
            migrated_checkpoint,
            Digest32::ZERO,
            Digest32::ZERO,
        )?;
        state.pending_cutover = true;
        // The durable pending flag, not a mutex held over external runtime I/O,
        // fences model CAS and all other cutovers. Callback readback may safely
        // reenter Control and receive Indeterminate instead of deadlocking.
        drop(state);
        let actual_result = apply_original_runtime_once();
        let mut state = self
            .state
            .lock()
            .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
        if !state.pending_cutover {
            state.poisoned = true;
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        let (actual, original_receipt_bytes) = match actual_result {
            Ok(receipt) => receipt,
            Err(_) => {
                state.poisoned = true;
                return Err(NduPublicationErrorV1::Indeterminate);
            }
        };
        // Original CNS attestations include authenticated operation bindings
        // and a runtime signature. Control never treats a short opaque OK or a
        // caller-supplied digest as a physical completion receipt.
        let original_receipt_digest = match original_cns_receipt_binding(&original_receipt_bytes) {
            Ok(digest) => digest,
            Err(_) => {
                state.poisoned = true;
                return Err(NduPublicationErrorV1::Indeterminate);
            }
        };
        // A rejected Commit is indeterminate even if the external runtime
        // succeeded. Never let another model tick or cutover enter this lane.
        let committed = match state.append(
            'C',
            successor,
            expected_checkpoint,
            migrated_checkpoint,
            original_receipt_digest,
            Digest32::ZERO,
        ) {
            Ok(receipt) => receipt,
            Err(_) => {
                state.poisoned = true;
                return Err(NduPublicationErrorV1::Indeterminate);
            }
        };
        state.snapshot = next;
        state.pending_cutover = false;
        Ok((actual, committed))
    }

    pub fn compare_and_publish_checkpoint(
        &self,
        expected: &NduSnapshotRefV1,
        read: Digest32,
        tick: Digest32,
        before: Digest32,
        after: Digest32,
    ) -> Result<Digest32, NduPublicationErrorV1> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| NduPublicationErrorV1::Poisoned)?;
        if state.poisoned {
            return Err(NduPublicationErrorV1::Poisoned);
        }
        if state.pending_cutover {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        if state.snapshot != *expected || state.checkpoint != before {
            return Err(NduPublicationErrorV1::Stale);
        }
        if read.is_zero() || tick.is_zero() || after.is_zero() || after == before {
            return Err(NduPublicationErrorV1::Invalid);
        }
        let digest = expected
            .semantic_digest()
            .map_err(|_| NduPublicationErrorV1::Invalid)?;
        state.append('P', digest, before, after, read, tick)
    }
}

#[cfg(test)]
#[path = "ndu_publication_tests.rs"]
mod tests;
