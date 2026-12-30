// No observation is manufactured. This marker only retires one recovered,
// immutable, private numerical permit. It certifies neither zero invocations
// nor a numerical result. The predecessor and all charges remain auditable.
const FENCED_UNKNOWN: u8 = 210;
impl NumericalLeaseV2 {
    pub fn retired_predecessor_fixture(&self) -> Option<JournalAnchor> {
        self.fenced
    }
    fn fence_payload(&self) -> R<Vec<u8>> {
        let prev = self.physical.ok_or(HELD)?;
        let (n, first) = self.grant.ok_or(HELD)?;
        if n != 1
            || self.input.len() != 1
            || self.fenced.is_some()
            || !self.committed.is_empty()
            || !self.private.is_empty()
            || self.slots == 0
            || self.slots != self.permits as usize
        {
            return Err(HELD);
        }
        let mut payload = vec![FENCED_UNKNOWN];
        payload.extend(prev.sequence.to_be_bytes());
        payload.extend(prev.checkpoint_digest.as_array());
        payload.extend((self.slots as u64).to_be_bytes());
        payload.extend(first.to_be_bytes());
        payload.extend(self.last.to_be_bytes());
        payload.extend(
            canonical_cell_step_request_digest_v1(&self.j.specs[0].definition, &self.input[0])?
                .as_array(),
        );
        Ok(payload)
    }
    fn set_fenced(&mut self, prev: JournalAnchor) {
        self.fenced = Some(prev);
        self.grant = None;
        self.last = 0;
        self.permits = 0;
        self.active = false;
    }
    fn replay_fence(&mut self, payload: &[u8]) -> R<()> {
        if self.fence_payload()? != payload {
            return Err(BAD);
        }
        self.set_fenced(self.physical.ok_or(BAD)?);
        Ok(())
    }
    pub fn close_unknown_fixture(&mut self, expected: JournalAnchor) -> R<()> {
        if self.dead
            || self.active
            || !self.recovered
            || self.executed != 0
            || self.physical != Some(expected)
        {
            return Err(HELD);
        }
        self.verify_locked()?;
        let payload = self.fence_payload()?;
        self.write(&payload)?;
        self.set_fenced(expected);
        self.verify_locked()
    }
}
