//! A checkpoint is a complete retained-identity set, not an arbitrary valid
//! prefix. Counts and an end marker detect whole-record truncation; they are
//! structural integrity checks, not a signature or backup rollback authority.
use super::Error;

pub(super) const HEADER: &str = "checkpoint-set-v1|";
pub(super) const HEADER_WITH_CAPTURE: &str = "checkpoint-set-v2|";
pub(super) const END: &str = "checkpoint-set-end-v1";

#[derive(Default)]
pub(super) struct CheckpointFrame {
    seen_record: bool,
    remaining: Option<usize>,
    remaining_captures: Option<usize>,
}

impl CheckpointFrame {
    /// Return true for framing records already consumed by this validator.
    pub(super) fn observe(&mut self, line: &str, capacity: usize) -> Result<bool, Error> {
        if let Some(count) = line.strip_prefix(HEADER) {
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
            self.seen_record = true;
            return Ok(true);
        }
        if let Some(counts) = line.strip_prefix(HEADER_WITH_CAPTURE) {
            if self.seen_record {
                return Err(Error::CorruptJournal("checkpoint is not first"));
            }
            let (records, captures) = counts
                .split_once('|')
                .ok_or(Error::CorruptJournal("checkpoint capture counts"))?;
            let records: usize = records
                .parse()
                .map_err(|_| Error::CorruptJournal("checkpoint count"))?;
            let captures: usize = captures
                .parse()
                .map_err(|_| Error::CorruptJournal("checkpoint capture count"))?;
            if records > capacity || captures > capacity || captures > records {
                return Err(Error::CapacityExceeded);
            }
            self.remaining = Some(records);
            self.remaining_captures = Some(captures);
            self.seen_record = true;
            return Ok(true);
        }
        self.seen_record = true;
        if line == END {
            if self.remaining != Some(0) || self.remaining_captures.is_some_and(|count| count != 0)
            {
                return Err(Error::CorruptJournal("checkpoint incomplete set"));
            }
            self.remaining = None;
            self.remaining_captures = None;
            return Ok(true);
        }
        if line.starts_with(super::capture::CHECKPOINT_PREFIX) {
            // Physical native parents are installed first. Capture records are
            // part of the counted set, never an unprotected trailing suffix.
            if self.remaining != Some(0) {
                return Err(Error::CorruptJournal(
                    "capture checkpoint before native set",
                ));
            }
            let remaining = self
                .remaining_captures
                .as_mut()
                .ok_or(Error::CorruptJournal("capture checkpoint outside set"))?;
            *remaining = remaining
                .checked_sub(1)
                .ok_or(Error::CorruptJournal("checkpoint extra capture"))?;
            return Ok(false);
        }
        let checkpoint = line.starts_with(super::LEGACY_CHECKPOINT_PREFIX)
            || line.starts_with(super::native::CHECKPOINT_PREFIX)
            || line.starts_with(super::native::LEGACY_CHECKPOINT_PREFIX)
            || line.starts_with(super::generation::CHECKPOINT_PREFIX);
        if checkpoint {
            let remaining = self
                .remaining
                .as_mut()
                .ok_or(Error::CorruptJournal("checkpoint outside set"))?;
            *remaining = remaining
                .checked_sub(1)
                .ok_or(Error::CorruptJournal("checkpoint extra identity"))?;
        } else if self.remaining.is_some() {
            return Err(Error::CorruptJournal("checkpoint missing end marker"));
        }
        Ok(false)
    }

    pub(super) fn finish(self) -> Result<(), Error> {
        if self.remaining.is_some() || self.remaining_captures.is_some() {
            return Err(Error::CorruptJournal("checkpoint truncated set"));
        }
        Ok(())
    }
}
