//! Pure bounded journal routing. It never opens a path, obtains a file lock,
//! releases a live owner's lock, or installs a replay incarnation into an owner.
use super::*;

pub(super) struct DependencyCut {
    pub(super) suffix_offset: u64,
    pub(super) prefix: Vec<u8>,
}

pub(super) struct ReplayState {
    pub(super) records: BTreeMap<String, RequestRecord>,
    pub(super) native: native::NativeJournal,
    pub(super) capture: capture::NativeCaptureJournal,
    pub(super) material: material::NativeTurnMaterialJournal,
    pub(super) neuron: neuron::NeuronJournal,
    pub(super) generation: generation::GenerationJournal,
    pub(super) journal_bytes: u64,
    pub(super) dependency_cut: Option<DependencyCut>,
}

pub(super) fn read(
    input: impl Read,
    capacity: usize,
    capture_dependency_cut: bool,
) -> Result<ReplayState, Error> {
    let mut records = BTreeMap::new();
    let mut native = native::NativeJournal::default();
    let mut capture = capture::NativeCaptureJournal::default();
    let mut material = material::NativeTurnMaterialJournal::default();
    let mut neuron = neuron::NeuronJournal::default();
    let mut generation = generation::GenerationJournal::default();
    let mut reader = BufReader::new(input);
    let mut journal_bytes = 0_u64;
    let mut line = Vec::new();
    let mut frame = checkpoint_frame::CheckpointFrame::default();
    let mut dependency_cut = None;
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
            && (line.starts_with(capture::JOURNAL_PREFIX)
                || line.starts_with(material::JOURNAL_PREFIX)
                || line.starts_with(neuron::JOURNAL_PREFIX))
        {
            let prefix = maintenance::checkpoint_state_image(&records, &native, &generation)?;
            dependency_cut = Some(DependencyCut {
                suffix_offset: journal_bytes - count as u64,
                prefix,
            });
        }
        if let Some(json) = line.strip_prefix(native::CHECKPOINT_PREFIX) {
            native.replay_checkpoint(json)?;
        } else if let Some(json) = line.strip_prefix(native::LEGACY_CHECKPOINT_PREFIX) {
            native.replay_legacy_checkpoint(json)?;
        } else if let Some(json) = line.strip_prefix(LEGACY_CHECKPOINT_PREFIX) {
            maintenance::replay_legacy_checkpoint(&mut records, json)?;
        } else if let Some(json) = line.strip_prefix(generation::CHECKPOINT_PREFIX) {
            generation.replay_checkpoint(json)?;
        } else if let Some(json) = line.strip_prefix(native::JOURNAL_PREFIX) {
            native.replay(json)?;
        } else if let Some(json) = line.strip_prefix(capture::JOURNAL_PREFIX) {
            capture.replay(json, &native.records)?;
        } else if let Some(json) = line.strip_prefix(material::JOURNAL_PREFIX) {
            material.replay(json, &native.records)?;
        } else if let Some(json) = line.strip_prefix(neuron::JOURNAL_PREFIX) {
            if count as u64 > neuron::MAX_FRAME_BYTES {
                return Err(Error::CapacityExceeded);
            }
            neuron.replay(json)?;
        } else if let Some(json) = line.strip_prefix(generation::JOURNAL_PREFIX) {
            generation.replay(json)?;
        } else {
            apply_event(&mut records, &decode_event(line)?, /*replay*/ true)?;
        }
        if records.len() + native.records.len() + neuron.records.len() + generation.records.len()
            > capacity
            || capture.records.len() > capacity
            || material.records.len() > capacity
            || records.keys().any(|id| native.records.contains_key(id))
            || neuron
                .records
                .keys()
                .any(|id| records.contains_key(id) || native.records.contains_key(id))
            || generation.records.keys().any(|id| {
                records.contains_key(id)
                    || native.records.contains_key(id)
                    || neuron.records.contains_key(id)
            })
        {
            return Err(Error::CapacityExceeded);
        }
        if records.values().any(|record| {
            record.reservation.as_ref().is_some_and(|reservation| {
                neuron
                    .reservation_owners
                    .contains_key(&reservation.reservation_id)
            })
        }) {
            return Err(Error::CorruptJournal(
                "Neuron reservation overlaps legacy history",
            ));
        }
        if !generation.records.is_empty() {
            let committed_and_reserved = budget_io::combined_bytes(
                journal_bytes,
                capture.pending_response_bytes(),
                material.pending_completion_bytes(),
                neuron.pending_completion_bytes(),
                generation.reserved_bytes()?,
            )?;
            if committed_and_reserved > MAX_JOURNAL_BYTES {
                return Err(Error::CapacityExceeded);
            }
        }
    }
    if !neuron.records.is_empty() || !generation.records.is_empty() {
        let committed_and_reserved = budget_io::combined_bytes(
            journal_bytes,
            capture.pending_response_bytes(),
            material.pending_completion_bytes(),
            neuron.pending_completion_bytes(),
            generation.reserved_bytes()?,
        )?;
        if committed_and_reserved > MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
    }
    frame.finish()?;
    Ok(ReplayState {
        records,
        native,
        capture,
        material,
        neuron,
        generation,
        journal_bytes,
        dependency_cut,
    })
}
