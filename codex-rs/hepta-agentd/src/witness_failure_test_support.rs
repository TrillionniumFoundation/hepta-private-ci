//! Windows-only backing-file fault for tests of a committed but unacknowledged ledger.
//!
//! The fixture retains a duplicate of its creation handle solely to inject a
//! one-byte uncommitted tail. It is not another product writer. The ordinary
//! witness is fully initialized before injection. Its real length guard fails
//! only when `LedgerWriter` advances it after committing the ledger record.

#![cfg(windows)]

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use pretty_assertions::assert_eq;

pub(super) struct WitnessTailFault {
    file: File,
    original: Vec<u8>,
}

impl WitnessTailFault {
    pub(super) fn capture(file: File) -> std::io::Result<Self> {
        let original = read_original_handle(&file)?;
        assert_eq!(
            original.len(),
            72,
            "the complete freshly-created witness header"
        );
        assert_eq!(&original[..8], b"HEPTLW01", "the actual witness format");
        Ok(Self { file, original })
    }

    pub(super) fn arm(&self) -> std::io::Result<()> {
        assert_eq!(read_original_handle(&self.file)?, self.original);
        let mut file = &self.file;
        let position = file.stream_position()?;
        let result = (|| {
            file.seek(SeekFrom::End(/*offset*/ 0))?;
            file.write_all(&[0xa5])?;
            file.sync_all()
        })();
        file.seek(SeekFrom::Start(position))?;
        result?;
        assert_eq!(read_original_handle(&self.file)?, self.injected_bytes());
        Ok(())
    }

    // Called explicitly after the real post-commit error. Remove only the
    // injected byte; do not touch the ledger or clear the live owner's poison.
    // Later assertions still require normal recovery and the same original bytes.
    pub(super) fn remove_injected_tail(&self) -> std::io::Result<()> {
        assert_eq!(read_original_handle(&self.file)?, self.injected_bytes());
        self.file.set_len(self.original.len() as u64)?;
        self.file.sync_all()?;
        assert_eq!(read_original_handle(&self.file)?, self.original);
        Ok(())
    }

    fn injected_bytes(&self) -> Vec<u8> {
        let mut bytes = self.original.clone();
        bytes.push(0xa5);
        bytes
    }
}

fn read_original_handle(mut file: &File) -> std::io::Result<Vec<u8>> {
    let position = file.stream_position()?;
    let result = (|| {
        file.rewind()?;
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes)?;
        Ok(bytes)
    })();
    file.seek(SeekFrom::Start(position))?;
    result
}
