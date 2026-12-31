//! Independent local-file witness for the bundle-only journal.
//! The host retains the original file identity/current history and directory
//! durability. Replacing both this file and the journal with an old valid pair
//! is outside this local witness's trust guarantee; digests grant no authority.

use crate::CreateOnlyArtifactFile;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalAnchorV1 as Anchor;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalErrorV1 as E;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalIdentityV1 as Identity;
use crate::cell_parameter_bundle_journal_types::CellBundleJournalWitnessV1;
use crate::cell_parameter_bundle_journal_types::HEADER_BYTES;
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

const MAGIC: &[u8; 8] = b"HPTABW01";
const RECORD_BYTES: usize = 104;

/// Original separately locked witness file. It cannot be built from a public
/// anchor or receipt. Incomplete witness records require host reconciliation;
/// open never silently trims them or creates an empty replacement.
pub struct FileCellBundleJournalWitnessV1 {
    file: LockedFile,
    identity: Identity,
    current: Option<Anchor>,
    max_records: usize,
    healthy: bool,
}

impl FileCellBundleJournalWitnessV1 {
    pub fn create(
        file: CreateOnlyArtifactFile,
        identity: Identity,
        max_records: usize,
    ) -> Result<Self, E> {
        identity.validate()?;
        check_limit(max_records)?;
        let mut file = lock(file.0, LockKind::Exclusive)?;
        if file.0.metadata()?.len() != 0 {
            return Err(E::Corrupt);
        }
        file.0
            .write_all(&identity.header(MAGIC))
            .and_then(|()| file.0.sync_all())
            .map_err(|error| E::CommitUncertain(Box::new(error.into())))?;
        Ok(Self {
            file,
            identity,
            current: None,
            max_records,
            healthy: true,
        })
    }

    pub fn open(file: File, identity: Identity, max_records: usize) -> Result<Self, E> {
        identity.validate()?;
        check_limit(max_records)?;
        let mut file = lock(file, LockKind::Exclusive)?;
        let length = file.0.metadata()?.len();
        let maximum = (HEADER_BYTES + max_records * RECORD_BYTES) as u64;
        if length < HEADER_BYTES as u64
            || length > maximum
            || !(length - HEADER_BYTES as u64).is_multiple_of(RECORD_BYTES as u64)
        {
            return Err(E::Corrupt);
        }
        file.0.rewind()?;
        let mut header = [0; HEADER_BYTES];
        file.0.read_exact(&mut header)?;
        if header.as_slice() != identity.header(MAGIC).as_slice() {
            return Err(E::Identity);
        }
        let mut current = None;
        for _ in 0..(length - HEADER_BYTES as u64) / RECORD_BYTES as u64 {
            let mut record = [0; RECORD_BYTES];
            file.0.read_exact(&mut record)?;
            let next = Anchor {
                sequence: u64::from_be_bytes(record[..8].try_into().map_err(|_| E::Corrupt)?),
                frame_digest: Digest32::from_array(
                    record[8..40].try_into().map_err(|_| E::Corrupt)?,
                ),
                owner_head_digest: Digest32::from_array(
                    record[40..72].try_into().map_err(|_| E::Corrupt)?,
                ),
            };
            next.validate(current)?;
            let retained =
                Digest32::from_array(record[72..104].try_into().map_err(|_| E::Corrupt)?);
            if checksum(identity, current, next) != retained {
                return Err(E::Corrupt);
            }
            current = Some(next);
        }
        if file.0.metadata()?.len() != length {
            return Err(E::Corrupt);
        }
        // A complete lost-ACK witness record is made durable before use.
        file.0
            .sync_all()
            .map_err(|error| E::CommitUncertain(Box::new(error.into())))?;
        Ok(Self {
            file,
            identity,
            current,
            max_records,
            healthy: true,
        })
    }
}

impl CellBundleJournalWitnessV1 for FileCellBundleJournalWitnessV1 {
    fn identity(&self) -> Identity {
        self.identity
    }

    fn current(&self) -> Result<Option<Anchor>, E> {
        if !self.healthy {
            return Err(E::RecoveryRequired);
        }
        let records = self.current.map_or(0, |anchor| anchor.sequence);
        if self.file.0.metadata()?.len() != HEADER_BYTES as u64 + records * RECORD_BYTES as u64 {
            return Err(E::Corrupt);
        }
        Ok(self.current)
    }

    fn compare_and_swap(&mut self, expected: Option<Anchor>, next: Anchor) -> Result<(), E> {
        if self.current()? != expected {
            return Err(E::WitnessConflict);
        }
        next.validate(expected)?;
        if next.sequence > self.max_records as u64 {
            return Err(E::Capacity);
        }
        let mut record = next.bytes();
        record.extend_from_slice(checksum(self.identity, expected, next).as_array());
        self.healthy = false;
        let persist = (|| -> Result<(), E> {
            let length = HEADER_BYTES as u64
                + expected.map_or(0, |anchor| anchor.sequence) * RECORD_BYTES as u64;
            if self.file.0.seek(SeekFrom::End(0))? != length {
                return Err(E::Corrupt);
            }
            self.file.0.write_all(&record)?;
            self.file.0.sync_all()?;
            Ok(())
        })();
        if let Err(error) = persist {
            return Err(E::CommitUncertain(Box::new(error)));
        }
        self.current = Some(next);
        self.healthy = true;
        Ok(())
    }
}

fn checksum(identity: Identity, previous: Option<Anchor>, next: Anchor) -> Digest32 {
    let prior = previous.map_or_else(|| vec![0; 72], Anchor::bytes);
    Digest32::of_parts(&[
        b"hepta.cell-bundle.witness-record.v1\0",
        identity.scope_digest.as_array(),
        identity.storage_binding.as_array(),
        &prior,
        &next.bytes(),
    ])
}
