// Native records retain their own bounded persistence liability independently
// of capture/material/generation reservations and the automatic archive margin.
const USAGE_HEADROOM_BYTES: u64 = 4 * 1024;
const TERMINAL_HEADROOM_BYTES: u64 = super::MAX_JOURNAL_LINE_BYTES as u64 + 128 * 1024;

impl NativeJournal {
    pub(super) fn required_headroom_bytes(&self) -> Result<u64, Error> {
        Ok(self.pending_headroom_bytes)
    }
}

fn record_headroom(record: &NativeRunRecord) -> u64 {
    match record.state {
        NativeReservationState::Reserved => TERMINAL_HEADROOM_BYTES,
        NativeReservationState::Dispatching => TERMINAL_HEADROOM_BYTES - 32 * 1024,
        NativeReservationState::Running | NativeReservationState::Indeterminate => {
            TERMINAL_HEADROOM_BYTES - 64 * 1024
        }
        NativeReservationState::Cancelling => TERMINAL_HEADROOM_BYTES - 96 * 1024,
        NativeReservationState::Released => {
            if record.observation.as_ref().is_some_and(|observation| {
                observation.terminal_observed && observation.observed_output_tokens.is_none()
            }) {
                // Terminal execution is released; the first actual usage
                // observation still owns a bounded write. None never means zero.
                USAGE_HEADROOM_BYTES
            } else {
                0
            }
        }
    }
}

fn native_usage_refinement(previous: &NativeRunRecord, updated: &NativeRunRecord) -> Option<Event> {
    let before = previous.observation.as_ref()?;
    let after = updated.observation.as_ref()?;
    let tokens = after.observed_output_tokens?;
    if !before.terminal_observed
        || !after.terminal_observed
        || previous.revision.checked_add(1) != Some(updated.revision)
    {
        return None;
    }
    // Compare the entire modern record, including protected output, owner,
    // authority correlation, cancellation, reconciliation and retirement.
    let mut usage_only = previous.clone();
    usage_only.revision = updated.revision;
    usage_only.observation.as_mut()?.observed_output_tokens = Some(tokens);
    (usage_only == *updated).then(|| Event::RefineUsage {
        request_id: previous.request.request_id.clone(),
        expected_revision: previous.revision,
        observed_output_tokens: tokens,
    })
}

impl DurableInferenceControl {
    fn native_admission_wal_bytes(&self) -> Result<u64, Error> {
        // Keep the existing automatic archive trigger on active WAL pressure.
        // Per-native responsibility is checked separately on the staged event.
        let generation_reserved = self.generation.reserved_bytes()?;
        self.journal_bytes
            .checked_add(self.capture.pending_response_bytes())
            .and_then(|bytes| bytes.checked_add(self.material.pending_completion_bytes()))
            .and_then(|bytes| bytes.checked_add(self.neuron.pending_receipt_bytes()))
            .and_then(|bytes| bytes.checked_add(self.neuron_dispatch.pending_completion_bytes()))
            .and_then(|bytes| bytes.checked_add(self.features.pending_response_bytes()))
            .and_then(|bytes| bytes.checked_add(self.local_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(self.native_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(generation_reserved))
            .and_then(|bytes| bytes.checked_add(self.ordinary_reserved_bytes))
            .ok_or(Error::ArithmeticOverflow)
    }

    fn native_append_minimum(&self, encoded: &str, native_reserved: u64) -> Result<u64, Error> {
        let generation_reserved = self.generation.reserved_bytes()?;
        (encoded.len() as u64)
            .checked_add(self.capture.pending_response_bytes())
            .and_then(|bytes| bytes.checked_add(self.material.pending_completion_bytes()))
            .and_then(|bytes| bytes.checked_add(self.neuron.pending_receipt_bytes()))
            .and_then(|bytes| bytes.checked_add(self.neuron_dispatch.pending_completion_bytes()))
            .and_then(|bytes| bytes.checked_add(self.features.pending_response_bytes()))
            .and_then(|bytes| bytes.checked_add(self.local_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(self.native_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(generation_reserved))
            .and_then(|bytes| bytes.checked_add(self.ordinary_reserved_bytes))
            .and_then(|bytes| bytes.checked_add(native_reserved))
            .ok_or(Error::ArithmeticOverflow)
    }

    fn native_append_fits(&self, encoded: &str, native_reserved: u64) -> Result<bool, Error> {
        self.append_fits_with_liabilities(
            encoded,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
            native_reserved,
        )
    }

    pub(super) fn append_fits_with_liabilities(
        &self,
        encoded: &str,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        generation_reserved: u64,
        native_reserved: u64,
    ) -> Result<bool, Error> {
        self.append_fits_with_complete_liabilities(
            encoded,
            pending_response_bytes,
            pending_material_bytes,
            generation_reserved,
            native_reserved,
            self.ordinary_reserved_bytes,
            self.neuron.pending_receipt_bytes(),
            self.neuron_dispatch.pending_completion_bytes(),
            self.features.pending_response_bytes(),
            self.local_candidate.pending_commit_bytes(),
            self.native_candidate.pending_commit_bytes(),
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn append_fits_with_complete_liabilities(
        &self,
        encoded: &str,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        generation_reserved: u64,
        native_reserved: u64,
        ordinary_reserved: u64,
        pending_neuron_bytes: u64,
        pending_neuron_dispatch_bytes: u64,
        pending_feature_dispatch_bytes: u64,
        pending_local_candidate_bytes: u64,
        pending_native_candidate_bytes: u64,
    ) -> Result<bool, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if encoded.len() > super::MAX_JOURNAL_LINE_BYTES {
            return Ok(false);
        }
        let next_bytes = self
            .journal_bytes
            .checked_add(encoded.len() as u64)
            .ok_or(Error::ArithmeticOverflow)?;
        let other_required = next_bytes
            .checked_add(pending_response_bytes)
            .and_then(|bytes| bytes.checked_add(pending_material_bytes))
            .and_then(|bytes| bytes.checked_add(generation_reserved))
            .and_then(|bytes| bytes.checked_add(pending_neuron_bytes))
            .and_then(|bytes| bytes.checked_add(pending_neuron_dispatch_bytes))
            .and_then(|bytes| bytes.checked_add(pending_feature_dispatch_bytes))
            .and_then(|bytes| bytes.checked_add(pending_local_candidate_bytes))
            .and_then(|bytes| bytes.checked_add(pending_native_candidate_bytes))
            .ok_or(Error::ArithmeticOverflow)?;
        let required = other_required
            .checked_add(native_reserved)
            .and_then(|bytes| bytes.checked_add(ordinary_reserved))
            .ok_or(Error::ArithmeticOverflow)?;
        if required <= super::MAX_JOURNAL_BYTES {
            return Ok(true);
        }
        // Historical native and ordinary admission could omit liability. Every already
        // admitted family may still consume its own reservation: no component
        // may grow, and the exact append must fit in responsibility released by
        // this transition. A net decrease cannot finance a different family.
        let previous = [
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
            self.native.required_headroom_bytes()?,
            self.neuron.pending_receipt_bytes(),
            self.neuron_dispatch.pending_completion_bytes(),
            self.features.pending_response_bytes(),
            self.local_candidate.pending_commit_bytes(),
            self.native_candidate.pending_commit_bytes(),
            self.ordinary_reserved_bytes,
        ];
        let next = [
            pending_response_bytes,
            pending_material_bytes,
            generation_reserved,
            native_reserved,
            pending_neuron_bytes,
            pending_neuron_dispatch_bytes,
            pending_feature_dispatch_bytes,
            pending_local_candidate_bytes,
            pending_native_candidate_bytes,
            ordinary_reserved,
        ];
        let mut released = 0_u64;
        for (before, after) in previous.into_iter().zip(next) {
            let Some(reduction) = before.checked_sub(after) else {
                return Ok(false);
            };
            released = released
                .checked_add(reduction)
                .ok_or(Error::ArithmeticOverflow)?;
        }
        let current_required = self.required_append_bytes(self.journal_bytes, previous[2])?;
        Ok(current_required > super::MAX_JOURNAL_BYTES
            && released > 0
            && encoded.len() as u64 <= released
            && other_required <= super::MAX_JOURNAL_BYTES)
    }
}
