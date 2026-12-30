// A single dynamically bound event. No event fields enter the static header.
// V2 and V3 are deliberately disjoint: old journals cannot be relabelled.
pub struct StaticLeaseFixtureV3 {
    lease: NumericalLeaseV2,
    target: Option<JournalAnchor>,
    records: Vec<u8>,
}
impl StaticLeaseFixtureV3 {
    pub fn prepare(
        file: File,
        witness: FileAnchorWitnessStore,
        spec: CellJournalPartitionV1<K2>,
        map: [u8; 7],
        fresh: bool,
    ) -> R<Self> {
        Self::prepare_common(file, witness, spec, map, fresh, None, false)
    }
    pub fn prepare_recorded_fixture(
        file: File,
        witness: FileAnchorWitnessStore,
        proof: File,
        spec: CellJournalPartitionV1<K2>,
        map: [u8; 7],
        fresh: bool,
    ) -> R<Self> {
        Self::prepare_common(file, witness, spec, map, fresh, Some(proof), false)
    }
    fn prepare_common(
        file: File,
        witness: FileAnchorWitnessStore,
        spec: CellJournalPartitionV1<K2>,
        map: [u8; 7],
        fresh: bool,
        proof: Option<File>,
        redo: bool,
    ) -> R<Self> {
        let slots = witness.numeric_slots();
        if redo && (!slots || proof.is_some()) {
            return Err(BAD);
        }
        let mut ordered = map;
        ordered.sort_unstable();
        if ordered != [1, 2, 3, 4, 5, 6, 7]
            || spec.definition.max_queue_age_micros != 1_000_000
            || spec.definition.runtime.runtime_digest != crate::pure_runtime_digest_v1()
        {
            return Err(BAD);
        }
        let specs = vec![spec];
        let h = header(&specs)?;
        let mut contents = b"hepta.numeric.static.single.v3".to_vec();
        if slots {
            contents.extend(b"reserved-v4/4x16384");
        }
        if proof.is_some() {
            contents.extend(b"prepared-before-primary/v1")
        }
        if redo {
            contents.extend(b"redo-paired-8192-v1")
        }
        contents.extend(map);
        contents.extend(&h);
        let mut context = if slots {
            SLOT_MAGIC.to_vec()
        } else {
            b"HPTALV03".to_vec()
        };
        if proof.is_some() {
            context = if slots {
                b"HPTABR04".to_vec()
            } else {
                b"HPTABR03".to_vec()
            }
        }
        if redo {
            context = REDO_MAGIC.to_vec()
        }
        context.extend(Digest32::of_bytes(&contents).as_array());
        let recorded = proof
            .map(|p| PreparedProof::open(p, &context, &specs[0], fresh))
            .transpose()?;
        let owner = initial_owner(&specs)?;
        let mut f = LockedFile::acquire(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let target = witness.current().map_err(|_| UNCERTAIN)?;
        let len = f.metadata().map_err(|_| UNCERTAIN)?.len();
        if fresh {
            if len != 0 || target.is_some() {
                return Err(BAD);
            }
            let mut init = context.clone();
            if slots {
                init.resize(SLOT_FILE, UNWRITTEN);
            }
            f.write_all(&init)
                .and_then(|()| f.sync_all())
                .map_err(|_| UNCERTAIN)?;
        } else if len == 0 || len > MAX_JOURNAL_BYTES {
            return Err(BAD);
        }
        let mut records = Vec::new();
        f.rewind()
            .and_then(|()| f.read_to_end(&mut records))
            .map_err(|_| UNCERTAIN)?;
        let physical_len = records.len() as u64;
        if slots {
            records = if redo {
                rd_unpack(&records)?.packed
            } else {
                unpack_slots(&records)?
            };
        }
        if !records.starts_with(&context) || fresh && records.len() != context.len() {
            return Err(BAD);
        }
        let j = J {
            file: f,
            witness,
            specs,
            owner,
            staged: Some(vec![]),
            header: h,
            head: None,
            max_records: 4096,
            length: 40,
            healthy: true,
            genesis: None,
        };
        let mut lease = NumericalLeaseV2 {
            j,
            context,
            physical: None,
            physical_len,
            input: vec![],
            map,
            grant: None,
            dead: false,
            active: false,
            committed: vec![],
            private: vec![],
            executed: 0,
            permits: 0,
            last: 0,
            slots: 0,
            recovered: true,
            fenced: None,
            tail_profile: None,
            tail_paused: false,
            recorded,
        };
        if lease.check_anchor()? != target {
            return Err(UNCERTAIN);
        }
        // The newly written empty header was already synchronised above.
        // Historical files keep the original reopen-time barrier.
        if !fresh {
            lease.j.file.sync_all().map_err(|_| UNCERTAIN)?
        }
        Ok(Self {
            lease,
            target,
            records,
        })
    }
    fn bind_checked(&mut self, q: CellStepInputV1) -> R<()> {
        let spec = &self.lease.j.specs[0];
        if q.scope != spec.scope
            || q.source_frontier != spec.source_frontier
            || q.monotonic_micros == 0
            || q.deadline_micros.checked_sub(q.monotonic_micros) != Some(2_000_000)
            || q.observation.len() != 1
            || q.observation[0] > 6
        {
            return Err(BAD);
        }
        canonical_cell_step_request_digest_v1(&spec.definition, &q)?;

        // We retained both exclusive handles across the static/dynamic split.
        if self.lease.j.file.metadata().map_err(|_| UNCERTAIN)?.len() != self.lease.physical_len
            || self.lease.check_anchor()? != self.target
        {
            return Err(UNCERTAIN);
        }
        self.lease.input.push(q);
        Ok(())
    }
    pub fn activate(mut self, q: CellStepInputV1) -> R<NumericalLeaseV2> {
        self.bind_checked(q)?;
        let offset = self.lease.context.len();
        if self.lease.redo() && self.lease.rd_disk(false)?.packed != self.records {
            return Err(UNCERTAIN);
        }
        if self.lease.recorded.is_some()
            && self.lease.match_recorded(&self.records[offset..], false)? != self.target
        {
            return Err(UNCERTAIN);
        }
        self.lease
            .reconstruct(&self.records[offset..], self.target)?;
        Ok(self.lease)
    }
}
