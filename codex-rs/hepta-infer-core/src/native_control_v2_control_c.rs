impl DurableInferenceControl {
    fn assert_native_plan_identity(
        &self,
        request_id: &str,
        plan: &VerifiedExecutionPlan,
    ) -> Result<(), Error> {
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let binding = record
            .execution_binding
            .as_ref()
            .ok_or(Error::InvalidIdentity("native execution binding"))?;
        if record.request.request_id != plan.request_id()
            || record.request.principal_id != plan.principal_id()
            || binding.execution_binding_digest != plan.execution_binding_digest()
            || binding.bundle_digest != plan.bundle_digest()
            || binding.authority_epoch != plan.authority_epoch()
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(())
    }

    fn assert_native_plan_binding(
        &self,
        request_id: &str,
        plan: &VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> Result<(), Error> {
        plan.assert_valid_at(now_unix_ms)
            .map_err(|_| Error::InvalidTime)?;
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let binding = record
            .execution_binding
            .as_ref()
            .ok_or(Error::InvalidIdentity("native execution binding"))?;
        if record.request.request_id != plan.request_id()
            || record.request.principal_id != plan.principal_id()
            || binding.execution_binding_digest != plan.execution_binding_digest()
            || binding.bundle_digest != plan.bundle_digest()
            || binding.authority_epoch != plan.authority_epoch()
            || binding.valid_until_unix_ms <= now_unix_ms
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(())
    }

    fn ensure_native_dispatch_space(&mut self) -> Result<(), Error> {
        // Pending capture responses and material completions retain their
        // original headroom before admitting another external execution.
        let committed_and_reserved = self.native_admission_wal_bytes()?;
        let limit = super::MAX_JOURNAL_BYTES - COMPACTION_HEADROOM_BYTES;
        if committed_and_reserved > limit {
            // A native-only checkpoint cannot represent the earlier native
            // cuts authenticated by capture/material records. Keep the
            // original capacity refusal without touching maintenance files.
            if !self.capture.records.is_empty() || !self.material.records.is_empty() {
                return Err(Error::CapacityExceeded);
            }
            self.compact_native_journal()?;
        }
        let committed_and_reserved = self.native_admission_wal_bytes()?;
        if committed_and_reserved > limit {
            return Err(Error::CapacityExceeded);
        }
        Ok(())
    }

    fn commit_native(&mut self, request_id: &str, event: Event) -> Result<NativeRunRecord, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        // A single-record commit cannot apply another request's event or the
        // independent whole-journal evidence/checkpoint entries.
        let event_request_id = match &event {
            Event::Reserve { request, .. } | Event::ReservePreparedV2 { request, .. } => {
                request.request_id.as_str()
            }
            Event::BindExecution { request_id, .. }
            | Event::Dispatch { request_id, .. }
            | Event::Started { request_id, .. }
            | Event::RejectBeforeStart { request_id, .. }
            | Event::Cancel { request_id }
            | Event::Stop { request_id, .. }
            | Event::AbortBeforeEffect { request_id, .. }
            | Event::Observe { request_id, .. }
            | Event::RefineUsage { request_id, .. }
            | Event::Reconcile { request_id, .. }
            | Event::Retire { request_id, .. } => request_id.as_str(),
            Event::NduFinalUseEvidence { .. } | Event::CheckpointReference { .. } => {
                return Err(Error::AssignmentMismatch);
            }
        };
        if event_request_id != request_id {
            return Err(Error::AssignmentMismatch);
        }
        // Stage one predecessor while retaining global admission and liability
        // totals. Unrelated reservations remain fully charged without cloning
        // the retained history on every transition.
        let mut next = NativeJournal {
            instance: Arc::clone(&self.native.instance),
            maximum_in_flight: self.native.maximum_in_flight,
            in_flight_count: self.native.in_flight_count,
            pending_headroom_bytes: self.native.pending_headroom_bytes,
            records: BTreeMap::new(),
            ndu_final_use: BTreeMap::new(),
            checkpoint_generation: self.native.checkpoint_generation,
            archive_chain_digest: self.native.archive_chain_digest.clone(),
            checkpoint_digest: self.native.checkpoint_digest.clone(),
        };
        if let Some(previous) = self.native.records.get(request_id) {
            next.records
                .insert(request_id.to_string(), previous.clone());
        }
        next.apply(event.clone())?;
        let updated = next
            .records
            .get(request_id)
            .cloned()
            .ok_or(Error::RequestNotFound)?;
        // Retries may repeat the provider's raw boundary status even after
        // the owner has normalized it. Do not grow the journal for that no-op.
        if matches!(&event, Event::Observe { .. })
            && let Some(previous) = self.native.records.get(request_id)
            && previous.state == updated.state
            && previous.turn_id == updated.turn_id
            && previous.observation == updated.observation
            && previous.protected_output == updated.protected_output
        {
            return Ok(previous.clone());
        }
        // Stage and validate the complete modern observation before selecting
        // the bounded usage-only encoding. No authority or output field changes.
        let persisted_event = if matches!(&event, Event::Observe { .. }) {
            self.native
                .records
                .get(request_id)
                .and_then(|previous| native_usage_refinement(previous, &updated))
                .unwrap_or(event)
        } else {
            event
        };
        let json = serde_json::to_string(&persisted_event)
            .map_err(|_| Error::CorruptJournal("native encode"))?;
        let encoded = format!("{JOURNAL_PREFIX}{json}\n");
        let reserved = next.required_headroom_bytes()?;
        if !self.native_append_fits(&encoded, reserved)? {
            // Keep current content-addressed maintenance. Never use the
            // diagnostic-only path or discard capture/material history.
            if !self.owns_path
                || !self.capture.records.is_empty()
                || !self.material.records.is_empty()
                || encoded.len() > super::MAX_JOURNAL_LINE_BYTES
                || self.native_append_minimum(&encoded, reserved)? > super::MAX_JOURNAL_BYTES
            {
                return Err(Error::CapacityExceeded);
            }
            self.compact_native_journal()?;
        }
        self.append_with_native_reserve(&encoded, reserved)?;
        // Publish only after the durable append. Keep any fresh checkpoint
        // lineage installed by maintenance and every unrelated record intact.
        self.native.maximum_in_flight = next.maximum_in_flight;
        self.native.in_flight_count = next.in_flight_count;
        self.native.pending_headroom_bytes = next.pending_headroom_bytes;
        self.native
            .records
            .insert(request_id.to_string(), updated.clone());
        Ok(updated)
    }

    fn compact_native_journal_inner(
        &mut self,
        now_unix_ms: u64,
        failpoint: &mut dyn NativeMaintenanceFailpoint,
    ) -> Result<NativeMaintenanceReceipt, Error> {
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            let named = fs::symlink_metadata(&self.path)?;
            let owned = self.file.metadata()?;
            if !named.is_file() || (named.dev(), named.ino()) != (owned.dev(), owned.ino()) {
                return Err(Error::CorruptJournal("native journal path identity"));
            }
        }
        // Read through the existing owner handle; reopening the pathname
        // conflicts with the same owner's exclusive Windows byte-range lock.
        let current_bytes = read_native_private_handle(&mut self.file, super::MAX_JOURNAL_BYTES)?;
        if current_bytes.len() as u64 != self.journal_bytes {
            return Err(Error::CorruptJournal("journal metadata drift"));
        }
        let archive_segment_digest = sha256_hex(
            b"hepta.inference-control.archive-segment.v1\0",
            &current_bytes,
        );
        let archive_chain_digest = sha256_hex(
            b"hepta.inference-control.archive-chain.v1\0",
            format!(
                "{}:{}",
                self.native
                    .archive_chain_digest
                    .as_deref()
                    .unwrap_or("genesis"),
                archive_segment_digest
            )
            .as_bytes(),
        );
        let generation = self
            .native
            .checkpoint_generation
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;

        let parent = absolute_parent(&self.path)?;
        let file_name = self
            .path
            .file_name()
            .ok_or(Error::InvalidIdentity("native journal path"))?;
        let absolute_journal = parent.join(file_name);
        let archive_dir = sibling_directory(&absolute_journal, "archive");
        let checkpoint_dir = sibling_directory(&absolute_journal, "checkpoints");
        fs::create_dir_all(&archive_dir)?;
        fs::create_dir_all(&checkpoint_dir)?;
        set_owner_only_directory(&archive_dir)?;
        set_owner_only_directory(&checkpoint_dir)?;

        failpoint.hit(NativeMaintenanceStage::BeforeArchiveWrite)?;
        let archive_path = archive_dir.join(format!("{archive_segment_digest}.journal"));
        write_content_addressed(&archive_path, &current_bytes)?;
        sync_directory(&archive_dir)?;
        failpoint.hit(NativeMaintenanceStage::AfterArchiveSync)?;

        // Expiry creates deletion work; it is not deletion evidence. Keep every
        // encrypted reference and key binding in the checkpoint until a
        // separately authenticated vault-deletion receipt is verified and
        // journaled. A maintenance receipt must never silently manufacture that
        // external side effect.
        let checkpoint_records = self.native.records.clone();
        let mut expired_encrypted_references = Vec::new();
        for record in checkpoint_records.values() {
            if let Some(protected) = &record.protected_output
                && protected.delete_after_unix_ms <= now_unix_ms
                && let Some(reference) = &protected.encrypted_reference
            {
                expired_encrypted_references.push(reference.clone());
            }
        }
        expired_encrypted_references.sort();
        expired_encrypted_references.dedup();

        let checkpoint = NativeCheckpoint {
            schema_version: CHECKPOINT_SCHEMA_VERSION,
            generation,
            maximum_in_flight: self.native.maximum_in_flight,
            records: checkpoint_records,
            ndu_final_use: self.native.ndu_final_use.clone(),
            archive_segment_digest: archive_segment_digest.clone(),
            archive_chain_digest: archive_chain_digest.clone(),
            created_at_unix_ms: now_unix_ms,
        };
        let checkpoint_bytes = serde_json::to_vec(&checkpoint)
            .map_err(|_| Error::CorruptJournal("native checkpoint encode"))?;
        if checkpoint_bytes.len() as u64 > MAX_CHECKPOINT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let checkpoint_digest = sha256_hex(
            b"hepta.inference-control.checkpoint.v1\0",
            &checkpoint_bytes,
        );
        failpoint.hit(NativeMaintenanceStage::BeforeCheckpointWrite)?;
        let checkpoint_path = checkpoint_dir.join(format!("{checkpoint_digest}.json"));
        write_content_addressed(&checkpoint_path, &checkpoint_bytes)?;
        sync_directory(&checkpoint_dir)?;
        failpoint.hit(NativeMaintenanceStage::AfterCheckpointSync)?;

        let reference = Event::CheckpointReference {
            generation,
            checkpoint_path: checkpoint_path
                .to_str()
                .ok_or(Error::InvalidIdentity("native checkpoint path"))?
                .to_string(),
            checkpoint_digest: checkpoint_digest.clone(),
            archive_segment_digest: archive_segment_digest.clone(),
            archive_chain_digest: archive_chain_digest.clone(),
        };
        let reference_json = serde_json::to_string(&reference)
            .map_err(|_| Error::CorruptJournal("native checkpoint reference encode"))?;
        let mut next_active = legacy_journal_lines(&current_bytes)?;
        let reference_line = format!("{JOURNAL_PREFIX}{reference_json}\n");
        super::checkpoint_frame::append_native_reference(
            &mut next_active,
            reference_line.as_bytes(),
        )?;
        if next_active.len() as u64 > super::MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
        // A checkpoint reference can grow an otherwise retained non-native
        // stream. Preserve exactly the pending budgets enforced by cold replay
        // before opening or replacing the active generation. Historical native
        // overcommit remains governed by its existing component rules.
        let generation_reserved = self.generation.reserved_bytes()?;
        let reserved = self
            .capture
            .pending_response_bytes()
            .checked_add(self.material.pending_completion_bytes())
            .and_then(|bytes| bytes.checked_add(self.neuron.pending_receipt_bytes()))
            .and_then(|bytes| bytes.checked_add(self.neuron_dispatch.pending_completion_bytes()))
            .and_then(|bytes| bytes.checked_add(self.features.pending_response_bytes()))
            .and_then(|bytes| bytes.checked_add(self.local_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(self.native_candidate.pending_commit_bytes()))
            .and_then(|bytes| bytes.checked_add(generation_reserved))
            .ok_or(Error::ArithmeticOverflow)?;
        let without_ordinary = (next_active.len() as u64)
            .checked_add(reserved)
            .ok_or(Error::ArithmeticOverflow)?;
        if !self
            .replacement_fits_with_ordinary_headroom(next_active.len() as u64, without_ordinary)?
        {
            return Err(Error::CapacityExceeded);
        }

        failpoint.hit(NativeMaintenanceStage::BeforeGenerationWrite)?;
        let temp_path = temporary_generation_path(&self.path, generation, now_unix_ms);
        let mut options = OpenOptions::new();
        options.create_new(true).read(true).append(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(0o600);
        }
        let mut replacement = options.open(&temp_path)?;
        replacement
            .try_lock()
            .map_err(|_| Error::WriterUnavailable)?;
        replacement.write_all(&next_active)?;
        replacement.flush()?;
        replacement.sync_all()?;
        failpoint.hit(NativeMaintenanceStage::AfterGenerationSync)?;

        fs::rename(&temp_path, &self.path)?;
        // The replacement is already locked. Retain that exact named inode
        // before any fallible post-rename step, including parent persistence.
        // A poisoned owner must not leave a second writer able to enter.
        self.file = replacement;
        failpoint
            .hit(NativeMaintenanceStage::AfterGenerationRename)
            .inspect_err(|_| {
                self.poisoned = true;
            })?;
        sync_directory(&parent)?;
        failpoint
            .hit(NativeMaintenanceStage::AfterParentSync)
            .inspect_err(|_| {
                self.poisoned = true;
            })?;

        let mut next = NativeJournal::default();
        next.apply(reference)?;
        next.instance = Arc::clone(&self.native.instance);
        self.native = next;
        self.journal_bytes = next_active.len() as u64;

        Ok(NativeMaintenanceReceipt {
            generation,
            archive_segment_digest,
            archive_chain_digest,
            checkpoint_digest,
            active_journal_bytes: self.journal_bytes,
            record_count: self.native.records.len(),
            expired_encrypted_references,
        })
    }
}
