// Only for disposable, explicitly opted-in, no-authority numerical fixtures.
// The prepared chain is append-only and never a source of permission. Treat
// it as separately retained crash evidence. A coherent rollback of every
// store is outside this local, cooperative private-process model.
struct PreparedProof {
    store: FileAnchorWitnessStore,
    scope: crate::JournalScope,
}
impl PreparedProof {
    fn open(file: File, context: &[u8], spec: &CellJournalPartitionV1<K2>, fresh: bool) -> R<Self> {
        if (file.metadata().map_err(|_| UNCERTAIN)?.len() == 0) != fresh {
            return Err(UNCERTAIN);
        }
        let mut b = b"hepta.numeric.before_primary.fixture.v1".to_vec();
        b.extend(context);
        b.extend(spec.scope.digest().as_array());
        let scope = crate::JournalScope {
            scope_digest: Digest32::of_bytes(&b),
            objective_digest: spec.definition.bundle_digest,
        };
        let store =
            FileAnchorWitnessStore::open(file, scope, spec.definition.runtime.generation, 4)
                .map_err(|_| UNCERTAIN)?;
        Ok(Self { store, scope })
    }
}

impl NumericalLeaseV2 {
    // Decode ALL three histories, including the claimed predecessor. A valid
    // ordinary witness that trails TWO frames, or has an unrelated prefix,
    // is never sufficient evidence.
    fn match_recorded(&mut self, mut src: &[u8], allow_one: bool) -> R<Option<JournalAnchor>> {
        let Some(proof) = self.recorded.as_mut() else {
            return Err(HELD);
        };
        let spec = &self.j.specs[0];
        let gen_id = spec.definition.runtime.generation;
        let active = self
            .j
            .witness
            .bridge_history_fixture(
                crate::JournalScope {
                    scope_digest: spec.scope.digest(),
                    objective_digest: spec.definition.bundle_digest,
                },
                gen_id,
            )
            .map_err(|_| UNCERTAIN)?;
        let before = proof
            .store
            .bridge_history_fixture(proof.scope, gen_id)
            .map_err(|_| UNCERTAIN)?;
        if !before.starts_with(&active) || before.len() > active.len() + usize::from(allow_one) {
            return Err(UNCERTAIN);
        }
        let mut prev = None;
        for expected in before {
            if src.is_empty() {
                return Err(UNCERTAIN);
            }
            let (_, next) = frame(&mut src, &self.context, prev)?;
            if next != expected {
                return Err(UNCERTAIN);
            }
            prev = Some(next);
        }
        if !src.is_empty() {
            return Err(UNCERTAIN);
        }
        Ok(prev)
    }
}

impl StaticLeaseFixtureV3 {
    // Caller retains the exclusive controller lock, checks the exact job,
    // retirement and pending typed state. Never return a live grant, a
    // receipt, a model action or a cancellation to the caller.
    pub fn repair_retired_fixture(
        mut self,
        q: CellStepInputV1,
        max_permits: usize,
    ) -> R<(bool, u64, usize, usize)> {
        if self.lease.recorded.is_none() || !(1..=3).contains(&max_permits) {
            return Err(HELD);
        }
        self.bind_checked(q)?;
        let l = &mut self.lease;
        let src = &self.records[l.context.len()..];
        let top = l.match_recorded(src, true)?.ok_or(HELD)?;
        l.reconstruct(src, Some(top))?;
        if l.slots == 0 || l.slots > max_permits || l.committed.len() > 1 {
            return Err(LIMIT);
        }
        if let Some(row) = l.committed.first() {
            let r = &row.receipt;
            let mut signal = vec![0; 8];
            let channel = l.map[l.input[0].observation[0] as usize] as usize;
            signal[channel - 1] = 1 << 24;
            if r.deadline_exceeded
                || r.authority != AuthorityPosture::DENY_ALL
                || r.cost.queue_age_micros > 1_000_000
                || r.cost.model_latency_micros > 1_000_000
                || r.cost.resident_bytes > 65536
                || r.cost.transient_allocation_bytes > 65536
                || r.cost.checkpoint_bytes > 8192
                || r.representation.drive_q24 != signal
                || r.representation.prediction_q24 != vec![0; 8]
            {
                return Err(BAD);
            }
        }
        // Re-establish durability and check the on-disk bytes under the
        // same locks. No truncation, reconstruction of missing primary
        // bytes, or history reset, even when an anchor is well formed.
        let file = &mut l.j.file;
        file.sync_all().map_err(|_| UNCERTAIN)?;
        if file.metadata().map_err(|_| UNCERTAIN)?.len() != l.physical_len {
            return Err(UNCERTAIN);
        }
        let mut bytes = vec![0u8; l.physical_len as usize];
        file.rewind()
            .and_then(|_| file.read_exact(&mut bytes))
            .map_err(|_| UNCERTAIN)?;
        if l.slotted() {
            bytes = unpack_slots(&bytes)?
        }
        if bytes != self.records
            || l.match_recorded(src, true)? != Some(top)
            || l.check_anchor()? != self.target
        {
            return Err(UNCERTAIN);
        }
        let changed = Some(top) != self.target;
        if changed {
            l.j.witness
                .compare_and_swap(self.target, top)
                .map_err(|_| UNCERTAIN)?;
        }
        l.verify_locked()?;
        Ok((changed, top.sequence, l.slots, l.committed.len()))
    }
}
