//! Native g4 serving. An AdoptG4 history never falls back to g3 or g2.
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutResultV1;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RegisteredRidgeReadoutVersionV1;
use super::state::Event;
use super::state::Query;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_types::StableId;

impl RegisteredRidgeReadoutOwnerV1<'_> {
    #[allow(clippy::too_many_arguments, reason = "forward exact already checked request")]
    pub(super) async fn execute_g4(
        &mut self, expected: &RegisteredRidgeReadoutVersionV1, operation_id: StableId,
        request_id: StableId, features: &[i64], owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<RidgeReadoutResultV1, Error> {
        let (host, mut model) = self.g4.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let head = host.revalidate_loaded_readout_candidate_v4(&mut model, self.ledger, owner, now).await?;
        if head.head_digest() != expected.head_digest {
            return Err(Error::Binding("registered g4 forward current head"));
        }
        model.original_parent()?.source.profile.features_for_head(&head, request_id.clone(), features)?;
        let query = Query { operation_id: operation_id.clone(), request_id: request_id.clone(), features: features.to_vec() };
        self.slot.journal.reserve(3)?;
        self.slot.journal.append(Event::Begin(query), self.slot.journal.state.epoch)?;
        let output = host.predict_descendant_readout_candidate_v4(
            &mut model, self.ledger, owner, request_id, features, now,
        ).await?;
        self.require_native_scope(owner, now)?;
        let receipt = self.slot.journal.append(Event::Complete(operation_id, output.clone().into()), self.slot.journal.state.epoch)?;
        self.g4 = Some((host, model));
        Ok(RidgeReadoutResultV1 { output, receipt })
    }

    pub(super) async fn readback_g4(
        &mut self, operation_id: &StableId, request_id: &StableId, features: &[i64],
        owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<RidgeReadoutResultV1, Error> {
        let (host, mut model) = self.g4.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let operation = self.slot.journal.state.operations.get(operation_id)
            .ok_or(RidgeReadoutErrorV1::Binding("unknown operation"))?;
        if &operation.query.request_id != request_id || operation.query.features != features {
            return Err(RidgeReadoutErrorV1::Conflict.into());
        }
        if operation.aborted {
            return Err(RidgeReadoutErrorV1::Binding("operation was durably aborted").into());
        }
        let (output, receipt) = operation.completion.clone()
            .ok_or(RidgeReadoutErrorV1::Binding("operation has no completed result"))?;
        let output = output.native();
        if output.head_digest != self.slot.journal.state.active_head_digest(&self.slot.journal.binding) {
            return Err(Error::CommittedUnavailable { receipt: Box::new(receipt),
                source: Box::new(Error::Binding("recorded output belongs to retired g2/g3")) });
        }
        for _ in 0..2 {
            let head = host.revalidate_loaded_readout_candidate_v4(&mut model, self.ledger, owner, now).await
                .map_err(|source| Error::CommittedUnavailable {
                    receipt: Box::new(receipt.clone()), source: Box::new(source.into()),
                })?;
            if head.head_digest() != output.head_digest {
                return Err(Error::CommittedUnavailable { receipt: Box::new(receipt),
                    source: Box::new(Error::Binding("registered g4 readback current head")) });
            }
        }
        self.require_native_scope(owner, now)
            .map_err(|source| Error::CommittedUnavailable { receipt: Box::new(receipt.clone()), source: Box::new(source) })?;
        self.g4 = Some((host, model));
        Ok(RidgeReadoutResultV1 { output, receipt })
    }

    pub(super) async fn advance_epoch_g4(
        &mut self, expected: &RegisteredRidgeReadoutVersionV1,
        owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<RegisteredRidgeReadoutVersionV1, Error> {
        let (host, mut model) = self.g4.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let head = host.revalidate_loaded_readout_candidate_v4(&mut model, self.ledger, owner, now).await?;
        if head.head_digest() != expected.head_digest {
            return Err(Error::Binding("registered g4 fence current head"));
        }
        self.slot.journal.reserve(2)?;
        let next = self.slot.journal.state.epoch.checked_add(1).ok_or(RidgeReadoutErrorV1::Capacity)?;
        let receipt = self.slot.journal.append(Event::EpochAdvance, next)?;
        let after = host.revalidate_loaded_readout_candidate_v4(&mut model, self.ledger, owner, now).await
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()), source: Box::new(source.into()),
            })?;
        if after != head {
            return Err(Error::CommittedUnavailable { receipt: Box::new(receipt),
                source: Box::new(Error::Binding("registered g4 fence changed head")) });
        }
        self.require_native_scope(owner, now)
            .map_err(|source| Error::CommittedUnavailable { receipt: Box::new(receipt), source: Box::new(source) })?;
        self.g4 = Some((host, model));
        let result = self.version();
        if result.is_err() { self.close_consumers(); }
        result
    }
}
