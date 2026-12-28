//! Authenticated no-effect preview and the original sole writer's unlearning.
//! A preview is never an ACK: append rechecks current trust, clock and witness.
use super::*;

#[derive(Clone, Debug)]
pub struct UnlearningLineagePreviewV1 {
    event_digest: Digest32,
    source_event_digest: Digest32,
    principal: AuthenticatedPrincipalV1,
}
impl UnlearningLineagePreviewV1 {
    #[must_use]
    pub const fn event_digest(&self) -> Digest32 {
        self.event_digest
    }
    #[must_use]
    pub const fn source_event_digest(&self) -> Digest32 {
        self.source_event_digest
    }
    #[must_use]
    pub fn principal(&self) -> &AuthenticatedPrincipalV1 {
        &self.principal
    }
}

impl LedgerWriter {
    /// Authenticate and validate the exact canonical event without writing the
    /// ledger or independent witness. The host retains this writer's exclusive
    /// borrow across its delivery fence and the original `append_unlearning`.
    pub fn preview_unlearning(
        &self,
        expected_predecessor: Digest32,
        request: &UnlearningLineageRequestV1,
        dataset: &DatasetSnapshotReceiptV3,
        evidence: &SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<UnlearningLineagePreviewV1, ProductionLedgerError> {
        let (event, verified) =
            self.authenticated_unlearning_event(request, dataset, evidence, now)?;
        let source_event_digest = event.source_event_digest;
        let core = self.backend.core()?;
        let prepared = core.prepare(LedgerEvent::UnlearningLineageV1(event))?;
        if prepared.record.predecessor_chain_digest != expected_predecessor {
            return Err(ProductionLedgerError::Binding(
                "unlearning preview predecessor",
            ));
        }
        let lag = validate_witness_state(
            core.records(),
            self.backend.frontier()?,
            self.witness.frontier()?,
        )?;
        if lag == 1
            && (prepared.disposition != AppendDisposition::IdempotentReplay
                || core.records().last() != Some(&prepared.record))
        {
            return Err(ProductionLedgerError::WitnessLag);
        }
        Ok(UnlearningLineagePreviewV1 {
            event_digest: prepared.record.event_digest,
            source_event_digest,
            principal: verified.principal().clone(),
        })
    }

    pub fn append_unlearning(
        &mut self,
        expected_predecessor: Digest32,
        request: UnlearningLineageRequestV1,
        dataset: &DatasetSnapshotReceiptV3,
        evidence: &SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<UnlearningLineageReceiptV1, ProductionLedgerError> {
        let (event, _) = self.authenticated_unlearning_event(&request, dataset, evidence, now)?;
        let source_event_digest = event.source_event_digest;
        let append = self.commit(
            expected_predecessor,
            LedgerEvent::UnlearningLineageV1(event),
        )?;
        Ok(UnlearningLineageReceiptV1 {
            lineage_id: request.lineage_id,
            source_record_id: request.source_record_id,
            source_event_digest,
            dataset_snapshot_id: request.dataset_snapshot_id,
            dataset_digest: request.dataset_digest,
            artifact_id: request.artifact_id,
            append,
        })
    }

    fn authenticated_unlearning_event(
        &self,
        request: &UnlearningLineageRequestV1,
        dataset: &DatasetSnapshotReceiptV3,
        evidence: &SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<(UnlearningLineageEventV1, VerifiedLearningEvidenceV1), ProductionLedgerError> {
        // Unlearning may target an old frozen dataset after its original
        // producer credential has expired. Verify immutable receipt integrity at
        // the producer's authenticated point; current authority comes from the
        // separately verified UnlearningAuthority evidence below.
        // Old dataset integrity uses its authenticated producer point. Only the
        // separately signed current UnlearningAuthority may authorize removal.
        verify_dataset_snapshot_receipt_v3(dataset, dataset.producer.authenticated_at)?;
        if request.dataset_snapshot_id != dataset.snapshot.snapshot_id
            || request.dataset_digest != dataset.snapshot.dataset_digest
            || dataset.snapshot.objective_digest != self.trust.verifier().objective_digest()
        {
            return Err(ProductionLedgerError::Binding(
                "unlearning dataset identity or objective",
            ));
        }
        let snapshot = self.backend.snapshot()?;
        let source = snapshot
            .records()
            .iter()
            .find(|record| record.event.record_id() == &request.source_record_id)
            .ok_or_else(|| {
                ProductionLedgerError::Ledger(LedgerError::TargetNotFound(
                    request.source_record_id.to_string(),
                ))
            })?;
        if !dataset
            .snapshot
            .source_record_digests
            .contains(&source.event_digest)
        {
            return Err(ProductionLedgerError::Binding(
                "unlearning source not in dataset",
            ));
        }
        let verified = self.verify_current_evidence(
            LearningEvidenceRoleV1::UnlearningAuthority,
            evidence,
            &unlearning_signing_payload_v1(request),
            now,
        )?;
        require_role(&verified, LearningEvidenceRoleV1::UnlearningAuthority)?;
        let event = UnlearningLineageEventV1 {
            record_id: request.record_id.clone(),
            lineage_id: request.lineage_id.clone(),
            source_record_id: request.source_record_id.clone(),
            source_event_digest: source.event_digest,
            dataset_snapshot_id: request.dataset_snapshot_id.clone(),
            dataset_digest: request.dataset_digest,
            artifact_id: request.artifact_id.clone(),
            authority_id: verified.principal().principal_id.clone(),
            reason_digest: request.reason_digest,
            authentication_digest: signed_evidence_digest(evidence),
        };
        Ok((event, verified))
    }
}

/// Historical identity recovered from this writer's existing Unlearning event.
/// This value supplies no current signing, dataset-use or publication authority.
/// Its principal is verified at the original evidence issuance time solely to
/// bind retained notice metadata to the event already present in the ledger.
#[derive(Clone, Debug)]
pub struct RetainedUnlearningLineageV1 {
    committed: CommittedLearningAppendV1,
    source_event_digest: Digest32,
    principal: AuthenticatedPrincipalV1,
}

impl RetainedUnlearningLineageV1 {
    #[must_use]
    pub fn committed_append(&self) -> &CommittedLearningAppendV1 {
        &self.committed
    }

    #[must_use]
    pub const fn event_digest(&self) -> Digest32 {
        self.committed.event_digest
    }

    #[must_use]
    pub const fn source_event_digest(&self) -> Digest32 {
        self.source_event_digest
    }

    #[must_use]
    pub fn principal(&self) -> &AuthenticatedPrincipalV1 {
        &self.principal
    }
}

impl LedgerWriter {
    /// Read an exact, already committed Unlearning event and bind its original
    /// request, dataset and signed evidence. No caller-supplied body is appended,
    /// no witness is advanced and no present-time authorization is returned.
    /// Missing or mismatched records fail; this method never falls back to preview.
    pub fn read_committed_unlearning(
        &self,
        expected: &CommittedLearningAppendV1,
        request: &UnlearningLineageRequestV1,
        dataset: &DatasetSnapshotReceiptV3,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<RetainedUnlearningLineageV1, ProductionLedgerError> {
        if expected.ledger_binding != self.backend.binding()
            || expected.record_id != request.record_id
        {
            return Err(ProductionLedgerError::Binding("retained unlearning ledger"));
        }
        let core = self.backend.core()?;
        let record =
            core.record_by_id(&expected.record_id)?
                .ok_or(ProductionLedgerError::Binding(
                    "retained unlearning missing",
                ))?;
        let LedgerEvent::UnlearningLineageV1(event) = &record.event else {
            return Err(ProductionLedgerError::Binding("retained unlearning kind"));
        };
        if record.event_digest != expected.event_digest
            || record.predecessor_chain_digest != expected.predecessor_chain_digest
            || event.authentication_digest != signed_evidence_digest(evidence)
        {
            return Err(ProductionLedgerError::Binding(
                "retained unlearning identity",
            ));
        }
        // Preserve the producer's original authenticated point. This verifies
        // historical dataset integrity, not that withdrawn data is usable now.
        verify_dataset_snapshot_receipt_v3(dataset, dataset.producer.authenticated_at)?;
        if request.dataset_snapshot_id != dataset.snapshot.snapshot_id
            || request.dataset_digest != dataset.snapshot.dataset_digest
            || dataset.snapshot.objective_digest != self.trust.verifier().objective_digest()
        {
            return Err(ProductionLedgerError::Binding(
                "retained unlearning dataset",
            ));
        }
        let source = core
            .record_by_id(&request.source_record_id)?
            .ok_or(ProductionLedgerError::Binding("retained unlearning source"))?;
        if source.sequence.get() >= record.sequence.get()
            || !dataset
                .snapshot
                .source_record_digests
                .contains(&source.event_digest)
        {
            return Err(ProductionLedgerError::Binding("retained unlearning source"));
        }
        // The exact evidence digest above is part of the retained canonical
        // event. Verify its original signature and signer metadata at its own
        // issuance point; never substitute this point for a new admission clock.
        // The original append already admitted this exact authentication digest.
        // Issuance may precede the distribution's effective time, so this read
        // does not invent the original admission time or renew the distribution.
        let signer = self.trust.verifier().authenticate_signature_and_context(
            LearningEvidenceRoleV1::UnlearningAuthority,
            evidence,
            &unlearning_signing_payload_v1(request),
            evidence.issued_at,
        )?;
        let exact = UnlearningLineageEventV1 {
            record_id: request.record_id.clone(),
            lineage_id: request.lineage_id.clone(),
            source_record_id: request.source_record_id.clone(),
            source_event_digest: source.event_digest,
            dataset_snapshot_id: request.dataset_snapshot_id.clone(),
            dataset_digest: request.dataset_digest,
            artifact_id: request.artifact_id.clone(),
            authority_id: signer.principal.principal_id.clone(),
            reason_digest: request.reason_digest,
            authentication_digest: signed_evidence_digest(evidence),
        };
        if event != &exact {
            return Err(ProductionLedgerError::Binding(
                "retained unlearning complete event",
            ));
        }
        let lag = validate_witness_state(
            core.records(),
            self.backend.frontier()?,
            self.witness.frontier()?,
        )?;
        if lag == 1 && core.records().last() != Some(record) {
            return Err(ProductionLedgerError::WitnessLag);
        }
        Ok(RetainedUnlearningLineageV1 {
            committed: CommittedLearningAppendV1 {
                ledger_binding: self.backend.binding(),
                record_id: event.record_id.clone(),
                event_digest: record.event_digest,
                predecessor_chain_digest: record.predecessor_chain_digest,
            },
            source_event_digest: event.source_event_digest,
            principal: signer.principal.clone(),
        })
    }

    /// Recover only an existing Unlearning acknowledgement through the original
    /// owner and commit path. Expired evidence is not renewed. The actual stored
    /// event is cloned after exact identity checks; no new event body is accepted.
    /// This does not broaden reconcile_committed_append's Decision/Outcome set.
    pub fn reconcile_committed_unlearning(
        &mut self,
        expected: &CommittedLearningAppendV1,
    ) -> Result<UnlearningLineageReceiptV1, ProductionLedgerError> {
        if expected.ledger_binding != self.backend.binding() {
            return Err(ProductionLedgerError::Binding(
                "committed unlearning ledger",
            ));
        }
        let record = self
            .backend
            .core()?
            .record_by_id(&expected.record_id)?
            .ok_or(ProductionLedgerError::Binding(
                "committed unlearning missing",
            ))?;
        if record.event_digest != expected.event_digest
            || record.predecessor_chain_digest != expected.predecessor_chain_digest
        {
            return Err(ProductionLedgerError::Binding(
                "committed unlearning identity",
            ));
        }
        let LedgerEvent::UnlearningLineageV1(event) = &record.event else {
            return Err(ProductionLedgerError::Binding("committed unlearning kind"));
        };
        let event = event.clone();
        let append = self.commit(
            expected.predecessor_chain_digest,
            LedgerEvent::UnlearningLineageV1(event.clone()),
        )?;
        Ok(UnlearningLineageReceiptV1 {
            lineage_id: event.lineage_id,
            source_record_id: event.source_record_id,
            source_event_digest: event.source_event_digest,
            dataset_snapshot_id: event.dataset_snapshot_id,
            dataset_digest: event.dataset_digest,
            artifact_id: event.artifact_id,
            append,
        })
    }
}
