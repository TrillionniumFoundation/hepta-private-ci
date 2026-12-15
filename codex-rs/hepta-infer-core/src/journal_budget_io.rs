//! Shared append accounting for the journal's existing owner and file.

use std::io::Write;

use super::DurableInferenceControl;
use super::Error;
use super::MAX_JOURNAL_LINE_BYTES;

pub(super) fn combined_bytes(
    journal_bytes: u64,
    pending_response_bytes: u64,
    pending_material_bytes: u64,
    pending_neuron_bytes: u64,
    pending_generation_bytes: u64,
) -> Result<u64, Error> {
    journal_bytes
        .checked_add(pending_response_bytes)
        .and_then(|bytes| bytes.checked_add(pending_material_bytes))
        .and_then(|bytes| bytes.checked_add(pending_neuron_bytes))
        .and_then(|bytes| bytes.checked_add(pending_generation_bytes))
        .ok_or(Error::ArithmeticOverflow)
}

impl DurableInferenceControl {
    pub(super) fn append(&mut self, encoded: &str) -> Result<(), Error> {
        self.append_with_optional_budgets(
            encoded,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
        )
    }

    pub(super) fn append_with_optional_budgets(
        &mut self,
        encoded: &str,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
    ) -> Result<(), Error> {
        self.append_with_all_optional_budgets(
            encoded,
            pending_response_bytes,
            pending_material_bytes,
            self.neuron.pending_completion_bytes(),
        )
    }

    pub(super) fn append_with_all_optional_budgets(
        &mut self,
        encoded: &str,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        pending_neuron_bytes: u64,
    ) -> Result<(), Error> {
        self.append_with_family_budgets(
            encoded,
            pending_response_bytes,
            pending_material_bytes,
            pending_neuron_bytes,
            self.generation.reserved_bytes()?,
        )
    }

    pub(super) fn ensure_append_capacity(
        &self,
        encoded: &str,
        pending_generation_bytes: u64,
    ) -> Result<u64, Error> {
        self.check_family_capacity(
            encoded,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.neuron.pending_completion_bytes(),
            pending_generation_bytes,
        )
    }

    pub(super) fn append_with_generation_reserve(
        &mut self,
        encoded: &str,
        pending_generation_bytes: u64,
    ) -> Result<(), Error> {
        self.append_with_family_budgets(
            encoded,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.neuron.pending_completion_bytes(),
            pending_generation_bytes,
        )
    }

    fn check_family_capacity(
        &self,
        encoded: &str,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        pending_neuron_bytes: u64,
        pending_generation_bytes: u64,
    ) -> Result<u64, Error> {
        self.check_capacity_with_headroom(
            encoded,
            self.reserved_headroom_bytes,
            pending_response_bytes,
            pending_material_bytes,
            pending_neuron_bytes,
            pending_generation_bytes,
        )
    }

    fn check_capacity_with_headroom(
        &self,
        encoded: &str,
        headroom_after: u64,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        pending_neuron_bytes: u64,
        pending_generation_bytes: u64,
    ) -> Result<u64, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        let next_bytes = self
            .journal_bytes
            .checked_add(encoded.len() as u64)
            .ok_or(Error::ArithmeticOverflow)?;
        let required_bytes = combined_bytes(
            next_bytes,
            pending_response_bytes,
            pending_material_bytes,
            pending_neuron_bytes,
            pending_generation_bytes,
        )?;
        if encoded.len() > MAX_JOURNAL_LINE_BYTES
            || !self.append_fits_with_families(
                required_bytes,
                headroom_after,
                pending_response_bytes,
                pending_material_bytes,
                pending_neuron_bytes,
                pending_generation_bytes,
            )?
        {
            return Err(Error::CapacityExceeded);
        }
        Ok(next_bytes)
    }

    fn append_with_family_budgets(
        &mut self,
        encoded: &str,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        pending_neuron_bytes: u64,
        pending_generation_bytes: u64,
    ) -> Result<(), Error> {
        self.append_with_headroom_and_families(
            encoded,
            self.reserved_headroom_bytes,
            pending_response_bytes,
            pending_material_bytes,
            pending_neuron_bytes,
            pending_generation_bytes,
        )
    }

    pub(super) fn append_preserving_headroom(
        &mut self,
        encoded: &str,
        headroom_after: u64,
    ) -> Result<(), Error> {
        self.append_with_headroom_and_families(
            encoded,
            headroom_after,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.neuron.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
        )
    }

    fn append_with_headroom_and_families(
        &mut self,
        encoded: &str,
        headroom_after: u64,
        pending_response_bytes: u64,
        pending_material_bytes: u64,
        pending_neuron_bytes: u64,
        pending_generation_bytes: u64,
    ) -> Result<(), Error> {
        let next_bytes = self.check_capacity_with_headroom(
            encoded,
            headroom_after,
            pending_response_bytes,
            pending_material_bytes,
            pending_neuron_bytes,
            pending_generation_bytes,
        )?;
        let persisted = self
            .file
            .write_all(encoded.as_bytes())
            .and_then(|()| self.file.flush())
            .and_then(|()| self.file.sync_all());
        if let Err(error) = persisted {
            // A partial write or failed sync has an unknown durable outcome.
            // Keep this owner fenced until explicit inspection and reopen.
            self.poisoned = true;
            return Err(error.into());
        }
        self.journal_bytes = next_bytes;
        Ok(())
    }
}
