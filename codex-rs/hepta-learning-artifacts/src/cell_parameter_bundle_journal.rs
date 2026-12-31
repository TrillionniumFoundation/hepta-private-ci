//! Bundle-only durable append and cold replay through the original owner.
//! The host supplies the original regular file and independent CURRENT witness,
//! and durably retains their names/directories. This is not Cell state adoption,
//! artifact selection, a Memory grant, or an original-observation loader.

use crate::CellParameterBundleAppendDispositionV1;
use crate::CellParameterBundleOwnerV1;
use crate::CellParameterBundlePublishRequestV1;
use crate::CellParameterBundleReceiptV1;
use crate::CreateOnlyArtifactFile;
use crate::cell_parameter_bundle_journal_codec::decode_record;
use crate::cell_parameter_bundle_journal_codec::encode_record;
use crate::cell_parameter_bundle_journal_codec::encode_request;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalAnchorV1 as Anchor;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalErrorV1 as E;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalIdentityV1 as Identity;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalWitnessV1;
use crate::cell_parameter_bundle_journal_types::HEADER_BYTES;
use crate::cell_parameter_bundle_journal_types::MAX_FRAME_BYTES;
use crate::cell_parameter_bundle_journal_types::MAX_JOURNAL_BYTES;
use crate::cell_parameter_bundle_journal_types::check_limit;
use crate::storage::LockKind;
use crate::storage::LockedFile;
use crate::storage::lock;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

const MAGIC: &[u8; 8] = b"HPTABJ01";

/// Sole durable wrapper. It never lends mutable access to the underlying owner.
/// A successful publish has both a synced original frame and durable witness.
pub struct CellParameterBundleJournalV1<W: CellBundleJournalWitnessV1> {
    file: LockedFile,
    witness: W,
    identity: Identity,
    owner: CellParameterBundleOwnerV1,
    anchor: Option<Anchor>,
    length: u64,
    max_records: usize,
    healthy: bool,
}

impl<W: CellBundleJournalWitnessV1> CellParameterBundleJournalV1<W> {
    /// Explicit fresh creation; never use a replacement witness to recover an
    /// existing journal. Parent-directory durability remains the host's duty.
    pub fn create(
        file: CreateOnlyArtifactFile,
        witness: W,
        identity: Identity,
        max_records: usize,
    ) -> Result<Self, E> {
        identity.validate()?;
        check_limit(max_records)?;
        if witness.identity() != identity || witness.current()?.is_some() {
            return Err(E::WitnessConflict);
        }
        let mut file = lock(file.0, LockKind::Exclusive)?;
        if file.0.metadata()?.len() != 0 {
            return Err(E::Corrupt);
        }
        file.0
            .write_all(&identity.header(MAGIC))
            .and_then(|()| file.0.sync_all())
            .map_err(|error| E::CommitUncertain(Box::new(error.into())))?;
        let mut journal = Self {
            file,
            witness,
            identity,
            owner: CellParameterBundleOwnerV1::new(identity.scope_digest)?,
            anchor: None,
            length: HEADER_BYTES as u64,
            max_records,
            healthy: false,
        };
        journal.recover()?;
        Ok(journal)
    }

    /// Reopen original nonempty storage. Cold replay executes the real publish
    /// contract for every retained full request and compares the full receipt.
    pub fn open(file: File, witness: W, identity: Identity, max_records: usize) -> Result<Self, E> {
        identity.validate()?;
        check_limit(max_records)?;
        if witness.identity() != identity {
            return Err(E::Identity);
        }
        let mut journal = Self {
            file: lock(file, LockKind::Exclusive)?,
            witness,
            identity,
            owner: CellParameterBundleOwnerV1::new(identity.scope_digest)?,
            anchor: None,
            length: 0,
            max_records,
            healthy: false,
        };
        journal.recover()?;
        Ok(journal)
    }

    /// A read-only owner view, not a standalone durable snapshot or authority.
    pub fn owner(&self) -> Result<&CellParameterBundleOwnerV1, E> {
        self.require_current()?;
        Ok(&self.owner)
    }

    pub fn current_anchor(&self) -> Result<Option<Anchor>, E> {
        self.require_current()?;
        Ok(self.anchor)
    }

    /// Exact old operation replay returns the original owner's replay receipt
    /// without appending a frame, even after later successors or at capacity.
    pub fn publish(
        &mut self,
        request: CellParameterBundlePublishRequestV1,
    ) -> Result<CellParameterBundleReceiptV1, E> {
        self.require_current()?;
        encode_request(&request)?;
        let mut staged = self.owner.clone();
        let receipt = staged.publish(request.clone())?;
        if receipt.disposition == CellParameterBundleAppendDispositionV1::IdempotentReplay {
            return Ok(receipt);
        }
        let payload = encode_record(&request, &receipt)?;
        let next = frame_anchor(self.identity, self.anchor, &payload, receipt.head_digest)?;
        if next.sequence > self.max_records as u64
            || self.length + payload.len() as u64 + 36 > MAX_JOURNAL_BYTES
        {
            return Err(E::Capacity);
        }
        let mut frame = (payload.len() as u32).to_be_bytes().to_vec();
        frame.extend_from_slice(&payload);
        frame.extend_from_slice(next.frame_digest.as_array());
        self.healthy = false;
        let persist = (|| -> Result<(), E> {
            if self.file.0.metadata()?.len() != self.length {
                return Err(E::Corrupt);
            }
            self.file.0.seek(SeekFrom::Start(self.length))?;
            self.file.0.write_all(&frame)?;
            self.file.0.sync_all()?;
            self.witness.compare_and_swap(self.anchor, next)?;
            if self.witness.current()? != Some(next) {
                return Err(E::WitnessConflict);
            }
            Ok(())
        })();
        if let Err(error) = persist {
            return Err(E::CommitUncertain(Box::new(error)));
        }
        self.owner = staged;
        self.anchor = Some(next);
        self.length += frame.len() as u64;
        self.healthy = true;
        Ok(receipt)
    }

    pub fn replay_receipt(
        &self,
        receipt: &CellParameterBundleReceiptV1,
    ) -> Result<CellParameterBundleReceiptV1, E> {
        self.require_current()?;
        Ok(self.owner.replay_receipt(receipt)?)
    }

    /// Recover after uncertain append without repeating model/tool work. Verify
    /// all witnessed history before trimming an incomplete unwitnessed tail.
    /// At most one complete unwitnessed frame can follow this writer's fence.
    pub fn recover(&mut self) -> Result<(), E> {
        self.healthy = false;
        if self.witness.identity() != self.identity {
            return Err(E::Identity);
        }
        let expected = self.witness.current()?;
        let replay = self.read_original(expected)?;
        if self.witness.current()? != expected {
            return Err(E::WitnessConflict);
        }
        if self.file.0.metadata()?.len() != replay.observed_length {
            return Err(E::Corrupt);
        }
        let retain = (|| -> Result<(), E> {
            if replay.length != replay.observed_length {
                self.file.0.set_len(replay.length)?;
            }
            self.file.0.sync_all()?;
            if replay.anchor != expected {
                let next = replay.anchor.ok_or(E::AcknowledgedHistoryMissing)?;
                next.validate(expected)?;
                self.witness.compare_and_swap(expected, next)?;
            }
            if self.witness.current()? != replay.anchor {
                return Err(E::WitnessConflict);
            }
            Ok(())
        })();
        if let Err(error) = retain {
            return Err(E::CommitUncertain(Box::new(error)));
        }
        self.owner = replay.owner;
        self.anchor = replay.anchor;
        self.length = replay.length;
        self.healthy = true;
        Ok(())
    }

    fn require_current(&self) -> Result<(), E> {
        if !self.healthy {
            return Err(E::RecoveryRequired);
        }
        if self.witness.identity() != self.identity || self.witness.current()? != self.anchor {
            return Err(E::WitnessConflict);
        }
        if self.file.0.metadata()?.len() != self.length {
            return Err(E::Corrupt);
        }
        Ok(())
    }

    fn read_original(&mut self, expected: Option<Anchor>) -> Result<Replay, E> {
        let size = self.file.0.metadata()?.len();
        if size > MAX_JOURNAL_BYTES {
            return Err(E::Capacity);
        }
        if size < HEADER_BYTES as u64 {
            return Err(if expected.is_some() {
                E::AcknowledgedHistoryMissing
            } else {
                E::Corrupt
            });
        }
        self.file.0.rewind()?;
        let mut header = [0; HEADER_BYTES];
        self.file.0.read_exact(&mut header)?;
        if header.as_slice() != self.identity.header(MAGIC).as_slice() {
            return Err(E::Identity);
        }
        let mut owner = CellParameterBundleOwnerV1::new(self.identity.scope_digest)?;
        let mut anchor = None;
        let mut length = HEADER_BYTES as u64;
        let mut witnessed = expected.is_none();
        while length < size {
            if size - length < 4 {
                break;
            }
            let mut prefix = [0; 4];
            self.file.0.read_exact(&mut prefix)?;
            let count = u32::from_be_bytes(prefix) as usize;
            if !(1..=MAX_FRAME_BYTES).contains(&count) {
                return Err(E::Corrupt);
            }
            if size - length < count as u64 + 36 {
                break;
            }
            if owner.records().len() >= self.max_records {
                return Err(E::Capacity);
            }
            let mut payload = vec![0; count];
            self.file.0.read_exact(&mut payload)?;
            let mut stored_digest = [0; 32];
            self.file.0.read_exact(&mut stored_digest)?;
            let (request, stored_receipt) = decode_record(&payload)?;
            let actual = owner.publish(request)?;
            if actual != stored_receipt
                || actual.disposition != CellParameterBundleAppendDispositionV1::Appended
            {
                return Err(E::Corrupt);
            }
            let next = frame_anchor(self.identity, anchor, &payload, actual.head_digest)?;
            if next.frame_digest.as_array() != &stored_digest {
                return Err(E::Corrupt);
            }
            anchor = Some(next);
            witnessed |= anchor == expected;
            length += count as u64 + 36;
        }
        if !witnessed {
            return Err(E::AcknowledgedHistoryMissing);
        }
        // More than one not-yet-witnessed full frame cannot be produced by this
        // writer: the first failed CAS fences subsequent publication.
        if anchor != expected {
            anchor
                .ok_or(E::AcknowledgedHistoryMissing)?
                .validate(expected)?;
        }
        Ok(Replay {
            owner,
            anchor,
            length,
            observed_length: size,
        })
    }
}

struct Replay {
    owner: CellParameterBundleOwnerV1,
    anchor: Option<Anchor>,
    length: u64,
    observed_length: u64,
}

fn frame_anchor(
    identity: Identity,
    previous: Option<Anchor>,
    payload: &[u8],
    owner_head_digest: Digest32,
) -> Result<Anchor, E> {
    let sequence = previous
        .map_or(Some(1), |p| p.sequence.checked_add(1))
        .ok_or(E::Capacity)?;
    let predecessor = previous.map_or(Digest32::ZERO, |p| p.frame_digest);
    let frame_digest = Digest32::of_parts(&[
        b"hepta.cell-bundle.journal-frame.v1\0",
        identity.scope_digest.as_array(),
        identity.storage_binding.as_array(),
        &sequence.to_be_bytes(),
        predecessor.as_array(),
        owner_head_digest.as_array(),
        payload,
    ]);
    let next = Anchor {
        sequence,
        frame_digest,
        owner_head_digest,
    };
    next.validate(previous)?;
    Ok(next)
}

#[cfg(test)]
#[path = "cell_parameter_bundle_journal_tests.rs"]
mod tests;
