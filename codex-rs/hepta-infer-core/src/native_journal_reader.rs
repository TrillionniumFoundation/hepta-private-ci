//! Preserve the journal's existing buffered replay while HIA owns descriptor reads.
use std::fs::File;
use std::io;
use std::io::Read;

pub(super) struct NativeJournalReader(pub(super) File);

impl Read for NativeJournalReader {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        codex_utils_hia_native::fd_transfer::read(&mut self.0, buffer)
    }
}

#[cfg(test)]
#[path = "native_journal_reader_tests.rs"]
mod tests;
