//! Bounded physical CURRENT from the original independent witness.

use super::*;

impl LedgerWitnessStore {
    /// Re-read this original locked witness without repairing, syncing or
    /// releasing its handle. The in-memory fingerprint covers every admitted
    /// frame, including historical frames before the current frontier.
    /// A changed file fences this owner; restoring bytes cannot rearm it.
    pub(crate) fn read_current_frontier(
        &mut self,
    ) -> Result<LedgerWitnessFrontier, DurableLedgerError> {
        if self.poisoned {
            return Err(DurableLedgerError::Poisoned);
        }
        let position = match self.file.stream_position() {
            Ok(position) => position,
            Err(error) => {
                self.poisoned = true;
                return Err(error.into());
            }
        };
        let checked = (|| {
            let length = self.file.metadata()?.len();
            // A durable ledger admits at most 8,192 records. Keep this read
            // bounded independently of attacker-controlled on-disk metadata.
            if length > HEADER as u64 + 8192 * FRAME as u64 {
                return Err(DurableLedgerError::Capacity);
            }
            if length != self.length {
                return Err(DurableLedgerError::Corrupt);
            }
            if length < HEADER as u64 || !(length - HEADER as u64).is_multiple_of(FRAME as u64) {
                return Err(DurableLedgerError::IncompleteTail);
            }
            self.file.seek(SeekFrom::Start(0))?;
            let mut header = [0_u8; HEADER];
            crate::durable_io::read_exact(&mut self.file, &mut header)?;
            if &header[..8] != MAGIC
                || &header[8..40] != self.binding.as_array()
                || Digest32::of_bytes(&header[..40]).as_array() != &header[40..]
            {
                return Err(DurableLedgerError::BindingMismatch);
            }
            let mut frontier = LedgerWitnessFrontier::empty();
            let mut history = Digest32::of_bytes(&header);
            for _ in 0..((length - HEADER as u64) / FRAME as u64) {
                let mut frame = [0_u8; FRAME];
                crate::durable_io::read_exact(&mut self.file, &mut frame)?;
                if Digest32::of_bytes(&frame[..FRAME - 32]).as_array() != &frame[FRAME - 32..] {
                    return Err(DurableLedgerError::Corrupt);
                }
                let next = decode_frontier(&frame[..FRAME - 32])?;
                validate_advance(frontier, next)?;
                frontier = next;
                history = extend_history_digest(history, &frame);
            }
            if self.file.metadata()?.len() != length
                || frontier != self.frontier
                || history != self.history_digest
            {
                return Err(DurableLedgerError::AnchorMismatch);
            }
            Ok(frontier)
        })();
        // Restoring the original cursor is mandatory even after rejection.
        let restored = self.file.seek(SeekFrom::Start(position));
        let result = match restored {
            Ok(_) => checked,
            Err(error) => Err(error.into()),
        };
        if result.is_err() {
            self.poisoned = true;
        }
        result
    }
}
