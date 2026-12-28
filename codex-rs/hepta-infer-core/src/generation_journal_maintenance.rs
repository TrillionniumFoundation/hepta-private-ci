//! Compact generation and legacy control state while preserving the current
//! native archive/checkpoint protocol and the same locked writer.
use super::*;

impl DurableInferenceControl {
    pub fn journal_capacity_status(&self) -> JournalCapacityStatus {
        let reserved = self
            .capture
            .pending_response_bytes()
            .saturating_add(self.material.pending_completion_bytes())
            .saturating_add(self.neuron.pending_receipt_bytes())
            .saturating_add(self.neuron_dispatch.pending_completion_bytes())
            .saturating_add(self.features.pending_response_bytes())
            .saturating_add(self.local_candidate.pending_commit_bytes())
            .saturating_add(self.native_candidate.pending_commit_bytes())
            .saturating_add(self.generation.reserved_bytes().unwrap_or(u64::MAX))
            .saturating_add(self.native.required_headroom_bytes().unwrap_or(u64::MAX))
            .saturating_add(self.ordinary_reserved_bytes);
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

    /// Preserve every retained identity. Native state first uses its existing
    /// content-addressed checkpoint, including protected output and archive
    /// lineage. Only generation and legacy records use the inline set below.
    pub fn compact_journal(&mut self) -> Result<JournalCompactionReceipt, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if !self.owns_path {
            return Err(Error::InvalidIdentity(
                "descriptor-only journal has no compaction path",
            ));
        }
        // Whole-owner maintenance can preserve these earlier cuts only by
        // validating and retaining the complete ordered dependent suffix.
        // Native-only maintenance keeps its existing refusal.
        if !self.capture.records.is_empty()
            || !self.material.records.is_empty()
            || !self.neuron.records.is_empty()
            || !self.neuron_dispatch.records.is_empty()
            || !self.features.records.is_empty()
            || !self.native_candidate.records.is_empty()
        {
            return self.compact_dependent_journal();
        }
        let before_bytes = self.journal_bytes;
        let mut image = self.generation_checkpoint_image()?;
        let result = (|| {
            self.validate_generation_path_owner()?;
            if !self.native.records.is_empty() {
                self.compact_native_journal_for_generation()?;
            }
            let current = self.generation_maintenance_bytes()?;
            let candidate_history = self
                .local_candidate
                .checkpoint_history(&self.records, &current)?;
            // Bind the presence of the exact modern native reference inside
            // the complete set, without decoding it into an older native format.
            let mut native_reference_seen = false;
            for line in current.split_inclusive(|byte| *byte == b'\n') {
                if !line.ends_with(b"\n") {
                    return Err(Error::CorruptJournal("incomplete maintenance line"));
                }
                if line.starts_with(native::JOURNAL_PREFIX.as_bytes()) {
                    let text = std::str::from_utf8(line)
                        .map_err(|_| Error::CorruptJournal("native checkpoint reference utf8"))?;
                    if native_reference_seen || !checkpoint_frame::is_native_reference(text)? {
                        return Err(Error::CorruptJournal("native checkpoint reference shape"));
                    }
                    let header_end = image
                        .iter()
                        .position(|byte| *byte == b'\n')
                        .ok_or(Error::CorruptJournal("checkpoint header"))?;
                    let count = self.records.len() + self.generation.records.len();
                    let mut combined =
                        format!("{}{count}\n", checkpoint_frame::NATIVE_HEADER).into_bytes();
                    combined.extend_from_slice(&image[header_end + 1..]);
                    image = combined;
                    native_reference_seen = true;
                    let next = image
                        .len()
                        .checked_add(line.len())
                        .ok_or(Error::ArithmeticOverflow)?;
                    if line.len() > MAX_JOURNAL_LINE_BYTES || next as u64 > MAX_JOURNAL_BYTES {
                        return Err(Error::CapacityExceeded);
                    }
                    image.extend_from_slice(line);
                }
            }
            push_image_line(&mut image, checkpoint_frame::END, "")?;
            image.extend_from_slice(&candidate_history);
            self.replace_generation_checkpoint(&image)
        })();
        if matches!(
            &result,
            Err(Error::Io(_)) | Err(Error::WriterUnavailable) | Err(Error::CorruptJournal(_))
        ) {
            self.poisoned = true;
        }
        result?;
        Ok(JournalCompactionReceipt {
            before_bytes,
            after_bytes: self.journal_bytes,
            legacy_records: self.records.len(),
            native_records: self.native.records.len(),
            generation_records: self.generation.records.len(),
            reserved_headroom_bytes: self
                .required_append_bytes(/*next_bytes*/ 0, self.generation.reserved_bytes()?)?,
        })
    }

    fn generation_checkpoint_image(&self) -> Result<Vec<u8>, Error> {
        checkpoint_state_image(&self.records, &self.generation, &self.local_candidate)
    }

    fn validate_generation_path_owner(&self) -> Result<(), Error> {
        let named = fs::symlink_metadata(&self.path)?;
        if !named.is_file() {
            return Err(Error::CorruptJournal("generation journal path identity"));
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            let owned = self.file.metadata()?;
            if (named.dev(), named.ino()) != (owned.dev(), owned.ino()) {
                return Err(Error::CorruptJournal("generation journal path identity"));
            }
        }
        Ok(())
    }

    pub(super) fn generation_maintenance_bytes(&mut self) -> Result<Vec<u8>, Error> {
        self.validate_generation_path_owner()?;
        let bytes = native::read_native_private_handle(&mut self.file, MAX_JOURNAL_BYTES)?;
        if bytes.len() as u64 != self.journal_bytes {
            return Err(Error::CorruptJournal("journal metadata drift"));
        }
        Ok(bytes)
    }

    fn replace_generation_checkpoint(&mut self, image: &[u8]) -> Result<(), Error> {
        let without_ordinary = self
            .required_append_bytes(image.len() as u64, self.generation.reserved_bytes()?)?
            .checked_sub(self.ordinary_reserved_bytes)
            .ok_or(Error::ArithmeticOverflow)?;
        if !self.replacement_fits_with_ordinary_headroom(image.len() as u64, without_ordinary)? {
            return Err(Error::CapacityExceeded);
        }
        self.publish_generation_checkpoint(image, None)
    }

    // Callers validate the complete image and its liability predicate before
    // entering this common locked replacement sequence.
    pub(super) fn publish_generation_checkpoint(
        &mut self,
        image: &[u8],
        native_after: Option<native::NativeJournal>,
    ) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if !self.owns_path {
            return Err(Error::InvalidIdentity(
                "descriptor-only journal has no compaction path",
            ));
        }
        self.validate_generation_path_owner()?;
        let mut name = self.path.as_os_str().to_os_string();
        name.push(".generation-checkpoint.tmp");
        let temporary_path = PathBuf::from(name);
        let mut options = OpenOptions::new();
        options.create_new(true).read(true).append(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(0o600);
        }
        let mut replacement = options.open(&temporary_path)?;
        replacement.try_lock().map_err(|error| match error {
            std::fs::TryLockError::WouldBlock => Error::WriterUnavailable,
            std::fs::TryLockError::Error(error) => Error::from(error),
        })?;
        let staged = replacement
            .write_all(image)
            .and_then(|()| replacement.flush())
            .and_then(|()| replacement.sync_all());
        if let Err(error) = staged {
            let _ = fs::remove_file(&temporary_path);
            return Err(error.into());
        }
        self.validate_generation_path_owner()?;
        if let Err(error) = fs::rename(&temporary_path, &self.path) {
            let _ = fs::remove_file(&temporary_path);
            return Err(error.into());
        }
        // Lock the new inode before rename and install it before directory
        // persistence: an uncertain result must retain the actual named owner.
        self.file = replacement;
        self.journal_bytes = image.len() as u64;
        if let Some(native_after) = native_after {
            // This is a clone of the live state with only planned checkpoint
            // lineage changed, never a temporary replay owner's state.
            self.native = native_after;
        }
        #[cfg(unix)]
        {
            let parent = self
                .path
                .parent()
                .filter(|parent| !parent.as_os_str().is_empty())
                .unwrap_or_else(|| Path::new("."));
            File::open(parent)?.sync_all()?;
        }
        Ok(())
    }
}

pub(super) fn checkpoint_state_image(
    records: &BTreeMap<String, RequestRecord>,
    generation: &generation::GenerationJournal,
    local_candidate: &local_candidate::LocalCandidateJournalV1,
) -> Result<Vec<u8>, Error> {
    let count = records.len() + generation.records.len();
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
    generation.append_checkpoint_lines(&mut image)?;
    Ok(image)
}

pub(super) fn push_image_line(image: &mut Vec<u8>, prefix: &str, json: &str) -> Result<(), Error> {
    let line_bytes = prefix
        .len()
        .checked_add(json.len())
        .and_then(|value| value.checked_add(1))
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
