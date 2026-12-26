//! Reclaim only a verified prefix before the first dependent journal record.
//! Keep the complete suffix byte-exact, including later native refinements.
use super::*;

impl DurableInferenceControl {
    pub(super) fn compact_dependent_journal(&mut self) -> Result<JournalCompactionReceipt, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if !self.owns_path {
            return Err(Error::InvalidIdentity(
                "descriptor-only journal has no compaction path",
            ));
        }
        let before_bytes = self.journal_bytes;
        let result = self.compact_dependent_journal_inner();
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

    fn compact_dependent_journal_inner(&mut self) -> Result<(), Error> {
        let original = self.generation_maintenance_bytes()?;
        let mut replayed = match checkpoint_replay::read(
            std::io::Cursor::new(original.as_slice()),
            self.capacity,
            /*capture_dependency_cut*/ true,
        ) {
            Ok(replayed) => replayed,
            Err(error) => {
                // A retained source that no longer replays cannot keep writing,
                // including errors outside the generic maintenance IO classes.
                self.poisoned = true;
                return Err(error);
            }
        };
        if replayed.journal_bytes != self.journal_bytes
            || !self.matches_prefix_replay(&replayed, &self.native)?
        {
            return Err(Error::CorruptJournal(
                "checkpoint historical cut differs from owner",
            ));
        }
        let cut = replayed.dependency_cut.take().ok_or(Error::CorruptJournal(
            "checkpoint dependent history missing",
        ))?;
        let offset = usize::try_from(cut.suffix_offset).map_err(|_| Error::ArithmeticOverflow)?;
        let prefix_bytes = original
            .get(..offset)
            .ok_or(Error::CorruptJournal("checkpoint dependency offset"))?;
        let suffix = original
            .get(offset..)
            .ok_or(Error::CorruptJournal("checkpoint dependency offset"))?;
        let native_prefix =
            native::NativePrefixCheckpoint::prepare(&cut.native, &self.path, prefix_bytes)?;
        let native_after = match &native_prefix {
            Some(plan) => plan.expected_native(&self.native)?,
            None => self.native.clone(),
        };
        let mut image = cut.prefix;
        if let Some(plan) = &native_prefix {
            let remainder = image
                .strip_prefix(checkpoint_frame::HEADER.as_bytes())
                .ok_or(Error::CorruptJournal("checkpoint prefix header"))?;
            let mut combined = checkpoint_frame::NATIVE_HEADER.as_bytes().to_vec();
            combined.extend_from_slice(remainder);
            combined.extend_from_slice(plan.reference_line());
            image = combined;
        }
        push_image_line(&mut image, checkpoint_frame::END, "")?;
        // Check the complete plan before creating any maintenance artifacts.
        // Non-growing replacement cannot spend another family's terminal bytes.
        if image.len() > offset {
            return Err(Error::CapacityExceeded);
        }
        let after_bytes = image
            .len()
            .checked_add(suffix.len())
            .ok_or(Error::ArithmeticOverflow)?;
        if after_bytes as u64 > MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
        image.extend_from_slice(suffix);
        let required =
            self.required_append_bytes(image.len() as u64, self.generation.reserved_bytes()?)?;
        let without_native_or_ordinary = required
            .checked_sub(self.native.required_headroom_bytes()?)
            .and_then(|bytes| bytes.checked_sub(self.ordinary_reserved_bytes))
            .ok_or(Error::ArithmeticOverflow)?;
        if !self.replacement_fits_with_ordinary_headroom(
            image.len() as u64,
            without_native_or_ordinary,
        )? {
            return Err(Error::CapacityExceeded);
        }
        // Historical native or ordinary overcommit may shrink without admitting work.
        // The exact per-family liabilities are checked unchanged by full replay
        // below; no net reduction can finance growth in a different family.
        if let Some(plan) = &native_prefix {
            plan.stage(prefix_bytes)?;
        }
        let candidate = checkpoint_replay::read(
            std::io::Cursor::new(image.as_slice()),
            self.capacity,
            /*capture_dependency_cut*/ false,
        )?;
        if !self.matches_prefix_replay(&candidate, &native_after)? {
            return Err(Error::CorruptJournal(
                "checkpoint replacement differs from owner",
            ));
        }
        if self.generation_maintenance_bytes()? != original {
            return Err(Error::CorruptJournal(
                "checkpoint journal changed before replacement",
            ));
        }
        self.publish_generation_checkpoint(&image, Some(native_after))
    }

    fn matches_prefix_replay(
        &self,
        replayed: &checkpoint_replay::ReplayState,
        native: &native::NativeJournal,
    ) -> Result<bool, Error> {
        Ok(self.records == replayed.records
            && *native == replayed.native
            && self.capture.records == replayed.capture.records
            && self.capture.pending_response_bytes() == replayed.capture.pending_response_bytes()
            && self.material.records == replayed.material.records
            && self.material.pending_completion_bytes()
                == replayed.material.pending_completion_bytes()
            && self.neuron_dispatch.records == replayed.neuron_dispatch.records
            && self.neuron_dispatch.reservation_owners
                == replayed.neuron_dispatch.reservation_owners
            && self.neuron_dispatch.pending_completion_bytes()
                == replayed.neuron_dispatch.pending_completion_bytes()
            && self.features.records == replayed.features.records
            && self.features.pending_response_bytes() == replayed.features.pending_response_bytes()
            && self.neuron.records == replayed.neuron.records
            && self.neuron.pending_receipt_bytes() == replayed.neuron.pending_receipt_bytes()
            && self.local_candidate == replayed.local_candidate
            && self.native_candidate.records == replayed.native_candidate.records
            && self.native_candidate.pending_commit_bytes()
                == replayed.native_candidate.pending_commit_bytes()
            && self.generation.records == replayed.generation.records
            && self.generation.reserved_bytes()? == replayed.generation.reserved_bytes()?)
    }
}
