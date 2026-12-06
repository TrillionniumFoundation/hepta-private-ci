use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::Write;

use super::hash_reader_bounded;
use super::secure_hash_bounded;
use crate::AcceptanceError;

struct AppendOnFirstRead {
    reader: File,
    writer: File,
    appended: bool,
    bytes_read: u64,
}

impl Read for AppendOnFirstRead {
    fn read(&mut self, buffer: &mut [u8]) -> std::io::Result<usize> {
        if !self.appended {
            self.writer.write_all(&[b'x'; 16])?;
            self.appended = true;
        }
        let count = self.reader.read(buffer)?;
        self.bytes_read += count as u64;
        Ok(count)
    }
}

#[test]
fn growing_file_stops_at_hash_budget_probe() {
    let mut artifact = tempfile::NamedTempFile::new().expect("private artifact");
    artifact.write_all(b"seed").expect("initial bytes");

    // An unchanged file exactly at the limit must still succeed after the
    // one-byte EOF probe, through the full metadata-checked production path.
    assert_eq!(
        secure_hash_bounded(artifact.path(), 4).expect("exact budget"),
        (super::super::sha256(b"seed"), 4),
    );

    let mut growing = AppendOnFirstRead {
        reader: File::open(artifact.path()).expect("independent reader"),
        writer: OpenOptions::new()
            .append(true)
            .open(artifact.path())
            .expect("independent append writer"),
        appended: false,
        bytes_read: 0,
    };
    assert_eq!(growing.reader.metadata().expect("before").len(), 4);

    // Append to the real file after the initial size snapshot and immediately
    // before the production streaming helper's first read. No scheduling race
    // or production opener/hook is needed to exercise the growing-file case.
    let error = hash_reader_bounded(&mut growing, 4).expect_err("growth exceeds budget");
    assert!(
        matches!(error, AcceptanceError::Invalid(message)
            if message == "manifest artifact exceeds its byte bound")
    );
    assert!(growing.appended);
    assert_eq!(growing.bytes_read, 5);
    assert_eq!(growing.reader.stream_position().expect("read offset"), 5);
    assert_eq!(growing.reader.metadata().expect("grown file").len(), 20);
    // Fifteen real bytes remain unread when the helper returns its denial.
}
