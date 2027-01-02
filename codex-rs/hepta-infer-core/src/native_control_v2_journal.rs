impl NativeJournal {
    fn apply_checkpoint_reference(
        &mut self,
        generation: u64,
        checkpoint_path: &str,
        checkpoint_digest: &str,
        archive_segment_digest: &str,
        archive_chain_digest: &str,
    ) -> Result<(), Error> {
        if generation == 0
            || generation <= self.checkpoint_generation
            || !self.records.is_empty()
            || !self.started_revisions.is_empty()
            || self.maximum_in_flight.is_some()
            || !Path::new(checkpoint_path).is_absolute()
        {
            return Err(Error::CorruptJournal("native checkpoint generation"));
        }
        validate_digest(checkpoint_digest, "native checkpoint")?;
        validate_digest(archive_segment_digest, "native archive segment")?;
        validate_digest(archive_chain_digest, "native archive chain")?;
        let path = Path::new(checkpoint_path);
        if path
            .file_name()
            .and_then(|name| name.to_str())
            .is_none_or(|name| name != format!("{checkpoint_digest}.json"))
        {
            return Err(Error::CorruptJournal("native checkpoint path"));
        }
        let bytes = read_native_private_file(path, MAX_CHECKPOINT_BYTES)?;
        if sha256_hex(b"hepta.inference-control.checkpoint.v1\0", &bytes) != checkpoint_digest {
            return Err(Error::CorruptJournal("native checkpoint digest"));
        }
        let checkpoint: NativeCheckpoint = serde_json::from_slice(&bytes)
            .map_err(|_| Error::CorruptJournal("native checkpoint decode"))?;
        if checkpoint.schema_version != CHECKPOINT_SCHEMA_VERSION
            || checkpoint.generation != generation
            || checkpoint.archive_segment_digest != archive_segment_digest
            || checkpoint.archive_chain_digest != archive_chain_digest
            || checkpoint.records.len() > super::MAX_RECORDS
            || checkpoint
                .maximum_in_flight
                .is_some_and(|limit| !(1..=256).contains(&limit))
        {
            return Err(Error::CorruptJournal("native checkpoint binding"));
        }
        for (id, record) in &checkpoint.records {
            if id != &record.request.request_id {
                return Err(Error::CorruptJournal("native checkpoint request key"));
            }
            validate_checkpoint_record(record)?;
            checkpoint::validate_checkpoint_record(
                record,
                checkpoint
                    .maximum_in_flight
                    .ok_or(Error::CorruptJournal("native checkpoint limit"))?,
            )?;
        }
        for (id, revision) in &checkpoint.started_revisions {
            let record = checkpoint
                .records
                .get(id)
                .ok_or(Error::CorruptJournal("native checkpoint Started identity"))?;
            checkpoint::validate_started_revision(record, Some(*revision))?;
        }
        if let Some(limit) = checkpoint.maximum_in_flight
            && checkpoint
                .records
                .values()
                .filter(|record| record.state != NativeReservationState::Released)
                .count()
                > limit
        {
            return Err(Error::CorruptJournal("native checkpoint capacity"));
        }
        if checkpoint.records.is_empty() && checkpoint.maximum_in_flight.is_some() {
            return Err(Error::CorruptJournal("native empty checkpoint counters"));
        }
        self.active_reservations = checkpoint
            .records
            .values()
            .filter(|record| record.state != NativeReservationState::Released)
            .count();
        self.maximum_in_flight = checkpoint.maximum_in_flight;
        self.records = checkpoint.records;
        self.started_revisions = checkpoint.started_revisions;
        self.checkpoint_generation = generation;
        self.archive_chain_digest = Some(archive_chain_digest.to_string());
        self.checkpoint_digest = Some(checkpoint_digest.to_string());
        Ok(())
    }
}
