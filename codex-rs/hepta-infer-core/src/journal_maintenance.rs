//! Explicit bounded checkpoint publication. Final Native snapshots must not
//! replace the earlier Native cuts witnessed by Capture or Material events.
//! This restores explicit compaction only: append does not silently reclaim a
//! journal that the current caller's byte-budget contract requires it to reject.
use super::*;

impl DurableInferenceControl {
    pub fn journal_capacity_status(&self) -> JournalCapacityStatus {
        let reserved = self.all_reserved_bytes().unwrap_or(/*default*/ u64::MAX);
        JournalCapacityStatus {
            journal_bytes: self.journal_bytes,
            maximum_journal_bytes: MAX_JOURNAL_BYTES,
            reserved_headroom_bytes: reserved,
            admissible_bytes: MAX_JOURNAL_BYTES
                .saturating_sub(self.journal_bytes)
                .saturating_sub(reserved),
            legacy_records: self.records.len(),
            native_records: self.native.records.len(),
            generation_records: self.generation.records.len(),
        }
    }

    /// Compact a replaceable prefix without changing any retained identity,
    /// live incarnation or current budget obligation. Once Capture, Material
    /// Neuron, retrieval-selector, native-retrieval, local-candidate or native-candidate history begins, the complete original event suffix
    /// is retained byte for byte, including subsequent Native events.
    ///
    /// A prefix whose checkpoint would grow cannot be reclaimed in that case.
    /// The framing count authenticates no external claim and counts only the
    /// checkpointed prefix state; ordinary suffix replay remains mandatory.
    pub fn compact_journal(&mut self) -> Result<JournalCompactionReceipt, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if self._writer_lock.is_none() {
            return Err(Error::InvalidIdentity(
                "descriptor-only journal has no compaction path",
            ));
        }
        let before_bytes = self.journal_bytes;
        let image = self.checkpoint_image()?;
        self.replace_with_checkpoint_image(&image)?;
        Ok(JournalCompactionReceipt {
            before_bytes,
            after_bytes: self.journal_bytes,
            legacy_records: self.records.len(),
            native_records: self.native.records.len(),
            generation_records: self.generation.records.len(),
            reserved_headroom_bytes: self.all_reserved_bytes()?,
        })
    }

    pub(super) fn all_reserved_bytes(&self) -> Result<u64, Error> {
        budget_io::combined_bytes(
            self.reserved_headroom_bytes,
            self.capture
                .pending_response_bytes()
                .checked_add(self.features.pending_response_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_retrieval.pending_response_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            self.material
                .pending_completion_bytes()
                .checked_add(self.local_candidate.pending_commit_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_candidate.pending_commit_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            self.neuron.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
        )
    }

    pub(super) fn append_fits_with_families(
        &self,
        committed_and_family_bytes: u64,
        headroom_after: u64,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        pending_neuron_bytes: u64,
        pending_generation_bytes: u64,
    ) -> Result<bool, Error> {
        if committed_and_family_bytes
            .checked_add(headroom_after)
            .ok_or(Error::ArithmeticOverflow)?
            <= MAX_JOURNAL_BYTES
        {
            return Ok(true);
        }
        // Pre-maintenance journals did not reserve legacy/native liability.
        // Recover already-owned responsibility instead of admitting more work.
        // The pre-existing C/M/N/Generation committed+pending limit still applies.
        let current_reserved = self.all_reserved_bytes()?;
        let after_reserved = budget_io::combined_bytes(
            headroom_after,
            pending_response_bytes,
            pending_material_bytes,
            pending_neuron_bytes,
            pending_generation_bytes,
        )?;
        let overcommitted = !fits_with_headroom(
            self.journal_bytes,
            /*append_bytes*/ 0,
            current_reserved,
        )?;
        Ok(overcommitted
            && after_reserved < current_reserved
            && committed_and_family_bytes <= MAX_JOURNAL_BYTES)
    }

    pub(super) fn held_checkpoint_bytes(&mut self) -> Result<Vec<u8>, Error> {
        // This private bounded reader uses only the live owner's File. It never
        // calls open/open_file/replay_file or unlocks a cloned file description.
        let result = (|| -> Result<Vec<u8>, Error> {
            let expected = self.file.metadata()?.len();
            if expected > MAX_JOURNAL_BYTES || expected != self.journal_bytes {
                return Err(Error::CorruptJournal("checkpoint journal length changed"));
            }
            let position = self.file.stream_position()?;
            let mut bytes = Vec::new();
            let read = self.file.rewind().and_then(|()| {
                (&mut self.file)
                    .take(/*limit*/ MAX_JOURNAL_BYTES + 1)
                    .read_to_end(&mut bytes)
            });
            let restored = self.file.seek(std::io::SeekFrom::Start(position));
            read?;
            restored?;
            if bytes.len() as u64 != expected || self.file.metadata()?.len() != expected {
                return Err(Error::CorruptJournal(
                    "checkpoint journal changed while reading",
                ));
            }
            Ok(bytes)
        })();
        if result.is_err() {
            self.poisoned = true;
        }
        result
    }

    pub(super) fn checkpoint_image(&mut self) -> Result<Vec<u8>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if self._writer_lock.is_none() {
            return Err(Error::InvalidIdentity(
                "descriptor-only journal has no compaction path",
            ));
        }
        let bytes = self.held_checkpoint_bytes()?;
        let mut replayed = match checkpoint_replay::read(
            std::io::Cursor::new(bytes.as_slice()),
            self.capacity,
            /*capture_dependency_cut*/ true,
        ) {
            Ok(value) => value,
            Err(error) => {
                // The real retained file no longer replays, so this owner must
                // not append after merely failing the maintenance request.
                self.poisoned = true;
                return Err(error);
            }
        };
        let image = if let Some(cut) = replayed.dependency_cut.take() {
            if !self.matches_replayed_state(&replayed)? {
                self.poisoned = true;
                return Err(Error::CorruptJournal(
                    "checkpoint historical cut differs from owner",
                ));
            }
            let offset =
                usize::try_from(cut.suffix_offset).map_err(|_| Error::ArithmeticOverflow)?;
            if cut.prefix.len() > offset {
                return Err(Error::CapacityExceeded);
            }
            let suffix = bytes
                .get(offset..)
                .ok_or(Error::CorruptJournal("checkpoint dependency offset"))?;
            let mut image = cut.prefix;
            let size = image
                .len()
                .checked_add(suffix.len())
                .ok_or(Error::ArithmeticOverflow)?;
            if size as u64 > MAX_JOURNAL_BYTES {
                return Err(Error::CapacityExceeded);
            }
            image.extend_from_slice(suffix);
            image
        } else {
            if !self.retrieval_selectors.is_empty()
                || !self.native_retrieval.records.is_empty()
                || !self.capture.records.is_empty()
                || !self.material.records.is_empty()
                || !self.neuron.records.is_empty()
                || !self.features.is_empty()
                || !self.local_candidate.records.is_empty()
                || !self.native_candidate.records.is_empty()
            {
                self.poisoned = true;
                return Err(Error::CorruptJournal(
                    "checkpoint dependent history missing",
                ));
            }
            // Preserve the original validated current-state checkpoint behavior,
            // including bounded reconstruction of a large durable revision.
            checkpoint_state_image(
                &self.records,
                &self.native,
                &self.generation,
                &self.local_candidate,
            )?
        };
        let candidate = checkpoint_replay::read(
            std::io::Cursor::new(image.as_slice()),
            self.capacity,
            /*capture_dependency_cut*/ false,
        )?;
        if !self.matches_replayed_state(&candidate)? {
            return Err(Error::CorruptJournal(
                "checkpoint replacement differs from owner",
            ));
        }
        // Validation creates only temporary replay incarnations. None replace the
        // live Native, Neuron or Generation owner, so existing local tokens retain
        // their original identity until this actual owner is closed.
        Ok(image)
    }

    pub(super) fn matches_replayed_state(
        &self,
        replayed: &checkpoint_replay::ReplayState,
    ) -> Result<bool, Error> {
        Ok(self.records == replayed.records
            && self.native.same_retained_state(&replayed.native)
            && self.retrieval_selectors == replayed.retrieval_selectors
            && self
                .native_retrieval
                .same_retained_state(&replayed.native_retrieval)
            && self.capture.records == replayed.capture.records
            && self.capture.pending_response_bytes() == replayed.capture.pending_response_bytes()
            && self.material.records == replayed.material.records
            && self.material.pending_completion_bytes()
                == replayed.material.pending_completion_bytes()
            && self.features.same_retained_state(&replayed.features)
            && self.features.pending_response_bytes() == replayed.features.pending_response_bytes()
            && self.neuron.records == replayed.neuron.records
            && self.neuron.reservation_owners == replayed.neuron.reservation_owners
            && self.neuron.pending_completion_bytes() == replayed.neuron.pending_completion_bytes()
            && self.local_candidate == replayed.local_candidate
            && self.native_candidate.records == replayed.native_candidate.records
            && self.native_candidate.pending_commit_bytes()
                == replayed.native_candidate.pending_commit_bytes()
            && self.generation.records == replayed.generation.records
            && self.generation.reserved_bytes()? == replayed.generation.reserved_bytes()?
            && self.reserved_headroom_bytes
                == required_headroom(&replayed.records, &replayed.native)?)
    }

    pub(super) fn replace_with_checkpoint_image(&mut self, image: &[u8]) -> Result<(), Error> {
        if self._writer_lock.is_none() {
            return Err(Error::InvalidIdentity(
                "descriptor-only journal has no compaction path",
            ));
        }
        let required = self.all_reserved_bytes()?;
        if image.len() as u64 > MAX_JOURNAL_BYTES
            || (image.len() as u64 > self.journal_bytes
                && !fits_with_headroom(image.len() as u64, /*append_bytes*/ 0, required)?)
        {
            // An expanded snapshot must not spend already-owned terminal bytes.
            // Shrinking an old overcommitted image is still allowed for drain.
            return Err(Error::CapacityExceeded);
        }
        let temporary_path = compaction_path(&self.path);
        match fs::remove_file(&temporary_path) {
            Ok(()) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
        }
        let mut options = OpenOptions::new();
        options
            .create_new(/*create_new*/ true)
            .read(/*read*/ true)
            .write(/*write*/ true)
            .append(/*append*/ true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(/*mode*/ 0o600);
        }
        let mut replacement = options.open(&temporary_path)?;
        replacement
            .try_lock()
            .map_err(|_| Error::WriterUnavailable)?;
        let staged = budget_io::persist(&mut replacement, image);
        if let Err(error) = staged {
            let _ = fs::remove_file(&temporary_path);
            return Err(error.into());
        }
        maybe_crash_compaction("before_rename");
        if let Err(error) = fs::rename(&temporary_path, &self.path) {
            let _ = fs::remove_file(&temporary_path);
            return Err(error.into());
        }
        // The replacement inode was locked before rename. Install it before the
        // directory fsync so even an indeterminate fsync result remains fenced.
        self.file = replacement;
        self.journal_bytes = image.len() as u64;
        maybe_crash_compaction("after_rename");
        #[cfg(unix)]
        let parent = self
            .path
            .parent()
            .filter(|parent| !parent.as_os_str().is_empty())
            .unwrap_or_else(|| Path::new("."));
        #[cfg(unix)]
        if let Err(error) = File::open(parent).and_then(|directory| budget_io::sync_all(&directory))
        {
            self.poisoned = true;
            return Err(error.into());
        }
        Ok(())
    }
}

/// Encode only the supplied replay cut. C/M/N history is carried separately
/// as its original ordered suffix; it is never synthesized from final records.
pub(super) fn checkpoint_state_image(
    records: &BTreeMap<String, RequestRecord>,
    native: &native::NativeJournal,
    generation: &generation::GenerationJournal,
    local_candidate: &local_candidate::LocalCandidateJournalV1,
) -> Result<Vec<u8>, Error> {
    let count = records
        .len()
        .checked_add(native.records.len())
        .and_then(|count| count.checked_add(generation.records.len()))
        .ok_or(Error::ArithmeticOverflow)?;
    if count > MAX_RECORDS {
        return Err(Error::CapacityExceeded);
    }
    let mut image = format!("{}{count}\n", checkpoint_frame::HEADER).into_bytes();
    for record in records.values() {
        validate_legacy_checkpoint(record)?;
        if local_candidate.append_source_checkpoint(&mut image, record)? {
            continue;
        }
        let json = serde_json::to_string(record)
            .map_err(|_| Error::CorruptJournal("legacy checkpoint encode"))?;
        push_image_line(&mut image, LEGACY_CHECKPOINT_PREFIX, &json)?;
    }
    native.append_checkpoint_lines(&mut image)?;
    generation.append_checkpoint_lines(&mut image)?;
    push_image_line(&mut image, checkpoint_frame::END, "")?;
    Ok(image)
}

fn fits_with_headroom(
    current_bytes: u64,
    append_bytes: u64,
    required_headroom: u64,
) -> Result<bool, Error> {
    let total = current_bytes
        .checked_add(append_bytes)
        .and_then(|value| value.checked_add(required_headroom))
        .ok_or(Error::ArithmeticOverflow)?;
    Ok(total <= MAX_JOURNAL_BYTES)
}

pub(super) fn replace_headroom(current: u64, previous: u64, next: u64) -> Result<u64, Error> {
    current
        .checked_sub(previous)
        .and_then(|value| value.checked_add(next))
        .ok_or(Error::ArithmeticOverflow)
}

pub(super) fn required_headroom(
    records: &BTreeMap<String, RequestRecord>,
    native: &native::NativeJournal,
) -> Result<u64, Error> {
    let legacy = records.values().try_fold(/*init*/ 0_u64, |total, record| {
        total
            .checked_add(legacy_record_headroom(record))
            .ok_or(Error::ArithmeticOverflow)
    })?;
    legacy
        .checked_add(native.required_headroom_bytes()?)
        .ok_or(Error::ArithmeticOverflow)
}

pub(super) fn legacy_record_headroom(record: &RequestRecord) -> u64 {
    match record.state {
        RequestState::Pending => LEGACY_TERMINAL_HEADROOM_BYTES,
        RequestState::Reserved => 12 * 1024,
        RequestState::Assigned => 8 * 1024,
        RequestState::Cancelling => 4 * 1024,
        RequestState::Completed
        | RequestState::Failed
        | RequestState::Cancelled
        | RequestState::Indeterminate => 0,
    }
}

pub(super) fn push_image_line(image: &mut Vec<u8>, prefix: &str, json: &str) -> Result<(), Error> {
    let line_bytes = prefix
        .len()
        .checked_add(json.len())
        .and_then(|value| value.checked_add(/*rhs*/ 1))
        .ok_or(Error::ArithmeticOverflow)?;
    if line_bytes > MAX_JOURNAL_LINE_BYTES {
        return Err(Error::CapacityExceeded);
    }
    let next = image
        .len()
        .checked_add(line_bytes)
        .ok_or(Error::ArithmeticOverflow)?;
    if next as u64 > MAX_JOURNAL_BYTES {
        return Err(Error::CapacityExceeded);
    }
    image.extend_from_slice(prefix.as_bytes());
    image.extend_from_slice(json.as_bytes());
    image.push(b'\n');
    Ok(())
}

pub(super) fn compaction_path(path: &Path) -> PathBuf {
    let mut value = path.as_os_str().to_os_string();
    value.push(COMPACTION_TEMP_SUFFIX);
    PathBuf::from(value)
}

#[cfg(test)]
fn maybe_crash_compaction(stage: &str) {
    if std::env::var("HEPTA_INFERENCE_COMPACTION_CRASH_STAGE").as_deref() == Ok(stage) {
        std::process::exit(match stage {
            "before_rename" => 74,
            "after_rename" => 75,
            _ => 76,
        });
    }
}

#[cfg(not(test))]
fn maybe_crash_compaction(_stage: &str) {}

pub(super) fn replay_legacy_checkpoint(
    records: &mut BTreeMap<String, RequestRecord>,
    json: &str,
) -> Result<String, Error> {
    let record: RequestRecord = serde_json::from_str(json)
        .map_err(|_| Error::CorruptJournal("legacy checkpoint decode"))?;
    validate_legacy_checkpoint(&record)?;
    let request_id = record.request.request_id.clone();
    if records.insert(request_id.clone(), record).is_some() {
        return Err(Error::CorruptJournal("duplicate legacy checkpoint"));
    }
    Ok(request_id)
}

fn validate_legacy_checkpoint(record: &RequestRecord) -> Result<(), Error> {
    validate_request(/*now_ms*/ 0, &record.request)?;
    if let Some(reservation) = &record.reservation {
        validate_reservation(/*now_ms*/ 0, reservation)?;
        if reservation.maximum_tokens < record.request.maximum_tokens
            || record.consumed_tokens > reservation.maximum_tokens
        {
            return Err(Error::UsageExceeded);
        }
    }
    if let Some(assignment) = &record.assignment {
        validate_assignment(assignment)?;
    }
    if let Some(digest) = &record.terminal_observation_digest {
        validate_digest(digest, "legacy terminal observation")?;
    }
    let events = legacy_checkpoint_events(record)?;
    let mut replayed = BTreeMap::new();
    for event in &events {
        apply_event(&mut replayed, event, /*replay*/ true)?;
    }
    if replayed.get(&record.request.request_id) != Some(record) || replayed.len() != 1 {
        return Err(Error::CorruptJournal("legacy checkpoint state"));
    }
    Ok(())
}

fn legacy_checkpoint_events(record: &RequestRecord) -> Result<Vec<Event>, Error> {
    let request_id = record.request.request_id.clone();
    let mut events = vec![Event::Submit(record.request.clone())];
    let mut revision = 1_u64;
    if let Some(reservation) = &record.reservation {
        events.push(Event::Reserve {
            request_id: request_id.clone(),
            expected_revision: revision,
            reservation: reservation.clone(),
        });
        revision += 1;
    }
    if let Some(assignment) = &record.assignment {
        if record.reservation.is_none() {
            return Err(Error::CorruptJournal("legacy checkpoint assignment"));
        }
        events.push(Event::Assign {
            request_id: request_id.clone(),
            expected_revision: revision,
            assignment: assignment.clone(),
        });
        revision += 1;
    }
    if let Some(observation_digest) = &record.terminal_observation_digest {
        let reservation = record
            .reservation
            .as_ref()
            .ok_or(Error::CorruptJournal("legacy checkpoint reservation"))?;
        let assignment = record
            .assignment
            .as_ref()
            .ok_or(Error::CorruptJournal("legacy checkpoint assignment"))?;
        if record.revision == revision + 2 {
            events.push(Event::Cancel {
                request_id: request_id.clone(),
                expected_revision: revision,
            });
            revision += 1;
        } else if record.revision != revision + 1 {
            return Err(Error::CorruptJournal("legacy checkpoint revision"));
        }
        let terminal_observed = record.state != RequestState::Indeterminate;
        events.push(Event::Settle {
            request_id: request_id.clone(),
            expected_revision: revision,
            observation_digest: observation_digest.clone(),
            observation: TerminalObservation {
                request_id,
                reservation_id: reservation.reservation_id.clone(),
                worker_id: assignment.worker_id.clone(),
                worker_generation: assignment.worker_generation,
                model_digest: record.request.model_digest.clone(),
                payload_digest: record.request.payload_digest.clone(),
                terminal_observed,
                terminal_status: terminal_observed.then_some(record.state),
                output_digest: (record.state == RequestState::Completed)
                    .then(|| observation_digest.clone()),
                consumed_tokens: record.consumed_tokens,
                usage_units: record.usage_units,
            },
        });
        return Ok(events);
    }
    match record.state {
        RequestState::Pending if revision == 1 && record.revision == 1 => {}
        RequestState::Reserved if revision == 2 && record.revision == 2 => {}
        RequestState::Assigned if revision == 3 && record.revision == 3 => {}
        RequestState::Cancelling if revision == 3 && record.revision == 4 => {
            events.push(Event::Cancel {
                request_id,
                expected_revision: revision,
            });
        }
        RequestState::Cancelled
            if record.assignment.is_none() && record.revision == revision + 1 =>
        {
            events.push(Event::Cancel {
                request_id,
                expected_revision: revision,
            });
        }
        _ => return Err(Error::CorruptJournal("legacy checkpoint state")),
    }
    Ok(events)
}
