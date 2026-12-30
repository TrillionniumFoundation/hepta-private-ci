//! Physical journal I/O for Windows fault-injection fixtures.
//!
//! Windows rejects I/O through a second handle while the owner holds its
//! exclusive byte-range lock. Use the retained handle without unlocking it.
//! Writes bypass the journal protocol but leave its cached checkpoint, durable
//! length and poisoned state intact. This tests detection of changed disk bytes;
//! it does not claim that another process can bypass the Windows file lock.

use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use super::DurableWriterHandoffJournalV1;
use super::MAX_JOURNAL_BYTES;

pub(crate) fn read_locked_journal(
    journal: &mut DurableWriterHandoffJournalV1,
) -> io::Result<Vec<u8>> {
    let file = &mut journal.file.0;
    let position = file.stream_position()?;
    file.seek(SeekFrom::Start(/*offset*/ 0))?;
    let mut bytes = Vec::new();
    let result = Read::take(&mut *file, MAX_JOURNAL_BYTES + 1).read_to_end(&mut bytes);
    let restored = file.seek(SeekFrom::Start(position));
    result?;
    restored?;
    if bytes.len() as u64 > MAX_JOURNAL_BYTES {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "fixture journal is too large",
        ));
    }
    Ok(bytes)
}

pub(crate) fn replace_locked_journal(
    journal: &mut DurableWriterHandoffJournalV1,
    bytes: &[u8],
) -> io::Result<()> {
    if bytes.len() as u64 > MAX_JOURNAL_BYTES {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "fixture journal is too large",
        ));
    }
    let file = &mut journal.file.0;
    let position = file.stream_position()?;
    let result = (|| {
        file.seek(SeekFrom::Start(/*offset*/ 0))?;
        file.write_all(bytes)?;
        file.set_len(bytes.len() as u64)?;
        file.sync_all()
    })();
    let restored = file.seek(SeekFrom::Start(position));
    result?;
    restored?;
    Ok(())
}
