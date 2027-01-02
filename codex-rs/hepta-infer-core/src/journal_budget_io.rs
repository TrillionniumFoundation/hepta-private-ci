//! Shared append accounting for the journal's existing owner and file.

use std::fs::File;
use std::io;
use std::io::Write;
use std::sync::atomic::Ordering;
use std::time::Instant;

use super::Digest32;
use super::PhaseMetricEventV1;
use super::PhaseMetricKindV1;

use super::DurableInferenceControl;
use super::Error;
use super::MAX_JOURNAL_LINE_BYTES;

/// Persist the same owner's bytes with the existing feature-selected IO path.
pub(super) fn persist(file: &mut File, bytes: &[u8]) -> io::Result<()> {
    #[cfg(feature = "hia-native")]
    let written = codex_utils_hia_native::fd_transfer::write_all(file, bytes);
    #[cfg(not(feature = "hia-native"))]
    let written = file.write_all(bytes);
    written
        .and_then(|()| file.flush())
        .and_then(|()| sync_all(file))
}

pub(super) fn sync_all(file: &File) -> io::Result<()> {
    #[cfg(feature = "hia-native")]
    {
        codex_utils_hia_native::fd_sync::sync_all(file)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        file.sync_all()
    }
}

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
            pending_response_bytes
                .checked_add(self.features.pending_response_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_retrieval.pending_response_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            pending_material_bytes
                .checked_add(self.local_candidate.pending_commit_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_candidate.pending_commit_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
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
        let other_reserved = pending_material_bytes
            .checked_add(pending_neuron_bytes)
            .and_then(|bytes| bytes.checked_add(pending_generation_bytes))
            .ok_or(Error::ArithmeticOverflow)?;
        super::journal_budget::Budget {
            journal_bytes: self.journal_bytes,
            encoded_bytes: encoded.len() as u64,
            capture_reserved_bytes: pending_response_bytes,
            neuron_reserved_bytes: other_reserved,
            new_response_reserved_bytes: 0,
            dispatch_output_headroom_bytes: 0,
            maximum_line_bytes: MAX_JOURNAL_LINE_BYTES as u64,
            maximum_journal_bytes: super::MAX_JOURNAL_BYTES,
        }
        .validate()?;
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
        self.append_with_combined_responses(
            encoded,
            headroom_after,
            pending_response_bytes
                .checked_add(self.features.pending_response_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_retrieval.pending_response_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            pending_material_bytes
                .checked_add(self.local_candidate.pending_commit_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_candidate.pending_commit_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            pending_neuron_bytes,
            pending_generation_bytes,
        )
    }

    pub(super) fn append_with_legacy_feature_budget(
        &mut self,
        encoded: &str,
        pending_feature_bytes: u64,
    ) -> Result<(), Error> {
        self.append_with_combined_responses(
            encoded,
            self.reserved_headroom_bytes,
            self.capture
                .pending_response_bytes()
                .checked_add(pending_feature_bytes)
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

    pub(super) fn append_with_local_candidate_reserve(
        &mut self,
        encoded: &str,
        pending_local_candidate_bytes: u64,
    ) -> Result<(), Error> {
        // Combine each family once; the common append still owns poison,
        // retained terminal headroom, physical flush/sync and WAL metrics.
        self.append_with_combined_responses(
            encoded,
            self.reserved_headroom_bytes,
            self.capture
                .pending_response_bytes()
                .checked_add(self.features.pending_response_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_retrieval.pending_response_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            self.material
                .pending_completion_bytes()
                .checked_add(pending_local_candidate_bytes)
                .and_then(|bytes| bytes.checked_add(self.native_candidate.pending_commit_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            self.neuron.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
        )
    }

    pub(super) fn append_with_native_candidate_reserve(
        &mut self,
        encoded: &str,
        pending_native_candidate_bytes: u64,
    ) -> Result<(), Error> {
        self.append_with_combined_responses(
            encoded,
            self.reserved_headroom_bytes,
            self.capture
                .pending_response_bytes()
                .checked_add(self.features.pending_response_bytes())
                .and_then(|bytes| bytes.checked_add(self.native_retrieval.pending_response_bytes()))
                .ok_or(Error::ArithmeticOverflow)?,
            self.material
                .pending_completion_bytes()
                .checked_add(self.local_candidate.pending_commit_bytes())
                .and_then(|bytes| bytes.checked_add(pending_native_candidate_bytes))
                .ok_or(Error::ArithmeticOverflow)?,
            self.neuron.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
        )
    }

    pub(super) fn append_with_retrieval_budget(
        &mut self,
        encoded: &str,
        headroom_after: u64,
        pending_retrieval_bytes: u64,
    ) -> Result<(), Error> {
        // Replace only this family's staged reserve. Every other retained
        // liability and the original poison/flush/sync path remain unchanged.
        self.append_with_combined_responses(
            encoded,
            headroom_after,
            self.capture
                .pending_response_bytes()
                .checked_add(self.features.pending_response_bytes())
                .and_then(|bytes| bytes.checked_add(pending_retrieval_bytes))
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

    fn append_with_combined_responses(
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
        let started = Instant::now();
        // Unwinding from observational callbacks after an append must not
        // leave a live writer whose in-memory history missed durable bytes.
        self.poisoned = true;
        let persisted = persist(&mut self.file, encoded.as_bytes());
        // WAL telemetry is observational only. An Evidence outage never masks a
        // successfully fsynced event or makes the control owner retry its effect.
        if let Some(sink) = &self.metrics
            && sink
                .record(PhaseMetricEventV1 {
                    scope_digest: Digest32::of_bytes(self.path.to_string_lossy().as_bytes()),
                    operation_digest: Digest32::of_bytes(encoded.as_bytes()),
                    phase: PhaseMetricKindV1::Wal,
                    latency_micros: u64::try_from(started.elapsed().as_micros())
                        .unwrap_or(u64::MAX),
                    succeeded: persisted.is_ok(),
                })
                .is_err()
        {
            self.failed_metrics.fetch_add(1, Ordering::Release);
        }
        if let Err(error) = persisted {
            self.poisoned = true;
            return Err(error.into());
        }
        self.journal_bytes = next_bytes;
        self.poisoned = false;
        Ok(())
    }
}
