//! Actual native forward/readback for the model held by a registered owner.
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_types::StableId;

use super::RidgeReadoutErrorV1;
use super::RidgeReadoutResultV1;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RegisteredRidgeReadoutVersionV1;
use super::state::Event;
use super::state::Query;

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// One actual forward, preceded by durable Begin and followed by durable
    /// Complete. Inference changes the journal tail, never the model CAS.
    /// After any awaited owner check starts, cancellation closes this consumer.
    #[allow(
        clippy::too_many_arguments,
        reason = "model CAS, exact request and current owners"
    )]
    pub async fn execute_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        operation_id: StableId,
        request_id: StableId,
        features: &[i64],
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutResultV1, Error> {
        if self.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        self.require_version(expected)?;
        self.require_native_scope(owner, now)?;
        if self.slot.journal.state.adoption_g4.is_some() {
            return self.execute_g4(expected, operation_id, request_id, features, owner, now).await;
        }
        let Some((descendant, mut model)) = self.g3.take() else {
            let current = self.slot.version()?;
            let pending = self
                .slot
                .begin(
                    &current,
                    operation_id,
                    request_id,
                    features,
                    self.ledger,
                    owner,
                    now,
                )
                .await?;
            let result = self
                .slot
                .complete(&pending, self.ledger, owner, now)
                .await?;
            self.require_native_scope(owner, now).map_err(|source| {
                Error::CommittedUnavailable {
                    receipt: Box::new(result.receipt.clone()),
                    source: Box::new(source),
                }
            })?;
            return Ok(result);
        };
        let head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        if head.head_digest() != expected.head_digest {
            return Err(Error::Binding("registered forward current head"));
        }
        model
            .parent
            .as_ref()
            .ok_or(RidgeReadoutErrorV1::Closed)?
            .source
            .profile
            .features_for_head(&head, request_id.clone(), features)?;
        let query = Query {
            operation_id: operation_id.clone(),
            request_id: request_id.clone(),
            features: features.to_vec(),
        };
        self.slot.journal.reserve(3)?;
        self.slot
            .journal
            .append(Event::Begin(query), self.slot.journal.state.epoch)?;
        let output = descendant
            .predict_descendant_readout_candidate_v3(
                &mut model,
                self.ledger,
                owner,
                request_id,
                features,
                now,
            )
            .await?;
        self.require_native_scope(owner, now)?;
        let receipt = self.slot.journal.append(
            Event::Complete(operation_id, output.clone().into()),
            self.slot.journal.state.epoch,
        )?;
        self.g3 = Some((descendant, model));
        Ok(RidgeReadoutResultV1 { output, receipt })
    }

    /// Exact completed output under fresh actual owner checks, with no forward
    /// and no journal mutation. Historical g2 output is not returned as g3 use.
    pub async fn readback_v1(
        &mut self,
        operation_id: &StableId,
        request_id: &StableId,
        features: &[i64],
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutResultV1, Error> {
        self.require_native_scope(owner, now)?;
        if self.slot.journal.state.adoption_g4.is_some() {
            return self.readback_g4(operation_id, request_id, features, owner, now).await;
        }
        let Some((descendant, mut model)) = self.g3.take() else {
            let result = self
                .slot
                .readback(operation_id, request_id, features, self.ledger, owner, now)
                .await?;
            self.require_native_scope(owner, now).map_err(|source| {
                Error::CommittedUnavailable {
                    receipt: Box::new(result.receipt.clone()),
                    source: Box::new(source),
                }
            })?;
            return Ok(result);
        };
        let operation = self
            .slot
            .journal
            .state
            .operations
            .get(operation_id)
            .ok_or(RidgeReadoutErrorV1::Binding("unknown operation"))?;
        if &operation.query.request_id != request_id || operation.query.features != features {
            return Err(RidgeReadoutErrorV1::Conflict.into());
        }
        if operation.aborted {
            return Err(RidgeReadoutErrorV1::Binding("operation was durably aborted").into());
        }
        let (output, receipt) =
            operation
                .completion
                .clone()
                .ok_or(RidgeReadoutErrorV1::Binding(
                    "operation has no completed result",
                ))?;
        let output = output.native();
        if output.head_digest
            != self
                .slot
                .journal
                .state
                .active_head_digest(&self.slot.journal.binding)
        {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Binding("recorded output belongs to retired g2")),
            });
        }
        for _ in 0..2 {
            let head = descendant
                .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
                .await
                .map_err(|source| Error::CommittedUnavailable {
                    receipt: Box::new(receipt.clone()),
                    source: Box::new(Error::Candidate(source)),
                })?;
            if head.head_digest() != output.head_digest {
                return Err(Error::CommittedUnavailable {
                    receipt: Box::new(receipt),
                    source: Box::new(Error::Binding("registered readback current head")),
                });
            }
        }
        self.require_native_scope(owner, now)
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()),
                source: Box::new(source),
            })?;
        self.g3 = Some((descendant, model));
        Ok(RidgeReadoutResultV1 { output, receipt })
    }

    /// Fence the actual current model without parameter adoption. Pending calls
    /// require explicit cold recovery/abort. This invalidates old captures.
    pub async fn advance_epoch(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RegisteredRidgeReadoutVersionV1, Error> {
        if self.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        self.require_version(expected)?;
        self.require_native_scope(owner, now)?;
        if self.slot.journal.state.adoption_g4.is_some() {
            return self.advance_epoch_g4(expected, owner, now).await;
        }
        let Some((descendant, mut model)) = self.g3.take() else {
            let current = self.slot.version()?;
            self.slot
                .advance_epoch(&current, self.ledger, owner, now)
                .await?;
            self.require_native_scope(owner, now)?;
            return self.version();
        };
        let head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        if head.head_digest() != expected.head_digest {
            return Err(Error::Binding("registered fence actual head"));
        }
        self.slot.journal.reserve(2)?;
        let next = self
            .slot
            .journal
            .state
            .epoch
            .checked_add(1)
            .ok_or(RidgeReadoutErrorV1::Capacity)?;
        let receipt = self.slot.journal.append(Event::EpochAdvance, next)?;
        let after = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()),
                source: Box::new(Error::Candidate(source)),
            })?;
        if after != head {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Binding("registered fence changed head")),
            });
        }
        self.require_native_scope(owner, now)
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(source),
            })?;
        self.g3 = Some((descendant, model));
        self.version()
    }
}
