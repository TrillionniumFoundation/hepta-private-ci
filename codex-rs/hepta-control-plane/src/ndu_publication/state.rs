use super::Digest32;
use super::Event;
use super::File;
#[cfg(unix)]
use super::FileExt;
use super::MAX_BYTES;
#[cfg(unix)]
use super::MAX_CONTROL_OWNER_MARKER_BYTES;
use super::MAX_ROW;
use super::NduPublicationErrorV1;
use super::NduSnapshotRefV1;
use super::PathBuf;
#[cfg(unix)]
use super::PendingCutover;
use super::Write;
#[cfg(unix)]
use super::control_owner_file_identity;
#[cfg(unix)]
use super::decode;
#[cfg(unix)]
use super::encode_control_owner_marker_v1;
use super::event_hash;
#[cfg(unix)]
use super::validate_replay;

#[derive(Debug)]
pub(super) struct State {
    pub(super) file: File,
    // The independent persistent writer lock survives WAL deletion/replacement.
    pub(super) owner_lock: File,
    pub(super) journal_path: PathBuf,
    pub(super) lock_path: PathBuf,
    pub(super) snapshot: NduSnapshotRefV1,
    pub(super) checkpoint: Digest32,
    pub(super) sequence: u64,
    pub(super) head: Digest32,
    pub(super) bytes: u64,
    pub(super) poisoned: bool,
    // Durable B is fsynced, physical effect and original receipt are unresolved.
    // This is a sticky publication fence even while the mutex is released.
    pub(super) pending_cutover: bool,
    // Hash of latest fsynced original CNS owner receipt bytes, not authority.
    pub(super) last_cns_original_receipt_binding: Option<Digest32>,
}
impl State {
    #[cfg(unix)]
    pub(super) fn verify_original_paths(
        &self,
        expected_bytes: u64,
        expected_sequence: u64,
        expected_head: Digest32,
    ) -> Result<(), NduPublicationErrorV1> {
        self.verify_original_paths_with_identity_hook(
            expected_bytes,
            expected_sequence,
            expected_head,
            || {},
        )
    }

    /// The callback is only a deterministic filesystem fault-injection seam.
    /// Production always supplies a no-op; it grants no mutation authority.
    #[cfg(unix)]
    pub(super) fn verify_original_paths_with_identity_hook(
        &self,
        expected_bytes: u64,
        expected_sequence: u64,
        expected_head: Digest32,
        after_first_identity: impl FnOnce(),
    ) -> Result<(), NduPublicationErrorV1> {
        let (device, inode) = control_owner_file_identity(&self.file, &self.journal_path)?;
        control_owner_file_identity(&self.owner_lock, &self.lock_path)?;
        after_first_identity();
        let (expected, expected_len) = encode_control_owner_marker_v1(device, inode)?;
        if self
            .owner_lock
            .metadata()
            .map_err(|_| NduPublicationErrorV1::Indeterminate)?
            .len()
            != expected_len as u64
        {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        // Never resolve the owner-lock pathname again to read its contents.
        // A renamed/replaced path after fstat/lstat can contain identical
        // bytes on a DIFFERENT inode. Positional reads preserve the one
        // original locked FD and do not mutate its shared cursor.
        let mut recorded = [0_u8; MAX_CONTROL_OWNER_MARKER_BYTES];
        self.owner_lock
            .read_exact_at(&mut recorded[..expected_len], 0)
            .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
        if recorded[..expected_len] != expected[..expected_len]
            || self
                .file
                .metadata()
                .map_err(|_| NduPublicationErrorV1::Indeterminate)?
                .len()
                != expected_bytes
        {
            return Err(NduPublicationErrorV1::Indeterminate);
        }

        // Same-inode truncation or rewrite can evade an inode-only fence.
        // Check only the fsynced last hash-chain row (at most MAX_ROW bytes).
        if expected_sequence == 0 {
            if expected_bytes != 0 || !expected_head.is_zero() {
                return Err(NduPublicationErrorV1::Indeterminate);
            }
        } else {
            if expected_bytes == 0 || expected_head.is_zero() {
                return Err(NduPublicationErrorV1::Indeterminate);
            }
            let tail_bytes = expected_bytes.min(MAX_ROW as u64) as usize;
            // A live Neuron tick verifies this bounded original WAL tail.
            // Use the stack instead of allocating a Vec for every CAS/read.
            let mut tail_storage = [0_u8; MAX_ROW];
            let tail = &mut tail_storage[..tail_bytes];
            self.file
                .read_exact_at(tail, expected_bytes - tail_bytes as u64)
                .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
            if tail.last() != Some(&b'\n') {
                return Err(NduPublicationErrorV1::Indeterminate);
            }
            let start = tail[..tail_bytes - 1]
                .iter()
                .rposition(|byte| *byte == b'\n')
                .map_or(0, |position| position + 1);
            let row = std::str::from_utf8(&tail[start..tail_bytes - 1])
                .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
            let last = decode(row).map_err(|_| NduPublicationErrorV1::Indeterminate)?;
            if last.sequence != expected_sequence
                || last.head != expected_head
                || last.head != event_hash(&last)
            {
                return Err(NduPublicationErrorV1::Indeterminate);
            }
        }
        if self
            .file
            .metadata()
            .map_err(|_| NduPublicationErrorV1::Indeterminate)?
            .len()
            != expected_bytes
        {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        // A second filename-to-descriptor check rejects a directory entry
        // swap after the first identity witness but before marker read/tail
        // verification. This remains a local check, not independent custody.
        control_owner_file_identity(&self.file, &self.journal_path)?;
        control_owner_file_identity(&self.owner_lock, &self.lock_path)?;
        Ok(())
    }

    /// Replay the *entire original locked WAL inode* without cloning its open
    /// file description or changing the serving append cursor. A terminal
    /// hash/size/inode pin by itself cannot detect corruption of an older row.
    /// This bounded scan is for read-only evidence collection, never the hot
    /// Neuron checkpoint publication path.
    #[cfg(unix)]
    pub(super) fn verify_original_full_history(&self) -> Result<(), NduPublicationErrorV1> {
        if self.bytes == 0 || self.bytes > MAX_BYTES {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        let mut row = Vec::with_capacity(MAX_ROW);
        let mut block = [0_u8; 8192];
        let mut offset = 0_u64;
        let mut sequence = 0_u64;
        let mut head = Digest32::ZERO;
        let mut current = None;
        let mut checkpoint = Digest32::ZERO;
        let mut pending = None;
        let mut original_binding = None;

        while offset < self.bytes {
            let length = (self.bytes - offset).min(block.len() as u64) as usize;
            self.file
                .read_exact_at(&mut block[..length], offset)
                .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
            for &byte in &block[..length] {
                if row.len() == MAX_ROW {
                    return Err(NduPublicationErrorV1::Indeterminate);
                }
                row.push(byte);
                if byte != b'\n' {
                    continue;
                }
                let text = std::str::from_utf8(&row[..row.len() - 1])
                    .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
                let event = decode(text).map_err(|_| NduPublicationErrorV1::Indeterminate)?;
                if event.sequence
                    != sequence
                        .checked_add(1)
                        .ok_or(NduPublicationErrorV1::Indeterminate)?
                    || event.previous != head
                    || event.head != event_hash(&event)
                {
                    return Err(NduPublicationErrorV1::Indeterminate);
                }
                validate_replay(&event, current, checkpoint, pending)
                    .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
                sequence = event.sequence;
                head = event.head;
                match event.kind {
                    'B' => {
                        pending = Some(PendingCutover {
                            successor: event.snapshot,
                            previous_checkpoint: event.before,
                            migrated_checkpoint: event.after,
                        });
                    }
                    'C' => {
                        pending = None;
                        current = Some(event.snapshot);
                        checkpoint = event.after;
                        original_binding = Some(event.read);
                    }
                    _ => {
                        current = Some(event.snapshot);
                        checkpoint = event.after;
                    }
                }
                row.clear();
            }
            offset += length as u64;
        }

        let expected_snapshot = self
            .snapshot
            .semantic_digest()
            .map_err(|_| NduPublicationErrorV1::Indeterminate)?;
        if !row.is_empty()
            || pending.is_some()
            || current != Some(expected_snapshot)
            || checkpoint != self.checkpoint
            || sequence != self.sequence
            || head != self.head
            || original_binding != self.last_cns_original_receipt_binding
        {
            return Err(NduPublicationErrorV1::Indeterminate);
        }
        Ok(())
    }

    #[cfg(not(unix))]
    pub(super) fn verify_original_paths(
        &self,
        _expected_bytes: u64,
        _expected_sequence: u64,
        _expected_head: Digest32,
    ) -> Result<(), NduPublicationErrorV1> {
        Err(NduPublicationErrorV1::Unsupported)
    }

    pub(super) fn append(
        &mut self,
        kind: char,
        snapshot: Digest32,
        before: Digest32,
        after: Digest32,
        read: Digest32,
        tick: Digest32,
    ) -> Result<Digest32, NduPublicationErrorV1> {
        if self.poisoned {
            return Err(NduPublicationErrorV1::Poisoned);
        }
        if let Err(error) = self.verify_original_paths(self.bytes, self.sequence, self.head) {
            self.poisoned = true;
            return Err(error);
        }
        let sequence = self
            .sequence
            .checked_add(1)
            .ok_or(NduPublicationErrorV1::Capacity)?;
        let mut e = Event {
            sequence,
            previous: self.head,
            head: Digest32::ZERO,
            kind,
            snapshot,
            before,
            after,
            read,
            tick,
        };
        e.head = event_hash(&e);
        let line = format!(
            "N1|{}|{}|{}|{}|{}|{}|{}|{}|{}\n",
            e.sequence, e.previous, e.head, e.kind, e.snapshot, e.before, e.after, e.read, e.tick,
        );
        let bytes = self
            .bytes
            .checked_add(line.len() as u64)
            .ok_or(NduPublicationErrorV1::Capacity)?;
        if line.len() > MAX_ROW || bytes > MAX_BYTES {
            return Err(NduPublicationErrorV1::Capacity);
        }
        if let Err(error) = self
            .file
            .write_all(line.as_bytes())
            .and_then(|()| self.file.sync_all())
        {
            self.poisoned = true;
            return Err(error.into());
        }
        if let Err(error) = self.verify_original_paths(bytes, sequence, e.head) {
            self.poisoned = true;
            return Err(error);
        }
        self.sequence = sequence;
        self.head = e.head;
        // A durable Begin is a *fence*, not publication of the successor.
        // Keep the previous checkpoint until the external runtime has
        // executed and a separate final Commit is fsynced.
        if kind != 'B' {
            self.checkpoint = after;
        }
        if kind == 'C' {
            self.last_cns_original_receipt_binding = (!read.is_zero()).then_some(read);
        }
        self.bytes = bytes;
        Ok(e.head)
    }
}
