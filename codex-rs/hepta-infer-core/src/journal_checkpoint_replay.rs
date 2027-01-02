//! Bounded journal routing, including explicit native archive references.
//! Native references validate their bounded private checkpoint descriptors.
//! Replay never locks or reopens the live journal, releases an owner's lock,
//! or installs a replay incarnation into that owner.
use super::*;

pub(super) struct DependencyCut {
    pub(super) suffix_offset: u64,
    pub(super) prefix: Vec<u8>,
}

pub(super) struct ReplayState {
    pub(super) records: BTreeMap<String, RequestRecord>,
    pub(super) native: native::NativeJournal,
    pub(super) retrieval_selectors: retrieval_selector::NativeRetrievalSelectorJournal,
    pub(super) native_retrieval: retrieval::NativeRetrievalJournal,
    pub(super) capture: capture::NativeCaptureJournal,
    pub(super) material: material::NativeTurnMaterialJournal,
    pub(super) neuron: neuron::NeuronJournal,
    pub(super) features: feature::NeuronFeatureJournal,
    pub(super) generation: generation::GenerationJournal,
    pub(super) local_candidate: local_candidate::LocalCandidateJournalV1,
    pub(super) native_candidate: native_candidate::NativeCandidateJournalV1,
    pub(super) journal_bytes: u64,
    pub(super) dependency_cut: Option<DependencyCut>,
    #[cfg(test)]
    identity_work: usize,
}

#[derive(Clone, Copy)]
enum ReplayFamily {
    Legacy,
    Native,
    Neuron,
    Generation,
}

#[derive(Default)]
struct ReplayConflictIndex {
    // Accepted legacy records retain their reservation even after cancellation
    // or settlement. This index is monotone and bounded by the record capacity.
    legacy_reservations: std::collections::BTreeSet<String>,
    #[cfg(test)]
    identity_work: usize,
}

impl ReplayConflictIndex {
    fn count_work(&mut self) {
        #[cfg(test)]
        {
            self.identity_work += 1;
        }
    }

    fn contains<T>(&mut self, records: &BTreeMap<String, T>, id: &str) -> bool {
        self.count_work();
        records.contains_key(id)
    }

    fn check(
        &mut self,
        family: ReplayFamily,
        id: &str,
        records: &BTreeMap<String, RequestRecord>,
        native: &native::NativeJournal,
        neuron: &neuron::NeuronJournal,
        generation: &generation::GenerationJournal,
    ) -> Result<(), Error> {
        // Earlier accepted frames were already disjoint. Each of these four
        // families changes only this ID; Capture and Material change neither
        // primary identities nor reservations and use their existing validators.
        let collision = match family {
            ReplayFamily::Legacy => {
                self.contains(&native.records, id)
                    || self.contains(&neuron.records, id)
                    || self.contains(&generation.records, id)
            }
            ReplayFamily::Native => {
                self.contains(records, id)
                    || self.contains(&neuron.records, id)
                    || self.contains(&generation.records, id)
            }
            ReplayFamily::Neuron => {
                self.contains(records, id)
                    || self.contains(&native.records, id)
                    || self.contains(&generation.records, id)
            }
            ReplayFamily::Generation => {
                self.contains(records, id)
                    || self.contains(&native.records, id)
                    || self.contains(&neuron.records, id)
            }
        };
        if collision {
            return Err(Error::CapacityExceeded);
        }
        let reservation_collision = match family {
            ReplayFamily::Legacy => {
                self.count_work();
                let record = records.get(id).ok_or(Error::RequestNotFound)?;
                if let Some(reservation) = &record.reservation {
                    if self.contains(&neuron.reservation_owners, &reservation.reservation_id) {
                        true
                    } else {
                        self.count_work();
                        self.legacy_reservations
                            .insert(reservation.reservation_id.clone());
                        false
                    }
                } else {
                    false
                }
            }
            ReplayFamily::Neuron => {
                self.count_work();
                let record = neuron.records.get(id).ok_or(Error::RequestNotFound)?;
                self.count_work();
                self.legacy_reservations
                    .contains(&record.binding().context().reservation_id)
            }
            ReplayFamily::Native | ReplayFamily::Generation => false,
        };
        if reservation_collision {
            return Err(Error::CorruptJournal(
                "Neuron reservation overlaps legacy history",
            ));
        }
        Ok(())
    }
}

pub(super) fn read(
    input: impl Read,
    capacity: usize,
    capture_dependency_cut: bool,
) -> Result<ReplayState, Error> {
    let mut records = BTreeMap::new();
    let mut native = native::NativeJournal::default();
    let mut retrieval_selectors = retrieval_selector::NativeRetrievalSelectorJournal::default();
    let mut native_retrieval = retrieval::NativeRetrievalJournal::default();
    let mut capture = capture::NativeCaptureJournal::default();
    let mut material = material::NativeTurnMaterialJournal::default();
    let mut neuron = neuron::NeuronJournal::default();
    let mut features = feature::NeuronFeatureJournal::default();
    let mut generation = generation::GenerationJournal::default();
    let mut local_candidate = local_candidate::LocalCandidateJournalV1::default();
    let mut native_candidate = native_candidate::NativeCandidateJournalV1::default();
    let mut reader = BufReader::new(input);
    let mut journal_bytes = 0_u64;
    let mut line = Vec::new();
    let mut frame = checkpoint_frame::CheckpointFrame::default();
    let mut dependency_cut = None;
    let mut conflicts = ReplayConflictIndex::default();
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
        if frame.observe(line, capacity)? {
            continue;
        }
        if capture_dependency_cut
            && dependency_cut.is_none()
            && (line.starts_with(retrieval::JOURNAL_PREFIX)
                || line.starts_with(retrieval::EXCHANGE_JOURNAL_PREFIX)
                || line.starts_with(retrieval::DELIVERY_JOURNAL_PREFIX)
                || line.starts_with(retrieval_selector::JOURNAL_PREFIX)
                || line.starts_with(capture::JOURNAL_PREFIX)
                || line.starts_with(material::JOURNAL_PREFIX)
                || line.starts_with(neuron::JOURNAL_PREFIX)
                || line.starts_with(local_candidate::JOURNAL_PREFIX)
                || line.starts_with(native_candidate::JOURNAL_PREFIX))
        {
            let prefix = maintenance::checkpoint_state_image(
                &records,
                &native,
                &generation,
                &local_candidate,
            )?;
            dependency_cut = Some(DependencyCut {
                suffix_offset: journal_bytes - count as u64,
                prefix,
            });
        }
        let changed = if let Some(json) = line.strip_prefix(native::CHECKPOINT_PREFIX) {
            Some((ReplayFamily::Native, native.replay_checkpoint(json)?))
        } else if let Some(json) = line.strip_prefix(native::LEGACY_CHECKPOINT_PREFIX) {
            Some((ReplayFamily::Native, native.replay_legacy_checkpoint(json)?))
        } else if let Some(json) = line.strip_prefix(local_candidate::SOURCE_CHECKPOINT_PREFIX) {
            Some((
                ReplayFamily::Legacy,
                local_candidate.replay_source_checkpoint(&mut records, json)?,
            ))
        } else if let Some(json) = line.strip_prefix(LEGACY_CHECKPOINT_PREFIX) {
            Some((
                ReplayFamily::Legacy,
                maintenance::replay_legacy_checkpoint(&mut records, json)?,
            ))
        } else if let Some(json) = line.strip_prefix(generation::CHECKPOINT_PREFIX) {
            Some((
                ReplayFamily::Generation,
                generation.replay_checkpoint(json)?,
            ))
        } else if let Some(json) = line.strip_prefix(native::JOURNAL_PREFIX) {
            match native.replay(json, &native_retrieval.records)? {
                Some(id) => Some((ReplayFamily::Native, id)),
                None => {
                    // A native archive reference installs a bounded set, so
                    // check every installed identity against the other families.
                    for id in native.records.keys() {
                        conflicts.check(
                            ReplayFamily::Native,
                            id,
                            &records,
                            &native,
                            &neuron,
                            &generation,
                        )?;
                    }
                    // Its external checkpoint and subsequent event suffix are
                    // inseparable provenance. Generic maintenance preserves the
                    // whole suffix, just as it does Capture/Material cuts.
                    if capture_dependency_cut && dependency_cut.is_none() {
                        let prefix = maintenance::checkpoint_state_image(
                            &records,
                            &native::NativeJournal::default(),
                            &generation,
                            &local_candidate,
                        )?;
                        dependency_cut = Some(DependencyCut {
                            suffix_offset: journal_bytes - count as u64,
                            prefix,
                        });
                    }
                    None
                }
            }
        } else if let Some(json) = line.strip_prefix(retrieval_selector::JOURNAL_PREFIX) {
            retrieval_selectors.replay(json, &native.records, &native_retrieval.records)?;
            None
        } else if let Some(json) = line.strip_prefix(retrieval::JOURNAL_PREFIX) {
            Some((
                ReplayFamily::Native,
                native_retrieval.replay(json, &mut native)?,
            ))
        } else if let Some(json) = line.strip_prefix(retrieval::EXCHANGE_JOURNAL_PREFIX) {
            native_retrieval.replay_exchange(json)?;
            None
        } else if let Some(json) = line.strip_prefix(retrieval::DELIVERY_JOURNAL_PREFIX) {
            native_retrieval.replay_delivery(json, &mut native)?;
            None
        } else if let Some(json) = line.strip_prefix(capture::JOURNAL_PREFIX) {
            capture.replay(json, &native.records)?;
            None
        } else if let Some(json) = line.strip_prefix(material::JOURNAL_PREFIX) {
            material.replay(json, &native.records)?;
            None
        } else if let Some(json) = line.strip_prefix(neuron::JOURNAL_PREFIX) {
            let maximum = feature::request_event_limit(json)?
                .map_or(neuron::MAX_FRAME_BYTES, |bytes| bytes as u64);
            if count as u64 > maximum {
                return Err(Error::CapacityExceeded);
            }
            if feature::is_legacy_event(json)? {
                features.replay(json, &records)?;
                None
            } else {
                Some((ReplayFamily::Neuron, neuron.replay(json)?))
            }
        } else if let Some(json) = line.strip_prefix(native_candidate::JOURNAL_PREFIX) {
            native_candidate.replay(json, &native.records)?;
            None
        } else if let Some(json) = line.strip_prefix(local_candidate::JOURNAL_PREFIX) {
            local_candidate.replay(json, &records)?;
            None
        } else if let Some(json) = line.strip_prefix(generation::JOURNAL_PREFIX) {
            Some((ReplayFamily::Generation, generation.replay(json)?))
        } else {
            let event = decode_event(line)?;
            let request_id = event.request_id().to_string();
            if let Event::Settle { observation, .. } = &event {
                features.validate_settlement(&request_id, observation)?;
            }
            apply_event(&mut records, &event, /*replay*/ true)?;
            local_candidate.observe_source(&event);
            Some((ReplayFamily::Legacy, request_id))
        };
        native_retrieval.validate_native_cut(&native.records)?;
        if records.len() + native.records.len() + neuron.records.len() + generation.records.len()
            > capacity
            || capture.records.len() > capacity
            || native_retrieval.records.len() > capacity
            || material.records.len() > capacity
            || local_candidate.records.len() > capacity
            || native_candidate.records.len() > capacity
        {
            return Err(Error::CapacityExceeded);
        }
        if let Some((family, request_id)) = changed {
            conflicts.check(family, &request_id, &records, &native, &neuron, &generation)?;
        }
        if !native_retrieval.records.is_empty()
            || !features.is_empty()
            || !generation.records.is_empty()
            || !local_candidate.records.is_empty()
            || !native_candidate.records.is_empty()
        {
            let committed_and_reserved = budget_io::combined_bytes(
                journal_bytes,
                capture
                    .pending_response_bytes()
                    .checked_add(features.pending_response_bytes())
                    .and_then(|bytes| bytes.checked_add(native_retrieval.pending_response_bytes()))
                    .ok_or(Error::ArithmeticOverflow)?,
                material
                    .pending_completion_bytes()
                    .checked_add(local_candidate.pending_commit_bytes())
                    .and_then(|bytes| bytes.checked_add(native_candidate.pending_commit_bytes()))
                    .ok_or(Error::ArithmeticOverflow)?,
                neuron.pending_completion_bytes(),
                generation.reserved_bytes()?,
            )?;
            if committed_and_reserved > MAX_JOURNAL_BYTES {
                return Err(Error::CapacityExceeded);
            }
        }
    }
    let other_reserved = budget_io::combined_bytes(
        material.pending_completion_bytes(),
        local_candidate.pending_commit_bytes(),
        native_candidate.pending_commit_bytes(),
        neuron.pending_completion_bytes(),
        generation.reserved_bytes()?,
    )?;
    journal_budget::Budget {
        journal_bytes,
        encoded_bytes: 0,
        capture_reserved_bytes: capture
            .pending_response_bytes()
            .checked_add(features.pending_response_bytes())
            .and_then(|bytes| bytes.checked_add(native_retrieval.pending_response_bytes()))
            .ok_or(Error::ArithmeticOverflow)?,
        neuron_reserved_bytes: other_reserved,
        new_response_reserved_bytes: 0,
        dispatch_output_headroom_bytes: 0,
        maximum_line_bytes: u64::MAX,
        maximum_journal_bytes: MAX_JOURNAL_BYTES,
    }
    .validate()?;
    frame.finish()?;
    Ok(ReplayState {
        records,
        native,
        retrieval_selectors,
        native_retrieval,
        capture,
        material,
        neuron,
        features,
        generation,
        local_candidate,
        native_candidate,
        journal_bytes,
        dependency_cut,
        #[cfg(test)]
        identity_work: conflicts.identity_work,
    })
}

#[cfg(test)]
#[path = "journal_checkpoint_replay_tests.rs"]
mod tests;

/// Compatibility entry for the original map-overlap cases. Production replay
/// checks each changed identity through this same counted membership predicate.
#[cfg(test)]
pub(super) fn request_ids_overlap_for_test<L, R>(
    left: &BTreeMap<String, L>,
    right: &BTreeMap<String, R>,
) -> bool {
    let mut index = ReplayConflictIndex::default();
    if left.len() <= right.len() {
        left.keys().any(|id| index.contains(right, id))
    } else {
        right.keys().any(|id| index.contains(left, id))
    }
}
