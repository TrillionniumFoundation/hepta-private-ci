// A checkpoint for an exact replayed prefix, using the current native format.
// Planning is pure. Only the caller that retains and validates the complete
// dependent suffix may stage these artifacts and publish the combined image.

pub(super) struct NativePrefixCheckpoint {
    reference_line: Vec<u8>,
    artifacts: Option<NativePrefixArtifacts>,
}

struct NativePrefixArtifacts {
    archive_path: PathBuf,
    checkpoint_path: PathBuf,
    checkpoint_bytes: Vec<u8>,
    archive_segment_digest: String,
    archive_chain_digest: String,
    checkpoint_digest: String,
    generation: u64,
    previous_generation: u64,
    previous_archive_chain_digest: Option<String>,
    previous_checkpoint_digest: Option<String>,
}

impl NativePrefixCheckpoint {
    pub(super) fn prepare(
        native: &NativeJournal,
        journal_path: &Path,
        prefix_bytes: &[u8],
    ) -> Result<Option<Self>, Error> {
        if prefix_bytes.len() as u64 > super::MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
        if native.records.is_empty() {
            // Empty checkpoints can legally be followed by another empty
            // checkpoint. Retain the exact last reference and its generation,
            // rather than advancing it past a later original suffix reference.
            let mut reference_line = None;
            for line in prefix_bytes.split_inclusive(|byte| *byte == b'\n') {
                if line.starts_with(JOURNAL_PREFIX.as_bytes()) {
                    reference_line = Some(line.to_vec());
                }
            }
            let Some(reference_line) = reference_line else {
                return if *native == NativeJournal::default() {
                    Ok(None)
                } else {
                    Err(Error::CorruptJournal("missing native prefix reference"))
                };
            };
            let text = std::str::from_utf8(&reference_line)
                .map_err(|_| Error::CorruptJournal("native prefix reference utf8"))?;
            let json = text
                .strip_prefix(JOURNAL_PREFIX)
                .ok_or(Error::CorruptJournal("native prefix reference shape"))?;
            let mut retained = NativeJournal::default();
            retained.replay(json)?;
            if retained != *native {
                return Err(Error::CorruptJournal("native prefix reference state"));
            }
            return Ok(Some(Self {
                reference_line,
                artifacts: None,
            }));
        }

        let archive_segment_digest = sha256_hex(
            b"hepta.inference-control.archive-segment.v1\0",
            prefix_bytes,
        );
        let archive_chain_digest = sha256_hex(
            b"hepta.inference-control.archive-chain.v1\0",
            format!(
                "{}:{}",
                native.archive_chain_digest.as_deref().unwrap_or("genesis"),
                archive_segment_digest
            )
            .as_bytes(),
        );
        let generation = native
            .checkpoint_generation
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;
        let now_unix_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| Error::InvalidTime)?
            .as_millis()
            .try_into()
            .map_err(|_| Error::ArithmeticOverflow)?;
        // Preserve every field of every modern record. In particular expiry
        // does not remove an encrypted reference or manufacture deletion proof.
        let checkpoint = NativeCheckpoint {
            schema_version: CHECKPOINT_SCHEMA_VERSION,
            generation,
            maximum_in_flight: native.maximum_in_flight,
            records: native.records.clone(),
            ndu_final_use: native.ndu_final_use.clone(),
            archive_segment_digest: archive_segment_digest.clone(),
            archive_chain_digest: archive_chain_digest.clone(),
            created_at_unix_ms: now_unix_ms,
        };
        let checkpoint_bytes = serde_json::to_vec(&checkpoint)
            .map_err(|_| Error::CorruptJournal("native checkpoint encode"))?;
        if checkpoint_bytes.len() as u64 > MAX_CHECKPOINT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let checkpoint_digest = sha256_hex(
            b"hepta.inference-control.checkpoint.v1\0",
            &checkpoint_bytes,
        );
        let parent = absolute_parent(journal_path)?;
        let name = journal_path
            .file_name()
            .ok_or(Error::InvalidIdentity("native journal path"))?;
        let absolute_journal = parent.join(name);
        let archive_path = sibling_directory(&absolute_journal, "archive")
            .join(format!("{archive_segment_digest}.journal"));
        let checkpoint_path = sibling_directory(&absolute_journal, "checkpoints")
            .join(format!("{checkpoint_digest}.json"));
        let reference = Event::CheckpointReference {
            generation,
            checkpoint_path: checkpoint_path
                .to_str()
                .ok_or(Error::InvalidIdentity("native checkpoint path"))?
                .to_string(),
            checkpoint_digest: checkpoint_digest.clone(),
            archive_segment_digest: archive_segment_digest.clone(),
            archive_chain_digest: archive_chain_digest.clone(),
        };
        let reference_json = serde_json::to_string(&reference)
            .map_err(|_| Error::CorruptJournal("native checkpoint reference encode"))?;
        let reference_line = format!("{JOURNAL_PREFIX}{reference_json}\n").into_bytes();
        if reference_line.len() > super::MAX_JOURNAL_LINE_BYTES {
            return Err(Error::CapacityExceeded);
        }
        Ok(Some(Self {
            reference_line,
            artifacts: Some(NativePrefixArtifacts {
                archive_path,
                checkpoint_path,
                checkpoint_bytes,
                archive_segment_digest,
                archive_chain_digest,
                checkpoint_digest,
                generation,
                previous_generation: native.checkpoint_generation,
                previous_archive_chain_digest: native.archive_chain_digest.clone(),
                previous_checkpoint_digest: native.checkpoint_digest.clone(),
            }),
        }))
    }

    pub(super) fn reference_line(&self) -> &[u8] {
        &self.reference_line
    }

    pub(super) fn expected_native(&self, current: &NativeJournal) -> Result<NativeJournal, Error> {
        let mut expected = current.clone();
        if let Some(artifacts) = &self.artifacts {
            // A nonempty native prefix cannot legally load a later checkpoint.
            // All subsequent records must evolve through the retained suffix.
            if current.checkpoint_generation != artifacts.previous_generation
                || current.archive_chain_digest != artifacts.previous_archive_chain_digest
                || current.checkpoint_digest != artifacts.previous_checkpoint_digest
            {
                return Err(Error::CorruptJournal("native prefix lineage drift"));
            }
            expected.checkpoint_generation = artifacts.generation;
            expected.archive_chain_digest = Some(artifacts.archive_chain_digest.clone());
            expected.checkpoint_digest = Some(artifacts.checkpoint_digest.clone());
        }
        Ok(expected)
    }

    pub(super) fn stage(&self, prefix_bytes: &[u8]) -> Result<(), Error> {
        let Some(artifacts) = &self.artifacts else {
            return Ok(());
        };
        if sha256_hex(
            b"hepta.inference-control.archive-segment.v1\0",
            prefix_bytes,
        ) != artifacts.archive_segment_digest
        {
            return Err(Error::CorruptJournal("native prefix archive drift"));
        }
        let archive_dir = artifacts
            .archive_path
            .parent()
            .ok_or(Error::InvalidIdentity("native archive path"))?;
        let checkpoint_dir = artifacts
            .checkpoint_path
            .parent()
            .ok_or(Error::InvalidIdentity("native checkpoint path"))?;
        fs::create_dir_all(archive_dir)?;
        fs::create_dir_all(checkpoint_dir)?;
        set_owner_only_directory(archive_dir)?;
        set_owner_only_directory(checkpoint_dir)?;
        write_content_addressed(&artifacts.archive_path, prefix_bytes)?;
        sync_directory(archive_dir)?;
        write_content_addressed(&artifacts.checkpoint_path, &artifacts.checkpoint_bytes)?;
        sync_directory(checkpoint_dir)?;
        Ok(())
    }
}
