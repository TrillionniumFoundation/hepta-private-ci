const SLOT_FILL: u8 = 0xa5;
const FIXED_RECORDS: usize = 4;
const FIXED_SIZE: usize = HEADER + RECORD * FIXED_RECORDS;
fn reserved_header(mut scope: JournalScope, generation: Generation) -> [u8; HEADER] {
    let mut b = b"hepta.numeric.witness.slots.v4-4".to_vec();
    b.extend(scope.scope_digest.as_array());
    scope.scope_digest = Digest32::of_bytes(&b);
    encode_header(scope, generation)
}
fn scan_reserved(
    file: &mut WitnessLockedFile,
    header: &[u8; HEADER],
) -> Result<(usize, Option<JournalAnchor>), WitnessStoreError> {
    if file.metadata()?.len() != FIXED_SIZE as u64 {
        return Err(WitnessStoreError::Corrupt);
    }
    file.rewind()?;
    let mut h = [0u8; HEADER];
    file.read_exact(&mut h)?;
    if &h != header {
        return Err(WitnessStoreError::ContextMismatch);
    }
    let mut n = 0;
    let mut prev = None;
    let mut empty = false;
    for _ in 0..FIXED_RECORDS {
        let mut rec = [0u8; RECORD];
        file.read_exact(&mut rec)?;
        if rec.iter().all(|&x| x == SLOT_FILL) {
            empty = true;
            continue;
        }
        if empty {
            return Err(WitnessStoreError::Corrupt);
        }
        let (old, next) = decode_record(&rec)?;
        if old != prev || !is_successor(old, next) {
            return Err(WitnessStoreError::Corrupt);
        }
        n += 1;
        prev = Some(next);
    }
    if file.metadata()?.len() != FIXED_SIZE as u64 {
        return Err(WitnessStoreError::Corrupt);
    }
    Ok((n, prev))
}
impl FileAnchorWitnessStore {
    pub fn open_numeric_slots_fixture(
        file: File,
        scope: JournalScope,
        generation: Generation,
        fresh: bool,
    ) -> Result<Self, WitnessStoreError> {
        if scope.scope_digest.is_zero() || scope.objective_digest.is_zero() {
            return Err(WitnessStoreError::ContextMismatch);
        }
        let mut file = WitnessLockedFile::acquire(file)?;
        let header = reserved_header(scope, generation);
        if fresh {
            if file.metadata()?.len() != 0 {
                return Err(WitnessStoreError::Corrupt);
            }
            let mut data = [SLOT_FILL; FIXED_SIZE];
            data[..HEADER].copy_from_slice(&header);
            file.rewind()?;
            file.write_all(&data)
                .and_then(|_| file.sync_all())
                .map_err(|_| WitnessStoreError::Indeterminate)?;
        }
        let (records, current) = scan_reserved(&mut file, &header)?;
        if !fresh {
            file.sync_all()
                .map_err(|_| WitnessStoreError::Indeterminate)?
        }
        Ok(Self {
            file,
            max_records: FIXED_RECORDS,
            records,
            current,
            poisoned: false,
            reserved: Some(header),
            profile_numeric: false,
            sync_ns: 0,
        })
    }
    pub(crate) fn numeric_slots(&self) -> bool {
        self.reserved.is_some()
    }
    pub(crate) fn profile_numeric_barriers(&mut self) {
        self.profile_numeric = true;
    }
    pub(crate) fn witness_sync_ns(&self) -> u64 {
        self.sync_ns
    }
    fn verify_slot_state(&mut self, h: &[u8; HEADER]) -> Result<(), WitnessStoreError> {
        let (count, tip) = scan_reserved(&mut self.file, h)?;
        if count != self.records || tip != self.current {
            return Err(WitnessStoreError::Conflict);
        }
        Ok(())
    }
}
