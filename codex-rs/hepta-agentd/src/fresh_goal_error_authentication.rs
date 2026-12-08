//! Original immutable native ACK plus historical signatures under current
//! Observer trust. The old signing TTL is not a new signing/use capability.
use super::*;
use super::original::Original;
use codex_hepta_learning_ledger::{HistoricalAppendStateV1, LedgerEvent, LedgerRecord, LedgerWriter,
    VerifiedRecordedObserverV1, VerifiedLearningEvidenceV1, outcome_signing_payload_v2, verify_independent_roles};
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use codex_hepta_learning_ledger::{AuthenticatedPrincipalV1,VerifiedRecordedDatasetFreezeV1};

pub(super) struct OriginalProof {
    observer:VerifiedRecordedObserverV1,
    relation:VerifiedRecordedObserverV1,
}
impl OriginalProof {
    pub(super) fn current(&self,writer:&LedgerWriter,now:u64) -> Result<()> {
        let verifier=writer.verifier();
        self.observer.revalidate_current_owner(&verifier,now)?;
        self.relation.revalidate_current_owner(&verifier,now)?;
        Ok(())
    }
}

pub(super) fn authenticate(writer:&LedgerWriter,records:&[&LedgerRecord],original:&Original,
    evaluator:&VerifiedLearningEvidenceV1,now:u64) -> Result<OriginalProof> {
    authenticate_evaluator(writer,records,original,evaluator.principal(),evaluator.controller_id(),now)
}
pub(super) fn authenticate_recorded(writer:&LedgerWriter,records:&[&LedgerRecord],original:&Original,
    evaluator:&VerifiedRecordedDatasetFreezeV1,now:u64) -> Result<OriginalProof> {
    evaluator.revalidate_current_owner(writer,now)?;
    authenticate_evaluator(writer,records,original,evaluator.principal(),evaluator.controller_id(),now)
}
fn authenticate_evaluator(writer:&LedgerWriter,records:&[&LedgerRecord],original:&Original,
    evaluator:&AuthenticatedPrincipalV1,evaluator_controller:&StableId,now:u64) -> Result<OriginalProof> {
    let decision_record=records.iter().find(|r|r.event_digest.to_string()==original.row.decision_event)
        .ok_or("original fixed Decision not in current native Dataset")?;
    let outcome_record=records.iter().find(|r|r.event_digest.to_string()==original.row.outcome_event)
        .ok_or("original observed Outcome not in current native Dataset")?;
    let LedgerEvent::AuthenticatedDecisionV2(decision)=&decision_record.event else { return Err("original native Decision V2 required".into()); };
    let LedgerEvent::AuthenticatedOutcomeV2(outcome)=&outcome_record.event else { return Err("original native Outcome V2 required".into()); };
    let support=Digest32::of_parts(&[b"hepta.fixed-registered-verification-decision.v1",original.program.plan.as_array(),
        original.row.semantic_source.parse::<Digest32>()?.as_array()]);
    if decision.record_id.as_str()!=original.relation["decision_record_id"] || decision.record_id.as_str()!=original.program.request.action_id
        || decision.episode_id.as_str()!=original.program.request.run_id || decision.episode_id!=outcome.episode_id
        || decision.run_snapshot_digest!=original.program.plan || decision.support_digest!=support
        || !crate::registered_fixed_decision::has_canonical_fixed_candidates(&decision.candidate_ids)
        || decision.selected_candidate_id.as_str()!=original.row.selected_candidate || decision.selected_propensity!=ProbabilityQ32::ONE
        || decision.generator_id==outcome.observer_id || decision.generator_controller_id==outcome.observer_controller_id
        || decision.generator_credential_chain_digest==outcome.observer_credential_chain_digest
        || decision.generator_signing_key_digest==outcome.observer_signing_key_digest
        || decision_record.sequence>=outcome_record.sequence || outcome.record_id!=original.signed.outcome.record_id
        || original.index["outcome_sequence"].as_u64()!=Some(outcome_record.sequence.get())
        || original.index["outcome_chain_sha256"]!=outcome_record.chain_digest.to_string()
        || original.program.completed_ms>original.signed.outcome_evidence.issued_at
        || original.program.completed_ms>original.signed.relation_evidence.issued_at {
        return Err("exact independent original fixed Decision and binary Outcome join differs".into());
    }
    let history=writer.historical_outcome_receipt(outcome_record.predecessor_chain_digest,&original.signed.outcome,&original.signed.outcome_evidence)?
        .ok_or("original signed Outcome has no native acknowledgement")?;
    if history.state!=HistoricalAppendStateV1::WitnessAcknowledged || history.append.sequence!=outcome_record.sequence
        || history.append.event_digest!=outcome_record.event_digest || history.append.chain_digest!=outcome_record.chain_digest
        || history.ledger_binding_digest.to_string()!=original.relation["ledger_binding_sha256"] {
        return Err("exact original native Outcome acknowledgement differs".into());
    }
    let verifier=writer.verifier();
    let observer=verifier.verify_recorded_observer_v1(&original.signed.outcome_evidence,&outcome_signing_payload_v2(&original.signed.outcome),now)?;
    let relation=verifier.verify_recorded_observer_v1(&original.signed.relation_evidence,&original.relation_payload,now)?;
    if observer.principal()!=relation.principal() || observer.controller_id()!=relation.controller_id()
        || observer.principal().principal_id!=outcome.observer_id || observer.controller_id()!=&outcome.observer_controller_id {
        return Err("same original currently enrolled Observer required for fact and relation".into());
    }
    verify_independent_roles(evaluator,observer.principal(),now)?;
    if evaluator_controller==observer.controller_id() || evaluator.principal_id==decision.generator_id
        || evaluator_controller==&decision.generator_controller_id
        || evaluator.credential_chain_digest==decision.generator_credential_chain_digest
        || evaluator.signing_key_digest==decision.generator_signing_key_digest {
        return Err("actual snapshot Evaluator must be separate from Generator and Observer".into());
    }
    Ok(OriginalProof {observer,relation})
}
