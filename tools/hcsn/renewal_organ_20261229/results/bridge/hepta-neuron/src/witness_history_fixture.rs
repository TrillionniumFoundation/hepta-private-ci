// Bounded history read under the same handle, after a complete header,
// successor, envelope, padding and cached-state audit.
impl FileAnchorWitnessStore {
    pub(crate) fn bridge_history_fixture(
        &mut self,
        scope: JournalScope,
        generation: Generation,
    ) -> Result<Vec<JournalAnchor>, WitnessStoreError> {
        let current = self.audit_locked_v2(scope, generation)?;
        if self.records > 4 {
            return Err(WitnessStoreError::Corrupt);
        }
        self.file.seek(SeekFrom::Start(HEADER as u64))?;
        let mut history = Vec::with_capacity(self.records);
        for _ in 0..self.records {
            let mut rec = [0u8; RECORD];
            self.file.read_exact(&mut rec)?;
            let (old, next) = decode_record(&rec)?;
            if old != history.last().copied() || !is_successor(old, next) {
                return Err(WitnessStoreError::Corrupt);
            }
            history.push(next);
        }
        if current != history.last().copied() {
            return Err(WitnessStoreError::Conflict);
        }
        Ok(history)
    }
}
