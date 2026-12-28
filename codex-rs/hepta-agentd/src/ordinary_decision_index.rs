//! Private owner lookup for an existing Decision. The caller protects the
//! mapping to request IDs and the original ledger configuration separately.
//! The checksum detects mix-ups and torn writes. It does not authenticate a
//! local writer and cannot prove admission or independent consumption.
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::Write;

use codex_hepta_learning_ledger::sync_directory_handle;
use codex_hepta_types::Digest32;

use super::Error;
use super::Intent;
use super::OrdinaryDecisionFileV1;
use super::OrdinaryDecisionJournalV1;
use super::OrdinaryReservedDecisionV1;
use super::Result;
use super::record::lock;

const SIZE: u64 = 96;

fn check(ledger: Digest32, lookup: Digest32, op: Digest32, pin: Digest32) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.agentd.private-decision-index.v1",
        ledger.as_array(),
        lookup.as_array(),
        op.as_array(),
        pin.as_array(),
    ])
}

fn read(file: &mut File, ledger: Digest32, lookup: Digest32) -> Result<(Digest32, Digest32)> {
    if ledger.is_zero() || lookup.is_zero() || file.metadata()?.len() != SIZE {
        return Err(Error::Malformed);
    }
    file.rewind()?;
    let mut next = || -> Result<Digest32> {
        let mut value = [0; 32];
        file.read_exact(&mut value)?;
        Ok(Digest32::from_array(value))
    };
    let op = next()?;
    let pin = next()?;
    if op.is_zero() || pin.is_zero() || next()? != check(ledger, lookup, op, pin) {
        return Err(Error::Conflict);
    }
    Ok((op, pin))
}

impl OrdinaryDecisionJournalV1 {
    /// Both new private files must reside in the supplied directory. Keep
    /// the index and its request mapping under host control. Return no
    /// submission ticket until both files and their names are durable.
    /// An error can leave files behind. Inspect them, never overwrite.
    pub fn reserve_indexed_once(
        &self,
        file: File,
        mut index: File,
        directory: &File,
        lookup: Digest32,
        operation: Digest32,
        expected: &Intent,
    ) -> Result<OrdinaryReservedDecisionV1> {
        lock(&index)?;
        if lookup.is_zero() || index.metadata()?.len() != 0 {
            return Err(Error::Malformed);
        }
        let ticket = self.reserve_once(file, directory, operation, expected)?;
        // The two handles cannot name the same file, including duplicated handles.
        if index.metadata()?.len() != 0 {
            return Err(Error::Conflict);
        }
        let pin = ticket.intent_digest();
        index.rewind()?;
        index.write_all(operation.as_array())?;
        index.write_all(pin.as_array())?;
        index.write_all(check(self.ledger, lookup, operation, pin).as_array())?;
        index.sync_all()?;
        sync_directory_handle(directory).map_err(|_| Error::Directory)?;
        if read(&mut index, self.ledger, lookup)? != (operation, pin) {
            return Err(Error::Conflict);
        }
        Ok(ticket)
    }
}

impl OrdinaryDecisionFileV1 {
    /// Recover the operation and exact pin without retaining the prompt or
    /// reading identities from the Decision being checked. No ticket is
    /// reconstructed. The ledger identity comes from the owner configuration.
    pub fn reopen_indexed(
        file: File,
        mut index: File,
        ledger: Digest32,
        lookup: Digest32,
    ) -> Result<Self> {
        lock(&index)?;
        let (op, pin) = read(&mut index, ledger, lookup)?;
        Self::reopen(file, ledger, op, pin)
    }
}
