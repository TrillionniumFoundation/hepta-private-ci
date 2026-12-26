//! The current bounded journal reader, shared by cold open and prefix validation.
//! It neither locks nor syncs a descriptor and never installs a live owner.
use super::*;

pub(super) struct DependencyCut {
    pub(super) suffix_offset: u64,
    pub(super) prefix: Vec<u8>,
    pub(super) native: native::NativeJournal,
}

pub(super) struct ReplayState {
    pub(super) records: BTreeMap<String, RequestRecord>,
    pub(super) native: native::NativeJournal,
    pub(super) generation: generation::GenerationJournal,
    pub(super) capture: capture::NativeCaptureJournal,
    pub(super) neuron: feature_request::NeuronFeatureJournal,
    pub(super) neuron_dispatch: neuron::NeuronJournal,
    pub(super) features: feature::NeuronFeatureJournal,
    pub(super) material: material::NativeTurnMaterialJournal,
    pub(super) local_candidate: local_candidate::LocalCandidateJournalV1,
    pub(super) native_candidate: native_candidate::NativeCandidateJournalV1,
    pub(super) journal_bytes: u64,
    pub(super) dependency_cut: Option<DependencyCut>,
    #[cfg(test)]
    pub(super) identity_work: usize,
}

// Count the actual namespace membership probes in tests. The production
// checks still run at their original locations, including the single final
// whole-state pass; no obsolete per-frame reservation index is restored.
#[derive(Default)]
struct ReplayIdentityChecks {
    #[cfg(test)]
    work: usize,
}

impl ReplayIdentityChecks {
    fn contains<T>(&mut self, records: &BTreeMap<String, T>, id: &str) -> bool {
        #[cfg(test)]
        {
            self.work += 1;
        }
        records.contains_key(id)
    }
}

pub(super) fn read(
    input: impl Read,
    capacity: usize,
    capture_dependency_cut: bool,
) -> Result<ReplayState, Error> {
    if capacity == 0 || capacity > MAX_RECORDS {
        return Err(Error::CapacityExceeded);
    }
    let mut records = BTreeMap::new();
    let mut native = native::NativeJournal::default();
    let mut generation = generation::GenerationJournal::default();
    let mut capture = capture::NativeCaptureJournal::default();
    let mut neuron = feature_request::NeuronFeatureJournal::default();
    let mut neuron_dispatch = neuron::NeuronJournal::default();
    let mut features = feature::NeuronFeatureJournal::default();
    let mut material = material::NativeTurnMaterialJournal::default();
    let mut local_candidate = local_candidate::LocalCandidateJournalV1::default();
    let mut native_candidate = native_candidate::NativeCandidateJournalV1::default();
    let mut reader = BufReader::new(input);
    let mut journal_bytes = 0_u64;
    let mut line = Vec::new();
    let mut checkpoint_frame = checkpoint_frame::CheckpointFrame::default();
    let mut dependency_cut = None;
    let mut identity_checks = ReplayIdentityChecks::default();
    loop {
        // Empty historical lines carry no state. Consume the buffered run
        // while charging every byte to the same journal limit. Checkpoint and
        // dependency-cut offsets still include all skipped bytes.
        let blank_bytes = reader
            .fill_buf()?
            .iter()
            .take_while(|byte| **byte == b'\n')
            .count();
        if blank_bytes > 0 {
            journal_bytes = journal_bytes
                .checked_add(blank_bytes as u64)
                .ok_or(Error::ArithmeticOverflow)?;
            if journal_bytes > MAX_JOURNAL_BYTES {
                return Err(Error::CapacityExceeded);
            }
            reader.consume(blank_bytes);
            continue;
        }
        line.clear();
        // Bound actual reads and allocation, including files whose metadata
        // races with open. One extra byte distinguishes EOF from overflow.
        let remaining = MAX_JOURNAL_BYTES.saturating_sub(journal_bytes) + 1;
        let limit = remaining.min(MAX_JOURNAL_LINE_BYTES as u64 + 1);
        let count = (&mut reader).take(limit).read_until(b'\n', &mut line)?;
        if count == 0 {
            break;
        }
        journal_bytes += count as u64;
        if count > MAX_JOURNAL_LINE_BYTES || journal_bytes > MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
        if line.pop() != Some(b'\n') {
            return Err(Error::CorruptJournal("incomplete line"));
        }
        if line.last() == Some(&b'\r') {
            line.pop();
        }
        let line = std::str::from_utf8(&line).map_err(|_| Error::CorruptJournal("utf8"))?;
        if line.is_empty() {
            continue;
        }
        if checkpoint_frame.observe(line, capacity)? {
            continue;
        }
        if capture_dependency_cut
            && dependency_cut.is_none()
            && (line.starts_with(capture::JOURNAL_PREFIX)
                || line.starts_with(material::JOURNAL_PREFIX)
                || line.starts_with(feature_request::JOURNAL_PREFIX)
                || line.starts_with(local_candidate::JOURNAL_PREFIX)
                || line.starts_with(native_candidate::JOURNAL_PREFIX))
        {
            dependency_cut = Some(DependencyCut {
                suffix_offset: journal_bytes - count as u64,
                prefix: generation_maintenance::checkpoint_state_image(
                    &records,
                    &generation,
                    &local_candidate,
                )?,
                native: native.clone(),
            });
        }
        if let Some(json) = line.strip_prefix(local_candidate::SOURCE_CHECKPOINT_PREFIX) {
            local_candidate.replay_source_checkpoint(&mut records, json)?;
        } else if let Some(json) = line.strip_prefix(LEGACY_CHECKPOINT_PREFIX) {
            replay_legacy_checkpoint(&mut records, json)?;
        } else if let Some(json) = line.strip_prefix(generation::CHECKPOINT_PREFIX) {
            generation.replay_checkpoint(json)?;
        } else if let Some(json) = line.strip_prefix(generation::JOURNAL_PREFIX) {
            generation.replay(json)?;
        } else if let Some(json) = line.strip_prefix(native::CHECKPOINT_PREFIX) {
            native.replay_checkpoint(json)?;
        } else if let Some(json) = line.strip_prefix(native::LEGACY_CHECKPOINT_PREFIX) {
            native.replay_legacy_checkpoint(json)?;
        } else if let Some(json) = line.strip_prefix(native::JOURNAL_PREFIX) {
            native.replay(json)?;
        } else if let Some(json) = line.strip_prefix(capture::JOURNAL_PREFIX) {
            capture.replay(json, &native.records)?;
        } else if let Some(json) = line.strip_prefix(feature_request::JOURNAL_PREFIX) {
            // Charge the actual frame length, including a CRLF terminator.
            if count > feature_request::MAX_EVENT_BYTES {
                return Err(Error::CapacityExceeded);
            }
            #[derive(Deserialize)]
            struct FeatureFormat {
                kind: Option<String>,
                frozen: Option<serde::de::IgnoredAny>,
            }
            let format: FeatureFormat =
                serde_json::from_str(json).map_err(|_| Error::CorruptJournal("feature format"))?;
            if format.kind.as_deref() == Some("observation")
                || (format.kind.as_deref() == Some("begin") && format.frozen.is_some())
            {
                neuron.replay(json, &records, &features.records)?;
            } else if format.kind.is_some() {
                if count as u64 > neuron::MAX_FRAME_BYTES {
                    return Err(Error::CapacityExceeded);
                }
                features.replay(json, &records, &neuron.records)?;
            } else {
                if count as u64 > neuron::MAX_FRAME_BYTES {
                    return Err(Error::CapacityExceeded);
                }
                let id = neuron_dispatch.replay(json)?;
                if identity_checks.contains(&records, &id)
                    || identity_checks.contains(&native.records, &id)
                    || identity_checks.contains(&generation.records, &id)
                {
                    return Err(Error::Conflict);
                }
            }
        } else if let Some(json) = line.strip_prefix(material::JOURNAL_PREFIX) {
            material.replay(json, &native.records)?;
        } else if let Some(json) = line.strip_prefix(local_candidate::JOURNAL_PREFIX) {
            local_candidate.replay(json, &records)?;
        } else if let Some(json) = line.strip_prefix(native_candidate::JOURNAL_PREFIX) {
            native_candidate.replay(json, &native.records)?;
        } else {
            let event = decode_event(line)?;
            if let Event::Settle {
                request_id,
                observation,
                ..
            } = &event
            {
                features.validate_settlement(request_id, observation, &neuron.records)?;
            }
            apply_event(&mut records, &event, /*replay*/ true)?;
            local_candidate.observe_source(&event);
        }
        if records.len()
            + native.records.len()
            + generation.records.len()
            + neuron_dispatch.records.len()
            > capacity
            || capture.records.len() > capacity
            || neuron.records.len() > capacity
            || features.records.len() > capacity
            || material.records.len() > capacity
            || local_candidate.records.len() > capacity
            || native_candidate.records.len() > capacity
        {
            return Err(Error::CapacityExceeded);
        }
        let generation_reserved = generation.reserved_bytes()?;
        let reserved = capture
            .pending_response_bytes()
            .checked_add(material.pending_completion_bytes())
            .and_then(|bytes| bytes.checked_add(neuron.pending_receipt_bytes()))
            .and_then(|bytes| bytes.checked_add(neuron_dispatch.pending_completion_bytes()))
            .and_then(|bytes| bytes.checked_add(features.pending_response_bytes()))
            .and_then(|bytes| bytes.checked_add(local_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(native_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(generation_reserved))
            .ok_or(Error::ArithmeticOverflow)?;
        if journal_bytes
            .checked_add(reserved)
            .ok_or(Error::ArithmeticOverflow)?
            > MAX_JOURNAL_BYTES
        {
            return Err(Error::CapacityExceeded);
        }
    }
    checkpoint_frame.finish()?;
    // Request IDs are retained throughout replay, including checkpoint
    // imports. One complete namespace check therefore detects every
    // cross-family collision without rescanning the history after each line.
    if records.keys().any(|id| {
        identity_checks.contains(&native.records, id)
            || identity_checks.contains(&generation.records, id)
    }) || native
        .records
        .keys()
        .any(|id| identity_checks.contains(&generation.records, id))
        || neuron_dispatch.records.keys().any(|id| {
            identity_checks.contains(&records, id)
                || identity_checks.contains(&native.records, id)
                || identity_checks.contains(&generation.records, id)
        })
        || records.values().any(|record| {
            record.reservation.as_ref().is_some_and(|reservation| {
                identity_checks.contains(
                    &neuron_dispatch.reservation_owners,
                    &reservation.reservation_id,
                )
            })
        })
    {
        return Err(Error::CapacityExceeded);
    }
    let generation_reserved = generation.reserved_bytes()?;
    let reserved = capture
        .pending_response_bytes()
        .checked_add(material.pending_completion_bytes())
        .and_then(|bytes| bytes.checked_add(neuron.pending_receipt_bytes()))
        .and_then(|bytes| bytes.checked_add(neuron_dispatch.pending_completion_bytes()))
        .and_then(|bytes| bytes.checked_add(features.pending_response_bytes()))
        .and_then(|bytes| bytes.checked_add(local_candidate.pending_commit_bytes()))
        .and_then(|bytes| bytes.checked_add(native_candidate.pending_commit_bytes()))
        .and_then(|bytes| bytes.checked_add(generation_reserved))
        .ok_or(Error::ArithmeticOverflow)?;
    if journal_bytes
        .checked_add(reserved)
        .ok_or(Error::ArithmeticOverflow)?
        > MAX_JOURNAL_BYTES
    {
        return Err(Error::CapacityExceeded);
    }
    Ok(ReplayState {
        records,
        native,
        generation,
        capture,
        neuron,
        neuron_dispatch,
        features,
        material,
        local_candidate,
        native_candidate,
        journal_bytes,
        dependency_cut,
        #[cfg(test)]
        identity_work: identity_checks.work,
    })
}

#[cfg(test)]
#[path = "journal_checkpoint_replay_tests.rs"]
mod tests;
