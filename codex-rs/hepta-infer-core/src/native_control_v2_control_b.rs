#[derive(Clone, Copy, Eq, PartialEq)]
enum NativeCompactionScope {
    NativeOnly,
    WholeControl,
}

impl DurableInferenceControl {
    /// Compatibility port for historical trusted-host callers. New production
    /// callers use `settle_native_authorized` or signed reconciliation.
    pub fn settle_native(
        &mut self,
        request_id: &str,
        output: NativeRunOutput,
    ) -> Result<NativeRunRecord, Error> {
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.observation.as_ref() == Some(&output) {
            return Ok(record.clone());
        }
        // A bound empty terminal still needs the authorized entrypoint so its
        // data-policy time is checked. Retain the historical raw-port refusal.
        if record.execution_binding.is_some()
            && output.output.is_empty()
            && output.terminal_observed
        {
            if record.dispatch_rejection.is_some() {
                return Err(Error::InvalidTransition);
            }
            return Err(Error::InvalidIdentity("native protected output"));
        }
        self.commit_native(
            request_id,
            Event::Observe {
                request_id: request_id.to_string(),
                output,
                protected_output: None,
            },
        )
    }

    /// Production settlement stores only a protected-output marker and metadata.
    /// Dispatch expiry prevents a new external effect, but cannot erase terminal
    /// truth for an effect which already crossed the boundary. Settlement still
    /// requires the exact previously bound plan identity. Text or a protected
    /// reference also requires a live data policy. An observation with neither
    /// has no data object, including a terminal observation. After policy expiry
    /// only quarantined execution facts can be persisted without such an object.
    /// While the data policy is live, a present stop reason retains only a fixed
    /// classification, not provider text or its digest. Its presence and all
    /// typed execution facts remain unchanged.
    pub fn settle_native_authorized(
        &mut self,
        request_id: &str,
        plan: &VerifiedExecutionPlan,
        now_unix_ms: u64,
        mut output: NativeRunOutput,
        protected_output: Option<ProtectedOutput>,
    ) -> Result<NativeRunRecord, Error> {
        self.assert_native_plan_identity(request_id, plan)?;
        if output
            .observed_output_tokens
            .is_some_and(|value| value > plan.quota_lease().maximum_output_tokens)
        {
            return Err(Error::AssignmentMismatch);
        }
        let policy_expired = plan.output_policy().delete_after_unix_ms <= now_unix_ms;
        let no_data_object = output.output.is_empty() && protected_output.is_none();
        if policy_expired && !no_data_object {
            return Err(Error::InvalidIdentity("native output policy"));
        }
        let protected = if no_data_object {
            if policy_expired {
                if output
                    .stop_reason
                    .as_ref()
                    .is_some_and(|reason| reason.len() > 4096)
                {
                    return Err(Error::CapacityExceeded);
                }
                // Preserve correlation, owner loss, cancellation and terminal
                // truth through the original observation rules, without
                // extending a lease or creating expired output metadata.
                output.boundary_status = NativeBoundaryStatus::Quarantined;
                output.stop_reason = Some(
                    "output data policy expired; execution facts retained without output authority"
                        .to_string(),
                );
            }
            None
        } else {
            let protected = match plan.output_policy().storage_mode {
                OutputStorageMode::DigestOnly => ProtectedOutput::digest_only(
                    now_unix_ms,
                    plan.output_policy(),
                    output.output.as_bytes(),
                )
                .map_err(|_| Error::InvalidIdentity("native output policy"))?,
                OutputStorageMode::ExternalEncrypted => protected_output
                    .ok_or(Error::InvalidIdentity("native encrypted output reference"))?,
            };
            if protected.output_digest
                != sha256_hex(
                    b"hepta.inference-control.output.v1\0",
                    output.output.as_bytes(),
                )
                || protected.delete_after_unix_ms != plan.output_policy().delete_after_unix_ms
                || protected.classification != plan.output_policy().classification
                || protected.storage_mode != plan.output_policy().storage_mode
            {
                return Err(Error::AssignmentMismatch);
            }
            output.output = protected
                .journal_marker()
                .map_err(|_| Error::InvalidIdentity("native protected output"))?;
            Some(protected)
        };
        // Provider stop reasons are untrusted content, including when there is
        // no output data object. Validate the original bytes before replacing
        // them; preserve Some so metadata cannot turn failure into success.
        // Replay remains unchanged. Both raw retries and recovery reasons
        // combined with the previous classification converge before the
        // existing normalized no-op check, without repeated hashing.
        if !policy_expired && let Some(reason) = &mut output.stop_reason {
            if reason.len() > 4096 {
                return Err(Error::CapacityExceeded);
            }
            *reason = "native execution stop reason withheld by output policy".to_string();
        }
        self.commit_native(
            request_id,
            Event::Observe {
                request_id: request_id.to_string(),
                output,
                protected_output: protected,
            },
        )
    }

    /// Apply only independently signed terminal evidence to a dispatched or
    /// indeterminate record. Signed provider usage is still bounded by the
    /// independently signed quota lease persisted before the provider effect.
    pub fn reconcile_native(
        &mut self,
        request_id: &str,
        plan: &VerifiedExecutionPlan,
        now_unix_ms: u64,
        verified: &VerifiedReconciliationReceipt,
    ) -> Result<NativeRunRecord, Error> {
        verified
            .assert_valid_at(now_unix_ms)
            .map_err(|_| Error::InvalidTime)?;
        self.assert_native_plan_identity(request_id, plan)?;
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let binding = record
            .execution_binding
            .as_ref()
            .ok_or(Error::InvalidIdentity("native execution binding"))?;
        let dispatch = record.dispatch.as_ref().ok_or(Error::AssignmentMismatch)?;
        let dispatch_digest = native_dispatch_digest(dispatch)?;
        let receipt = verified.receipt();
        if receipt.request_id != request_id
            || receipt.dispatch_digest != dispatch_digest
            || receipt.thread_id != dispatch.thread_id
            || receipt.provider_id != dispatch.model_provider
            || receipt.execution_binding_digest != plan.execution_binding_digest()
            || receipt
                .observed_output_tokens
                .is_some_and(|value| value > binding.maximum_output_tokens)
            || receipt
                .usage_microunits
                .is_some_and(|value| value > binding.maximum_cost_microunits)
        {
            return Err(Error::AssignmentMismatch);
        }
        if let Some(previous) = &record.reconciliation
            && receipt.terminal_sequence <= previous.terminal_sequence
        {
            return if previous.receipt_digest == verified.receipt_digest() {
                Ok(record.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        let (status, boundary_status) = match receipt.terminal_status {
            ReconciledTerminalStatus::Completed => {
                (NativeRunStatus::Completed, NativeBoundaryStatus::Succeeded)
            }
            ReconciledTerminalStatus::Failed => {
                (NativeRunStatus::Failed, NativeBoundaryStatus::Failed)
            }
            ReconciledTerminalStatus::Interrupted => (
                NativeRunStatus::Interrupted,
                NativeBoundaryStatus::Interrupted,
            ),
        };
        let output_marker = receipt
            .output_digest
            .as_ref()
            .map(|digest| format!("hepta-reconciled-output-v1:{digest}"))
            .unwrap_or_default();
        let output = NativeRunOutput {
            thread_id: receipt.thread_id.clone(),
            turn_id: receipt.turn_id.clone(),
            model: record.request.model.clone(),
            model_provider: receipt.provider_id.clone(),
            status,
            boundary_status,
            output: output_marker,
            observed_output_tokens: receipt.observed_output_tokens,
            terminal_observed: true,
            stop_reason: None,
            owner_authority: NativeOwnerAuthority::ObservedReady,
            codex_terminal_correlation_digest: Some(verified.receipt_digest().to_string()),
        };
        let audit = NativeReconciliationAudit {
            receipt_digest: verified.receipt_digest().to_string(),
            authenticated_key_id: verified.authenticated_key_id().to_string(),
            terminal_sequence: receipt.terminal_sequence,
            usage_microunits: receipt.usage_microunits,
            output_digest: receipt.output_digest.clone(),
            encrypted_output_reference: receipt.encrypted_output_reference.clone(),
        };
        self.commit_native(
            request_id,
            Event::Reconcile {
                request_id: request_id.to_string(),
                output,
                audit,
            },
        )
    }

    /// Release an unreconciled execution only with a revision-bound, signed
    /// two-person retirement.
    pub fn retire_native_indeterminate(
        &mut self,
        request_id: &str,
        plan: &VerifiedExecutionPlan,
        now_unix_ms: u64,
        verified: &VerifiedRetirement,
    ) -> Result<NativeRunRecord, Error> {
        verified
            .assert_valid_at(now_unix_ms)
            .map_err(|_| Error::InvalidTime)?;
        self.assert_native_plan_identity(request_id, plan)?;
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let dispatch = record.dispatch.as_ref().ok_or(Error::AssignmentMismatch)?;
        let retirement = verified.retirement();
        if record.state != NativeReservationState::Indeterminate
            || retirement.request_id != request_id
            || retirement.record_revision != record.revision
            || retirement.dispatch_digest != native_dispatch_digest(dispatch)?
            || retirement.execution_binding_digest != plan.execution_binding_digest()
        {
            return Err(Error::InvalidTransition);
        }
        let audit = NativeRetirementAudit {
            retirement_digest: verified.retirement_digest().to_string(),
            operator_ids: [
                verified.operator_ids()[0].clone(),
                verified.operator_ids()[1].clone(),
            ],
            key_ids: [verified.key_ids()[0].clone(), verified.key_ids()[1].clone()],
            reason_code: retirement.reason_code.clone(),
            reason: retirement.reason.clone(),
        };
        self.commit_native(
            request_id,
            Event::Retire {
                request_id: request_id.to_string(),
                audit,
            },
        )
    }

    pub fn native_record(&self, request_id: &str) -> Option<&NativeRunRecord> {
        self.native.records.get(request_id)
    }

    pub fn native_metrics(&self, now_unix_ms: u64) -> NativeControlMetrics {
        let mut metrics = NativeControlMetrics {
            journal_bytes: self.journal_bytes,
            checkpoint_generation: self.native.checkpoint_generation,
            reserved: 0,
            dispatching: 0,
            running: 0,
            cancelling: 0,
            indeterminate: 0,
            released: 0,
            protected_outputs: 0,
            expired_output_references: 0,
        };
        for record in self.native.records.values() {
            match record.state {
                NativeReservationState::Reserved => metrics.reserved += 1,
                NativeReservationState::Dispatching => metrics.dispatching += 1,
                NativeReservationState::Running => metrics.running += 1,
                NativeReservationState::Cancelling => metrics.cancelling += 1,
                NativeReservationState::Indeterminate => metrics.indeterminate += 1,
                NativeReservationState::Released => metrics.released += 1,
            }
            if let Some(output) = &record.protected_output {
                metrics.protected_outputs += 1;
                if output.delete_after_unix_ms <= now_unix_ms
                    && output.encrypted_reference.is_some()
                {
                    metrics.expired_output_references += 1;
                }
            }
        }
        metrics
    }

    /// Atomically archive the complete predecessor stream and install a
    /// content-addressed checkpoint reference.
    pub fn compact_native_journal(&mut self) -> Result<NativeMaintenanceReceipt, Error> {
        let now_unix_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| Error::InvalidTime)?
            .as_millis()
            .try_into()
            .map_err(|_| Error::ArithmeticOverflow)?;
        self.compact_native_journal_with_failpoint(now_unix_ms, &mut NoMaintenanceFailpoint)
    }

    /// Deterministic maintenance entrypoint used by kill/fault qualification.
    pub fn compact_native_journal_with_failpoint(
        &mut self,
        now_unix_ms: u64,
        failpoint: &mut dyn NativeMaintenanceFailpoint,
    ) -> Result<NativeMaintenanceReceipt, Error> {
        self.compact_native_journal_for_scope(
            now_unix_ms,
            failpoint,
            NativeCompactionScope::NativeOnly,
        )
    }

    pub(in crate::durable_control) fn compact_native_journal_for_generation(
        &mut self,
    ) -> Result<NativeMaintenanceReceipt, Error> {
        let now_unix_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| Error::InvalidTime)?
            .as_millis()
            .try_into()
            .map_err(|_| Error::ArithmeticOverflow)?;
        self.compact_native_journal_for_scope(
            now_unix_ms,
            &mut NoMaintenanceFailpoint,
            NativeCompactionScope::WholeControl,
        )
    }

    fn compact_native_journal_for_scope(
        &mut self,
        now_unix_ms: u64,
        failpoint: &mut dyn NativeMaintenanceFailpoint,
        scope: NativeCompactionScope,
    ) -> Result<NativeMaintenanceReceipt, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if !self.owns_path {
            return Err(Error::InvalidIdentity(
                "descriptor-only journal has no compaction path",
            ));
        }
        // Capture, turn material and native candidates bind earlier native
        // journal cuts. A native-only checkpoint cannot preserve those cuts.
        // Refuse before opening or creating any maintenance artifact.
        // Canonical feature records bind ordinary request owners, not native
        // cuts. Their exact rows and pending receipt budget remain below.
        if !self.capture.records.is_empty()
            || !self.material.records.is_empty()
            || !self.neuron_dispatch.records.is_empty()
            || !self.features.records.is_empty()
            || !self.native_candidate.records.is_empty()
            || (scope == NativeCompactionScope::NativeOnly
                && !self.local_candidate.records.is_empty())
        {
            return Err(Error::InvalidTransition);
        }
        let result = self.compact_native_journal_inner(now_unix_ms, failpoint);
        if matches!(
            result,
            Err(Error::Io(_)) | Err(Error::WriterUnavailable) | Err(Error::CorruptJournal(_))
        ) {
            self.poisoned = true;
        }
        result
    }
}
