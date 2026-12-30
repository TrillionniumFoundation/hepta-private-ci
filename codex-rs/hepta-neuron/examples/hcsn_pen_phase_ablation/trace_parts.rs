//! Bounded raw trace parts; numeric records are preserved without compression.
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

pub(super) const ROWS_PER_PART: usize = 512;
pub(super) const ENTRIES_PER_ROW: usize = 8 * 24;
pub(super) const VALUES_PER_ENTRY: usize = 7;
pub(super) const ROW_BYTES: u64 = 4 + (ENTRIES_PER_ROW * VALUES_PER_ENTRY * 4) as u64;
const HEADER_BYTES: u64 = 12;
const FORMAT: &str = "HCPABT01";

#[derive(Debug, Eq, PartialEq, serde::Serialize)]
pub(super) struct TracePart {
    pub filename: String,
    pub first_row: u32,
    pub rows: u32,
    pub bytes: u64,
    pub format: &'static str,
}

struct OpenPart {
    metadata: TracePart,
    writer: BufWriter<File>,
}

pub(super) struct TracePartsWriter {
    directory: PathBuf,
    expected_rows: usize,
    next_row: usize,
    current: Option<OpenPart>,
    parts: Vec<TracePart>,
    failed: bool,
}

impl TracePartsWriter {
    pub fn new(directory: &Path, expected_rows: usize) -> io::Result<Self> {
        if u32::try_from(expected_rows).is_err() {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "trace row count exceeds u32",
            ));
        }
        Ok(Self {
            directory: directory.to_path_buf(),
            expected_rows,
            next_row: 0,
            current: None,
            parts: Vec::new(),
            failed: false,
        })
    }

    pub fn write_row(&mut self, index: usize, trace: &[[f32; VALUES_PER_ENTRY]]) -> io::Result<()> {
        if self.failed {
            return Err(io::Error::other("trace writer failed"));
        }
        if index != self.next_row || index >= self.expected_rows || trace.len() != ENTRIES_PER_ROW {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "trace row order or shape mismatch",
            ));
        }
        // I/O errors poison this writer; partial parts are never returned as complete.
        self.failed = true;
        if self.current.is_none() {
            let rows = (self.expected_rows - index).min(ROWS_PER_PART);
            let part_index = self.parts.len();
            let metadata = TracePart {
                filename: format!("TRACES.part{part_index:03}.bin"),
                first_row: index as u32,
                rows: rows as u32,
                bytes: HEADER_BYTES + rows as u64 * ROW_BYTES,
                format: FORMAT,
            };
            let mut writer = BufWriter::new(
                OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(self.directory.join(&metadata.filename))?,
            );
            writer.write_all(FORMAT.as_bytes())?;
            writer.write_all(&metadata.rows.to_le_bytes())?;
            self.current = Some(OpenPart { metadata, writer });
        }
        let part = self
            .current
            .as_mut()
            .ok_or_else(|| io::Error::other("trace part missing"))?;
        part.writer.write_all(&(index as u32).to_le_bytes())?;
        for entry in trace {
            for value in entry {
                part.writer.write_all(&value.to_le_bytes())?;
            }
        }
        self.next_row += 1;
        let complete =
            self.next_row == part.metadata.first_row as usize + part.metadata.rows as usize;
        if complete {
            let mut part = self
                .current
                .take()
                .ok_or_else(|| io::Error::other("trace part missing"))?;
            part.writer.flush()?;
            part.writer.get_ref().sync_all()?;
            if part.writer.get_ref().metadata()?.len() != part.metadata.bytes {
                return Err(io::Error::other("trace part length mismatch"));
            }
            self.parts.push(part.metadata);
        }
        self.failed = false;
        Ok(())
    }

    pub fn finish(self) -> io::Result<Vec<TracePart>> {
        if self.failed || self.next_row != self.expected_rows || self.current.is_some() {
            return Err(io::Error::other("trace stream incomplete"));
        }
        Ok(self.parts)
    }
}

#[cfg(test)]
#[path = "trace_parts_tests.rs"]
mod tests;
