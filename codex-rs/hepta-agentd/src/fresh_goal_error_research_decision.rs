//! Closed source-use admission of the new learned-research Decision. Lock order
//! is actual Memory scope -> actual learning writer -> ModelUse consumer. The
//! Registry releases its mutex before that consumer. No custody lock reentry.
use super::*;
use crate::research_learning_namespace::PreparedReadoutDecisionAppendV1;
use codex_hepta_learning_ledger::{LedgerWriter,ProductionDecisionV2,SignedLearningEvidenceV1,AuthenticatedPrincipalV1,
    LearningEvidenceRoleV1,AppendReceipt,AppendDisposition,ProductionLedgerError,HistoricalAppendReceiptV1,
    HistoricalAppendStateV1,decision_signing_payload_v2};
use crate::NativeTerminalDecisionV1;

pub(crate) struct ReadoutDecisionSourceEntryV1<'a> {writer:&'a mut LedgerWriter,now:u64,predecessor:Digest32}
pub(crate) struct OriginalReadoutDecisionAppendV1 {
    original:NativeTerminalDecisionV1,returned:std::result::Result<AppendReceipt,ProductionLedgerError>,now:u64,
    history:std::result::Result<Option<HistoricalAppendReceiptV1>,ProductionLedgerError>,
    active_binding:std::result::Result<(),ProductionLedgerError>,
}
impl ReadoutSourceSessionLiveV2<'_, '_, '_, '_> {
    /// This is an actual append, not a generic writer callback or a grant made
    /// from caller timestamps. The outer caller must retain every postcheck.
    pub(crate) fn append_research_decision(&self,pending:&PreparedReadoutDecisionAppendV1<'_, '_>,
        captured:&mut Option<OriginalReadoutDecisionAppendV1>) -> Result<()> {
        if captured.is_some() {return Err("an actual original append already returned; never retry".into());}
        let session=&self.sources.session;let provenance=&session.prepared.provenance;
        pending.require_actual_source(&provenance.owner.learning,&provenance.owner.clock,&session.original,
            provenance.artifact,provenance.model,provenance.freeze.receipt().snapshot.dataset_digest)?;
        pending.current_parent()?;
        provenance.owner.learning.try_with_writer(|writer| -> Result<()> {
            let predecessor=writer.snapshot()?.head_digest;
            pending.record_intent(predecessor)?;
            pending.with_model_admission(|| {
                pending.require_roots()?;provenance.owner.learning.require_current_owner_roots()?;
                let fresh={
                    let cut=provenance.freeze.current_source_cut_v1(writer,provenance.owner.clock.now_unix_ms()?)?;
                    let fresh=self.entry.final_current_unix_milliseconds()?.0;
                    cut.recheck_current_time(fresh)?;session.recheck_issued_time(writer,fresh)?;fresh
                }; // Drop the immutable cut borrow, retain the same writer lock.
                pending.consume_actual_entry(ReadoutDecisionSourceEntryV1 {writer,now:fresh,predecessor},captured)
            })
        })?
    }
}
impl ReadoutDecisionSourceEntryV1<'_> {
    pub(crate) fn timestamp(&self) -> u64 {self.now}
    pub(crate) fn verify_generator(&self,decision:&ProductionDecisionV2,evidence:&SignedLearningEvidenceV1) -> Result<AuthenticatedPrincipalV1> {
        Ok(self.writer.verifier().verify(LearningEvidenceRoleV1::Generator,evidence,
            &decision_signing_payload_v2(decision)?,self.now)?.principal().clone())
    }
    pub(crate) fn capture(self,decision:&ProductionDecisionV2,evidence:&SignedLearningEvidenceV1,
        captured:&mut Option<OriginalReadoutDecisionAppendV1>) -> Result<()> {
        if captured.is_some() {return Err("original append cannot be replaced".into());}
        let original=NativeTerminalDecisionV1 {predecessor:self.predecessor,decision:decision.clone(),evidence:evidence.clone()};
        let returned=self.writer.append_decision(self.predecessor,decision.clone(),evidence,self.now);
        // Even an Err can mean a committed record with an unavailable ACK. The
        // actual Result is captured before the first readback or archive call.
        *captured=Some(OriginalReadoutDecisionAppendV1 {original,returned,now:self.now,
            history:Err(ProductionLedgerError::Binding("historical readback not attempted")),
            active_binding:Err(ProductionLedgerError::Binding("active readback not attempted"))});
        let saved=captured.as_mut().ok_or("actual original append capture missing")?;
        saved.history=self.writer.historical_decision_receipt(self.predecessor,decision,evidence);
        saved.active_binding=self.writer.verify_active_decision_binding(&decision.record_id,&decision.episode_id);
        Ok(())
    }
}
fn receipt(value:&AppendReceipt) -> serde_json::Value {serde_json::json!({
    "disposition":format!("{:?}",value.disposition),"sequence":value.sequence.get(),
    "event_sha256":value.event_digest.to_string(),"chain_sha256":value.chain_digest.to_string()
})}
impl OriginalReadoutDecisionAppendV1 {
    /// Historical original and readback only. No current Decision/FinalUse or
    /// source permission can be reconstructed from this returned descriptor.
    pub(crate) fn checked_original(&self) -> Result<()> {
        let actual=self.returned.as_ref().map_err(|e|format!("original append failed or is indeterminate; original retained: {e}"))?;
        let history=self.history.as_ref().map_err(|e|format!("original ACK readback failed: {e}"))?.as_ref().ok_or("original Decision absent")?;
        if actual.disposition!=AppendDisposition::Appended || history.state!=HistoricalAppendStateV1::WitnessAcknowledged
            || (actual.sequence,actual.event_digest,actual.chain_digest)!=(history.append.sequence,history.append.event_digest,history.append.chain_digest) {
            return Err("a fresh append and its exact independently acknowledged original are required".into());
        }
        self.active_binding.as_ref().map_err(|e|format!("original active Decision binding failed: {e}"))?;Ok(())
    }
    pub(crate) fn original(&self) -> &NativeTerminalDecisionV1 {&self.original}
    pub(crate) fn acknowledged_history(&self) -> Result<&HistoricalAppendReceiptV1> {
        self.checked_original()?;
        self.history.as_ref().map_err(|e|format!("original history unavailable: {e}"))?.as_ref().ok_or_else(||"original history absent".into())
    }
    pub(crate) fn report(&self) -> serde_json::Value {serde_json::json!({
        "schema":"hepta.research-readout.actual-Decision-append-return.v1","actual_admission_original_unix_ms":self.now,
        "record_id":self.original.decision.record_id.as_str(),"run_id":self.original.decision.episode_id.as_str(),
        "predecessor_sha256":self.original.predecessor.to_string(),"selected_candidate":self.original.decision.selected_candidate_id.as_str(),
        "actual_selected_mu_q32":self.original.decision.selected_propensity.raw(),"original_append":self.returned.as_ref().ok().map(receipt),
        "append_error":self.returned.as_ref().err().map(ToString::to_string),"dispatch_attempted":true,"error_can_be_indeterminate":true,
        "history":self.history.as_ref().ok().and_then(Option::as_ref).map(|h|serde_json::json!({
            "state":format!("{:?}",h.state),"ledger_binding_sha256":h.ledger_binding_digest.to_string(),"append":receipt(&h.append),
            "witness_sequence":h.witness.anchor.sequence,"witness_chain_sha256":h.witness.anchor.chain_digest.to_string(),
            "witness_segment":h.witness.segment,"witness_sealed":h.witness.sealed})),
        "history_error":self.history.as_ref().err().map(ToString::to_string),
        "active_readback_error":self.active_binding.as_ref().err().map(ToString::to_string),
        "effect_authority":false,"automatic_retry":false,"qualified_risk":null,"adoption":"NO_ADOPTION"
    })}
}

#[cfg(test)]
#[path="research_readout_decision_append_test_support.rs"]
mod test_support;
