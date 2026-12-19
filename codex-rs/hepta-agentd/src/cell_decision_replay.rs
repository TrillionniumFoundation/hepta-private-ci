//! Concrete owner adapters for one prospective Cell/Decision/Replay relation.
//!
//! No daemon owns a Cell journal through this module yet. These APIs use the
//! existing Memory host and sole learning sink; they never infer, create grants,
//! repair journals, replace an old Decision, fit a head or authorize CellUpdate.

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHistoricalAdmissionV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_types::Digest32;

use crate::AgentdIntuitionPolicyError;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::cell_decision_source::CellDecisionSourceErrorV1 as Error;
use crate::cell_decision_source::Manifest;
use crate::cell_decision_source::PreparedCellDecisionV1;
use crate::cell_decision_source::decision_support;
use crate::cell_decision_source::source_support;
use crate::verify_decision_replay_bindings_v1;

/// Successive current owner observations, not an atomic Memory/Ledger/Cell
/// snapshot or a continuing source-use or training grant. Re-read all three
/// owners at each fit/publication/use boundary. No feature-to-label training
/// row or target is derived by this observation API.
pub struct CellDecisionReplayObservationV1 {
    pub decision: LedgerRecord,
    pub cell: CellHistoricalAdmissionV1,
    pub source: SharedExperienceUseV1,
    pub dataset_digest: Digest32,
    pub signed_replay_relations_digest: Digest32,
}

impl AgentdSharedReplayHostV1 {
    /// Preserve the Generator's policy, run snapshot and supplied propensity.
    /// Episode association and likelihood remain explicit Generator claims;
    /// this binding does not prove conditioning completeness. A one-hot Cell
    /// receipt is not behavior likelihood.
    /// The draft's support must be the original Memory support commitment.
    pub async fn prepare_cell_decision_v1<W: AnchorWitnessStore>(
        &self,
        policy_id: &Sha256Digest,
        owner: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        mut decision: ProductionDecisionV2,
    ) -> Result<PreparedCellDecisionV1, Error> {
        let source = self.read_source(policy_id).await?;
        let (manifest, row) = Manifest::read(&source, owner, definition)?;
        manifest.require_decision(decision.objective_digest, &decision.candidate_ids,
            &decision.selected_candidate_id, &row)?;
        if decision.support_digest != source_support(&source)? {
            return Err(Error::Binding("original Memory support"));
        }
        decision.support_digest = decision_support(&source)?;
        let prepared = PreparedCellDecisionV1 { decision, source };
        prepared.signing_payload()?;
        require_same_source(&prepared.source, self.read_source(policy_id).await?)?;
        current_time(&prepared.source)?;
        Ok(prepared)
    }

    /// Append only the exact new Generator-signed Decision through the original
    /// sole writer. The Cell read and source checks precede any ledger mutation.
    /// No failure retries inference or append. Preserve the original request and
    /// signature for LedgerWriter::historical_decision_receipt after uncertainty.
    #[allow(clippy::too_many_arguments)]
    pub async fn append_cell_decision_v1<W: AnchorWitnessStore>(
        &self,
        prepared: PreparedCellDecisionV1,
        owner: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        predecessor: Digest32,
        evidence: &SignedLearningEvidenceV1,
    ) -> Result<AppendReceipt, Error> {
        let source = self.read_source(prepared.source.policy_id()).await?;
        require_same_source(&prepared.source, source)?;
        let (manifest, row) = Manifest::read(&prepared.source, owner, definition)?;
        manifest.require_decision(prepared.decision.objective_digest,
            &prepared.decision.candidate_ids, &prepared.decision.selected_candidate_id, &row)?;
        if prepared.decision.support_digest != decision_support(&prepared.source)? {
            return Err(Error::Binding("prepared Cell support"));
        }
        require_same_source(&prepared.source, self.read_source(prepared.source.policy_id()).await?)?;
        let receipt = learning.with_writer(|writer| -> Result<_, Error> {
            let now = current_time(&prepared.source)?;
            Ok(writer.append_decision(predecessor, prepared.decision, evidence, now)?)
        })??;
        // A revocation after a durable append cannot turn it into "not committed".
        let after = match self.read_source(prepared.source.policy_id()).await {
            Ok(current) => require_same_source(&prepared.source, current),
            Err(error) => Err(error.into()),
        };
        if let Err(source) = after {
            return Err(Error::CommittedSourceUnavailable {
                receipt: Box::new(receipt), source: Box::new(source),
            });
        }
        Ok(receipt)
    }

    /// Resolve exactly one authenticated Decision from a current frozen dataset
    /// and the Memory-persisted Cell reference. Existing separately signed V1
    /// Replay relations must match the original Generator in every identity field.
    /// No caller-supplied features, labels or old-signature reinterpretation occur.
    #[allow(clippy::too_many_arguments)]
    pub async fn observe_cell_decision_replay_v1<W: AnchorWitnessStore>(
        &self,
        policy_id: &Sha256Digest,
        owner: &mut CellOwnerJournalV1<W>,
        definition: &CellDefinitionV1,
        learning: &IntuitionPolicyLearningSink,
        dataset: &DatasetSnapshotReceiptV3,
        bindings: &[SignedDecisionReplayBindingV1],
    ) -> Result<CellDecisionReplayObservationV1, Error> {
        if bindings.len() != 1 || dataset.snapshot.source_record_digests.len() > 4096 {
            return Err(Error::Binding("single Cell Decision relation bounds"));
        }
        let source = self.read_source(policy_id).await?;
        let (manifest, row) = Manifest::read(&source, owner, definition)?;
        require_same_source(&source, self.read_source(policy_id).await?)?;
        let (decision, relations_digest) = learning.with_writer(|writer| -> Result<_, Error> {
            let now = current_time(&source)?;
            let records = writer.read_dataset_records(dataset, now)?;
            let relations_digest = verify_decision_replay_bindings_v1(&source, source.consumer(),
                dataset, &records, writer.verifier(), bindings, now)
                .map_err(SharedTerminalCellError::from)?;
            let record = records.into_iter().find(|record| matches!(record.event,
                LedgerEvent::AuthenticatedDecisionV2(_))).ok_or(Error::Binding("source Decision"))?;
            if let LedgerEvent::AuthenticatedDecisionV2(decision) = &record.event {
                manifest.require_decision(decision.objective_digest, &decision.candidate_ids,
                    &decision.selected_candidate_id, &row)?;
                if decision.support_digest != decision_support(&source)? {
                    return Err(Error::Binding("original signed Cell support"));
                }
            }
            Ok((record.clone(), relations_digest))
        })??;
        require_same_source(&source, self.read_source(policy_id).await?)?;
        learning.with_writer(|writer| -> Result<(), Error> {
            let read_at = current_time(&source)?;
            let records = writer.read_dataset_records(dataset, read_at)?;
            // Use one fresh time after the final owner read for both the
            // retained Memory window and every original signed relation.
            let now = current_time(&source)?;
            let current = verify_decision_replay_bindings_v1(&source, source.consumer(),
                dataset, &records, writer.verifier(), bindings, now)
                .map_err(SharedTerminalCellError::from)?;
            if current != relations_digest { return Err(Error::Binding("Replay relation changed")); }
            Ok(())
        })??;
        Ok(CellDecisionReplayObservationV1 {
            decision, cell: row, source, dataset_digest: dataset.snapshot.dataset_digest,
            signed_replay_relations_digest: relations_digest,
        })
    }
}

fn require_same_source(original: &SharedExperienceUseV1, current: SharedExperienceUseV1) -> Result<(), Error> {
    if original != &current { return Err(Error::Binding("current Memory source changed")); }
    Ok(())
}

fn current_time(source: &SharedExperienceUseV1) -> Result<u64, Error> {
    let now = crate::authbus_ingress::now_ms().map_err(AgentdIntuitionPolicyError::FinalClock)?;
    let seconds = i64::try_from(now / 1000).map_err(|_| Error::Binding("source clock range"))?;
    source.revalidate_time_window(seconds).map_err(SharedTerminalCellError::from)?;
    Ok(now)
}
