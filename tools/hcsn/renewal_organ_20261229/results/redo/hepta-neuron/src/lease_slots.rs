const SLOT_MAGIC: &[u8; 8] = b"HPTALV04";
const SLOT_COUNT: usize = 4;
const SLOT_WIDTH: usize = 16 * 1024;
const UNWRITTEN: u8 = 0xa5;
const SLOT_FILE: usize = 40 + SLOT_COUNT * SLOT_WIDTH;

fn unpack_slots(data: &[u8]) -> R<Vec<u8>> {
    if data.len() != SLOT_FILE || !(data.starts_with(SLOT_MAGIC) || data.starts_with(b"HPTABR04")) {
        return Err(BAD);
    }
    let mut packed = data[..40].to_vec();
    let mut end = false;
    for row in data[40..].chunks_exact(SLOT_WIDTH) {
        if row.iter().all(|&x| x == UNWRITTEN) {
            end = true;
            continue;
        }
        if end {
            return Err(BAD);
        }
        let n = u32::from_be_bytes(row[..4].try_into().map_err(|_| BAD)?) as usize;
        if n == 0 || n > SLOT_WIDTH - 36 || !row[n + 36..].iter().all(|&x| x == UNWRITTEN) {
            return Err(BAD);
        }
        packed.extend(&row[..n + 36]);
    }
    Ok(packed)
}

impl NumericalLeaseV2 {
    pub fn profile_barriers_fixture(&mut self, interrupt: u8) -> R<()> {
        if self.dead
            || self.active
            || self.physical.is_some()
            || self.input.len() != 1
            || interrupt > 4
            || (interrupt > 2 && self.recorded.is_none() && !self.redo())
        {
            return Err(HELD);
        }
        self.j.witness.profile_numeric_barriers();
        self.tail_profile = Some((interrupt, Vec::with_capacity(4)));
        Ok(())
    }
    pub fn barrier_samples_fixture(&self) -> &[[u64; 5]] {
        self.tail_profile
            .as_ref()
            .map_or(&[], |(_, v)| v.as_slice())
    }
    pub fn paused_after_data_fixture(&self) -> bool {
        self.tail_paused
    }
    fn slotted(&self) -> bool {
        self.context.starts_with(SLOT_MAGIC) || self.context.starts_with(b"HPTABR04") || self.redo()
    }
    fn prepare_slot_write(&mut self, next: JournalAnchor, bytes: usize) -> R<()> {
        if next.sequence == 0 || next.sequence > SLOT_COUNT as u64 || bytes > SLOT_WIDTH {
            return Err(LIMIT);
        }
        let mut data = vec![0u8; SLOT_FILE];
        let f = &mut self.j.file;
        f.rewind()
            .and_then(|_| f.read_exact(&mut data))
            .map_err(|_| UNCERTAIN)?;
        if data[..40] != self.context {
            return Err(BAD);
        }
        let stream = unpack_slots(&data)?;
        let mut src = &stream[40..];
        let mut tip = None;
        while !src.is_empty() {
            let (_, h) = frame(&mut src, &self.context, tip)?;
            tip = Some(h);
        }
        if tip != self.physical {
            return Err(UNCERTAIN);
        }
        let pos = 40 + (next.sequence as usize - 1) * SLOT_WIDTH;
        if !data[pos..pos + SLOT_WIDTH].iter().all(|&x| x == UNWRITTEN) {
            return Err(UNCERTAIN);
        }
        f.seek(SeekFrom::Start(pos as u64)).map_err(|_| UNCERTAIN)?;
        Ok(())
    }
}
