//! Same artifact owner, original ACK recovery, and current-source read-only use.

use super::*;
use crate::AgentdIntuitionPolicyError;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::load_pinned_cell_head_payload_v1;
use std::fs::File;

#[path = "cell_terminal_cohort_metric.rs"]
mod metric;
pub use metric::CellTerminalHeldoutActionMetricV1;
pub use metric::CellTerminalHeldoutErrorV1;
pub use metric::CellTerminalHeldoutMetricV1;
pub use metric::CellTerminalHeldoutRowV1;

/// Only this checked wrapper exposes evaluation. Head parameters come from the
/// actual published file, while K cohort provenance still needs host-retained inputs.
/// Every evaluation repeats successive current owner reads. No cross-owner
/// atomic snapshot or continuing use authority is created.
pub struct LoadedCellTerminalCohortHeadV1 {
    frozen: FrozenCellTerminalCohortV1,
    spec: CellTerminalCohortHeadLoadSpecV1,
    head: CellHeadV1,
    cache: Option<artifacts::RevalidatingCandidate>,
}

fn now_ms() -> Result<u64, Error> {
    Ok(crate::authbus_ingress::now_ms().map_err(AgentdIntuitionPolicyError::FinalClock)?)
}

// Pure validation of the already owner-read records and original credentials.
// Production calls this only with its actual clock after the final file I/O.
fn validate_final_source_at(
    frozen: &FrozenCellTerminalCohortV1,
    records: &[&LedgerRecord],
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<(), Error> {
    super::super::validate_final_sources(frozen.observed(), records, verifier, now)?;
    Ok(())
}

// K has already read every Memory source and Cell history. Refresh the actual Ledger projection,
// then sample time after its I/O/lock wait and verify the original source and
// signed relations. The bounded consumer performs no further await or file I/O.
fn with_final_source_check<T>(
    frozen: &FrozenCellTerminalCohortV1,
    learning: &IntuitionPolicyLearningSink,
    consume: impl FnOnce(u64) -> Result<T, Error>,
) -> Result<T, Error> {
    learning.with_writer(|writer| {
        let records = writer
            .read_dataset_records(frozen.observed().dataset(), now_ms()?)
            .map_err(CellTerminalHeadErrorV1::from)?;
        let now = now_ms()?;
        validate_final_source_at(frozen, &records, writer.verifier(), now)?;
        drop(records);
        consume(now)
    })?
}

impl AgentdSharedReplayHostV1 {
    /// The caller retains its exact original request for historical recovery.
    /// Signed admission/head contents stay unchanged; only observed now is fresh.
    #[allow(clippy::too_many_arguments)]
    pub async fn publish_cell_terminal_cohort_head_v1<W: AnchorWitnessStore>(
        &self,
        attempt: &CellTerminalCohortFitAttemptV1,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        owner: &mut artifacts::LearningArtifactOwnerService,
        request: &artifacts::LearningArtifactPublishRequestV1,
    ) -> Result<PublishedCellTerminalCohortHeadV1, Error> {
        let descriptor = CellTerminalCohortPublicationDescriptorV1::from_attempt(attempt)?;
        descriptor.binding.require_manifest(
            &request.admission.validated_manifest,
            request.admission.admitted_at,
        )?;
        if request.payload != descriptor.payload {
            return Err(Error::Binding("actual K cohort candidate payload"));
        }
        if let Err(source) = self
            .revalidate_cell_terminal_cohort_v1(attempt.frozen(), cell, definition, learning)
            .await
        {
            return match owner.acknowledged_publication_receipt(request)? {
                Some(receipt) => Err(Error::AcknowledgedUnavailable {
                    receipt: Box::new(receipt),
                    source: Box::new(source.into()),
                }),
                None => Err(source.into()),
            };
        }
        let spec = CellTerminalCohortHeadLoadSpecV1 {
            binding: descriptor.binding,
            manifest: request.admission.validated_manifest.clone(),
            owner_trust_digest: owner.trust_digest(),
            storage_binding: request.signed_current_head.binding,
            withdrawal_scope_digest: request.admission.withdrawal_scope_digest,
        };
        let mut submitted = request.clone();
        submitted.now = now_ms()?;
        let receipt = owner.publish(submitted)?;
        // Nothing after a durable ACK may discard it or masquerade as no work.
        let after = async {
            self.revalidate_cell_terminal_cohort_v1(attempt.frozen(), cell, definition, learning)
                .await?;
            let now = now_ms()?;
            spec.require_owner(owner, now)?;
            let current = owner.current_registry_view(now)?;
            spec.require_view(&current)?;
            with_final_source_check(attempt.frozen(), learning, |final_now| {
                spec.require_owner(owner, final_now)?;
                owner.revalidate_current_registry_view(&current, final_now)?;
                Ok(())
            })?;
            Ok::<(), Error>(())
        }
        .await;
        if let Err(source) = after {
            return Err(Error::AcknowledgedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(source),
            });
        }
        Ok(PublishedCellTerminalCohortHeadV1 {
            receipt,
            load_spec: spec,
        })
    }

    /// Reopen real owner files using independently retained exact expectations
    /// and a currently re-read K cohort. This is not full daemon provenance recovery
    /// and does not recompute or re-prove the originally recorded numeric fit.
    #[allow(clippy::too_many_arguments)]
    pub async fn load_cell_terminal_cohort_head_v1<W: AnchorWitnessStore>(
        &self,
        frozen: FrozenCellTerminalCohortV1,
        spec: CellTerminalCohortHeadLoadSpecV1,
        snapshot: File,
        payload: File,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        owner: &artifacts::LearningArtifactOwnerService,
    ) -> Result<LoadedCellTerminalCohortHeadV1, Error> {
        self.revalidate_cell_terminal_cohort_v1(&frozen, cell, definition, learning)
            .await?;
        spec.binding.require_frozen(&frozen)?;
        let now = now_ms()?;
        spec.require_owner(owner, now)?;
        let current = owner.current_registry_view(now)?;
        spec.require_view(&current)?;
        let candidate = artifacts::load_pinned_candidate(
            snapshot,
            payload,
            artifacts::PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: spec.compatibility_manifest(),
            },
        )?;
        let head = load_pinned_cell_head_payload_v1(candidate.bytes(), &spec.binding.head_pin)?;
        self.revalidate_cell_terminal_cohort_v1(&frozen, cell, definition, learning)
            .await?;
        let now = now_ms()?;
        spec.require_owner(owner, now)?;
        let current = owner.current_registry_view(now)?;
        spec.require_view(&current)?;
        let mut cache = artifacts::RevalidatingCandidate::new(candidate);
        with_final_source_check(&frozen, learning, |final_now| {
            spec.require_owner(owner, final_now)?;
            owner.revalidate_current_registry_view(&current, final_now)?;
            cache.with_current(current, |_| ())?;
            Ok(())
        })?;
        Ok(LoadedCellTerminalCohortHeadV1 {
            frozen,
            spec,
            head,
            cache: Some(cache),
        })
    }

    /// Any source/currentness error permanently closes this handle. A bad
    /// numerical input retains a current cache but still fails original evaluate.
    /// No asynchronous operation occurs after the final owner check.
    #[allow(clippy::too_many_arguments)]
    pub async fn evaluate_cell_terminal_cohort_head_v1<W: AnchorWitnessStore>(
        &self,
        model: &mut LoadedCellTerminalCohortHeadV1,
        batch: &SharedFeatureBatchV1,
        cell: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        owner: &artifacts::LearningArtifactOwnerService,
    ) -> Result<CellHeadOutputV1, Error> {
        let mut cache = model.cache.take().ok_or(Error::Closed)?;
        self.revalidate_cell_terminal_cohort_v1(&model.frozen, cell, definition, learning)
            .await?;
        let now = now_ms()?;
        model.spec.require_owner(owner, now)?;
        let current = owner.current_registry_view(now)?;
        model.spec.require_view(&current)?;
        let output = with_final_source_check(&model.frozen, learning, |final_now| {
            model.spec.require_owner(owner, final_now)?;
            owner.revalidate_current_registry_view(&current, final_now)?;
            Ok(cache.with_current(current, |_| model.head.evaluate(batch))?)
        })?;
        model.cache = Some(cache);
        Ok(output?)
    }
}

#[cfg(test)]
#[path = "cell_terminal_cohort_publication_tests.rs"]
mod tests;
