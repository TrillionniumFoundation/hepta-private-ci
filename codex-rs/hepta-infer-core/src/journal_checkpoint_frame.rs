//! Complete inline generation/legacy sets, plus a required current native
//! checkpoint reference when present. These are structural integrity checks,
//! not signatures or authority to accept storage rollback.
use super::Error;

pub(super) const HEADER: &str = "checkpoint-set-v1|";
pub(super) const NATIVE_HEADER: &str = "checkpoint-set-v2|";
pub(super) const END: &str = "checkpoint-set-end-v1";

#[derive(Default)]
pub(super) struct CheckpointFrame {
    seen_record: bool,
    remaining: Option<usize>,
    native_reference_pending: bool,
}

impl CheckpointFrame {
    pub(super) fn observe(&mut self, line: &str, capacity: usize) -> Result<bool, Error> {
        let header = line
            .strip_prefix(HEADER)
            .map(|count| (count, false))
            .or_else(|| line.strip_prefix(NATIVE_HEADER).map(|count| (count, true)));
        if let Some((count, native_reference_pending)) = header {
            if self.seen_record {
                return Err(Error::CorruptJournal("checkpoint is not first"));
            }
            let count: usize = count
                .parse()
                .map_err(|_| Error::CorruptJournal("checkpoint count"))?;
            if count > capacity {
                return Err(Error::CapacityExceeded);
            }
            self.remaining = Some(count);
            self.native_reference_pending = native_reference_pending;
            self.seen_record = true;
            return Ok(true);
        }
        self.seen_record = true;
        if line == END {
            if self.remaining != Some(0) || self.native_reference_pending {
                return Err(Error::CorruptJournal("checkpoint incomplete set"));
            }
            self.remaining = None;
            return Ok(true);
        }
        let checkpoint = line.starts_with(super::LEGACY_CHECKPOINT_PREFIX)
            || line.starts_with(super::local_candidate::SOURCE_CHECKPOINT_PREFIX)
            || line.starts_with(super::generation::CHECKPOINT_PREFIX)
            || line.starts_with(super::native::CHECKPOINT_PREFIX)
            || line.starts_with(super::native::LEGACY_CHECKPOINT_PREFIX);
        if checkpoint {
            let remaining = self
                .remaining
                .as_mut()
                .ok_or(Error::CorruptJournal("checkpoint outside set"))?;
            *remaining = remaining
                .checked_sub(1)
                .ok_or(Error::CorruptJournal("checkpoint extra identity"))?;
        } else if self.remaining.is_some() {
            if !self.native_reference_pending || !is_native_reference(line)? {
                return Err(Error::CorruptJournal("checkpoint missing end marker"));
            }
            self.native_reference_pending = false;
        }
        Ok(false)
    }

    pub(super) fn finish(self) -> Result<(), Error> {
        if self.remaining.is_some() || self.native_reference_pending {
            return Err(Error::CorruptJournal("checkpoint truncated set"));
        }
        Ok(())
    }
}

pub(super) fn is_native_reference(line: &str) -> Result<bool, Error> {
    let Some(json) = line.strip_prefix(super::native::JOURNAL_PREFIX) else {
        return Ok(false);
    };
    let value: serde_json::Value = serde_json::from_str(json)
        .map_err(|_| Error::CorruptJournal("native checkpoint reference shape"))?;
    Ok(value
        .as_object()
        .is_some_and(|fields| fields.len() == 1 && fields.contains_key("CheckpointReference")))
}

/// Native maintenance retains its exact current reference encoding. If the
/// active file contains a combined set, put the replacement reference before
/// its end marker instead of turning it into an uncounted trailing record.
pub(super) fn append_native_reference(active: &mut Vec<u8>, reference: &[u8]) -> Result<(), Error> {
    let combined = active
        .split_inclusive(|byte| *byte == b'\n')
        .find(|line| *line != b"\n" && *line != b"\r\n")
        .is_some_and(|line| line.starts_with(NATIVE_HEADER.as_bytes()));
    if !combined {
        active.extend_from_slice(reference);
        return Ok(());
    }
    let mut offset = 0;
    let mut position = None;
    for line in active.split_inclusive(|byte| *byte == b'\n') {
        let content = line.strip_suffix(b"\n").unwrap_or(line);
        let content = content.strip_suffix(b"\r").unwrap_or(content);
        if content == END.as_bytes() && position.replace(offset).is_some() {
            return Err(Error::CorruptJournal("duplicate checkpoint end marker"));
        }
        offset += line.len();
    }
    let position = position.ok_or(Error::CorruptJournal("checkpoint missing end marker"))?;
    drop(active.splice(position..position, reference.iter().copied()));
    Ok(())
}
