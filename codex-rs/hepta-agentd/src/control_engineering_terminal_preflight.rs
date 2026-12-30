//! Read-only admission checks for the existing protected terminal format.
//!
//! This is neither a reservation nor an acknowledgement. A matching identity is
//! allowed at capacity only after its known immutable fields also match. The
//! runtime still authenticates the current request and executes the product path;
//! append retains its full payload, capacity, write and sync checks.

use super::*;

pub(crate) struct IterationTerminalAdmissionV1 {
    pub envelope_id: StableId,
    pub envelope_digest: Digest32,
    pub freeze_digest: Digest32,
    pub proposal_id: StableId,
    pub candidate_generation: u64,
    pub kind: IterationPlasticityKindV1,
    pub disposition: IterationPlasticityTerminalDispositionV1,
    pub request_digest: Digest32,
    pub coverage_digest: Digest32,
}

impl IterationTerminalAdmissionV1 {
    fn validate(&self) -> Result<(), DurableIterationJournalErrorV1> {
        if self.envelope_digest.is_zero()
            || self.freeze_digest.is_zero()
            || self.candidate_generation == 0
            || self.request_digest.is_zero()
            || self.coverage_digest.is_zero()
            || self.envelope_id.as_str().is_empty()
            || self.envelope_id.as_str().len() > MAX_ID_BYTES
            || self.proposal_id.as_str().is_empty()
            || self.proposal_id.as_str().len() > MAX_ID_BYTES
        {
            return Err(DurableIterationJournalErrorV1::Corrupt);
        }
        match (self.kind, self.disposition) {
            (
                IterationPlasticityKindV1::Parameter,
                IterationPlasticityTerminalDispositionV1::ParameterCommitted
                | IterationPlasticityTerminalDispositionV1::ZeroEligibleSignals
                | IterationPlasticityTerminalDispositionV1::PolicyDisabledUpdates
                | IterationPlasticityTerminalDispositionV1::IncompleteCoverage,
            )
            | (
                IterationPlasticityKindV1::Topology,
                IterationPlasticityTerminalDispositionV1::TopologyCommitted,
            ) => Ok(()),
            _ => Err(DurableIterationJournalErrorV1::Corrupt),
        }
    }

    fn matches_known_fields(&self, existing: &IterationPlasticityTerminalReceiptV1) -> bool {
        self.envelope_id == existing.envelope_id
            && self.envelope_digest == existing.envelope_digest
            && self.freeze_digest == existing.freeze_digest
            && self.proposal_id == existing.proposal_id
            && self.candidate_generation == existing.candidate_generation
            && self.kind == existing.kind
            && self.disposition == existing.disposition
            && self.request_digest == existing.request_digest
            && self.coverage_digest == existing.coverage_digest
    }

    pub(crate) fn into_receipt(
        self,
        terminal_payload_digest: Digest32,
        observed_unix_seconds: u64,
    ) -> IterationPlasticityTerminalReceiptV1 {
        IterationPlasticityTerminalReceiptV1 {
            sequence: 0,
            envelope_id: self.envelope_id,
            envelope_digest: self.envelope_digest,
            freeze_digest: self.freeze_digest,
            proposal_id: self.proposal_id,
            candidate_generation: self.candidate_generation,
            kind: self.kind,
            disposition: self.disposition,
            request_digest: self.request_digest,
            terminal_payload_digest,
            coverage_digest: self.coverage_digest,
            observed_unix_seconds,
            predecessor_frame_digest: Digest32::ZERO,
            frame_digest: Digest32::ZERO,
        }
    }

    fn encoded_frame_length(&self) -> Result<u64, DurableIterationJournalErrorV1> {
        // encode_body: sequence + predecessor + identity, two length-prefixed
        // IDs, five digests, generation, kind/disposition and observation time.
        // No content-dependent or variable-width field is omitted here.
        let fixed_body = 8 + 32 + 32 + 4 + 32 + 32 + 4 + 8 + 1 + 1 + 3 * 32 + 8;
        let body_length = self
            .envelope_id
            .as_str()
            .len()
            .checked_add(self.proposal_id.as_str().len())
            .and_then(|value| value.checked_add(fixed_body))
            .ok_or(DurableIterationJournalErrorV1::Capacity)?;
        if body_length > MAX_FRAME_BODY_BYTES {
            return Err(DurableIterationJournalErrorV1::Capacity);
        }
        let total = body_length
            .checked_add(FRAME_PREFIX_BYTES)
            .and_then(|value| value.checked_add(FRAME_FOOTER_BYTES))
            .ok_or(DurableIterationJournalErrorV1::Capacity)?;
        u64::try_from(total).map_err(|_| DurableIterationJournalErrorV1::Capacity)
    }
}

impl DurableIterationTerminalJournalV1 {
    /// Observe bytes through the same locked file, preserving its cursor even
    /// when reading fails. This never unlocks or opens a second file handle.
    #[cfg(test)]
    pub(crate) fn test_bytes_preserving_cursor(&mut self) -> std::io::Result<Vec<u8>> {
        let original_position = self.file.stream_position()?;
        let mut bytes = Vec::new();
        let read_result = (|| {
            self.file.seek(SeekFrom::Start(0))?;
            self.file.read_to_end(&mut bytes)
        })();
        let restore_result = self.file.seek(SeekFrom::Start(original_position));
        read_result?;
        restore_result?;
        Ok(bytes)
    }

    pub(crate) fn check_admission(
        &self,
        admission: &IterationTerminalAdmissionV1,
    ) -> Result<(), DurableIterationJournalErrorV1> {
        self.check_admission_with_file_capacity(admission, MAX_FILE_BYTES)
    }

    fn check_admission_with_file_capacity(
        &self,
        admission: &IterationTerminalAdmissionV1,
        maximum_file_bytes: u64,
    ) -> Result<(), DurableIterationJournalErrorV1> {
        if self.poisoned {
            return Err(DurableIterationJournalErrorV1::Poisoned);
        }
        admission.validate()?;
        let identity = terminal_identity_fields(
            admission.envelope_digest,
            &admission.proposal_id,
            admission.candidate_generation,
            admission.kind,
        )?;
        if let Some(existing) = self.by_identity.get(&identity) {
            return if admission.matches_known_fields(existing) {
                Ok(())
            } else {
                Err(DurableIterationJournalErrorV1::Conflict)
            };
        }
        if self.by_identity.len() >= self.maximum_records {
            return Err(DurableIterationJournalErrorV1::Capacity);
        }
        let next_length = self
            .file
            .metadata()?
            .len()
            .checked_add(admission.encoded_frame_length()?)
            .ok_or(DurableIterationJournalErrorV1::Capacity)?;
        if next_length > maximum_file_bytes.min(MAX_FILE_BYTES) {
            return Err(DurableIterationJournalErrorV1::Capacity);
        }
        Ok(())
    }
}

pub(super) fn terminal_identity_fields(
    envelope_digest: Digest32,
    proposal_id: &StableId,
    candidate_generation: u64,
    kind: IterationPlasticityKindV1,
) -> Result<Digest32, DurableIterationJournalErrorV1> {
    let mut bytes = b"hepta.control-engineering.iteration-terminal-identity.v1\0".to_vec();
    bytes.extend_from_slice(envelope_digest.as_array());
    push_id(&mut bytes, proposal_id)?;
    bytes.extend_from_slice(&candidate_generation.to_be_bytes());
    bytes.push(kind_tag(kind));
    Ok(Digest32::of_bytes(&bytes))
}

#[cfg(test)]
#[path = "control_engineering_terminal_preflight_tests.rs"]
mod tests;
