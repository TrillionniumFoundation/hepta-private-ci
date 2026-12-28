//! A local layout hint, regenerated from a verified manifest. The hint never
//! replaces any file, frame or payload validation performed by the verifier.
use std::collections::BTreeSet;
use std::ffi::OsString;
use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Take;
use std::path::Path;
use std::path::PathBuf;

use super::regular;

struct Span {
    file: usize,
    offset: u64,
    size: u64,
}

pub(super) struct Layout {
    files: Vec<PathBuf>,
    spans: Vec<Span>,
}

fn invalid() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid pack layout")
}

impl Layout {
    pub(super) fn read(
        root: &Path,
        plan: &Path,
        seen: &mut BTreeSet<OsString>,
    ) -> io::Result<Self> {
        let mut text = String::new();
        regular(plan)?
            .take(/*limit*/ (8 << 20) + 1)
            .read_to_string(&mut text)?;
        if text.len() > 8 << 20 {
            return Err(invalid());
        }
        let mut files = Vec::new();
        let mut spans = Vec::new();
        for (file, line) in text.lines().enumerate() {
            if file >= 255 {
                return Err(invalid());
            }
            let name = format!("pack_{file:08}.bin");
            let path = root.join(&name);
            let mut offset = 0;
            for entry in line.split_ascii_whitespace() {
                let size = entry.parse::<u64>().map_err(|_| invalid())?;
                if !(132..=64 << 20).contains(&size)
                    || size % 4 != 0
                    || offset + size > 64 << 20
                    || spans.len() >= 650_000
                {
                    return Err(invalid());
                }
                spans.push(Span { file, offset, size });
                offset += size;
            }
            if offset == 0 || regular(&path)?.metadata()?.len() != offset {
                return Err(invalid());
            }
            seen.insert(name.into());
            files.push(path);
        }
        Ok(Layout { files, spans })
    }

    pub(super) fn open(&self, ordinal: u32) -> io::Result<Take<File>> {
        let span = self.spans.get(ordinal as usize).ok_or_else(invalid)?;
        let mut file = regular(&self.files[span.file])?;
        file.seek(SeekFrom::Start(span.offset))?;
        Ok(file.take(span.size))
    }

    pub(super) fn complete(&self, frames: u32) -> io::Result<()> {
        if self.spans.len() != frames as usize {
            return Err(invalid());
        }
        Ok(())
    }
}
