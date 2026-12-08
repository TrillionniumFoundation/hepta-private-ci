//! Closed learned-program entry under the actual source and both Registry
//! permissions. Never run/wait for a child while holding these short fences.
use super::*;
use crate::research_learning_namespace::{PreparedReadoutDecisionAppendV1,PreparedResearchReadoutActionV1,ClaimedResearchReadoutProgramV1};
use crate::registered_software_process::HeldRegisteredSoftwareV1;
use codex_hepta_contracts::{VerifiedUseTokenWitnessV1,authority_lease::AuthorityLeaseError};

pub(crate) type ReadoutProgramPairReturnV1=Result<std::result::Result<(Result<()>,[VerifiedUseTokenWitnessV1;2]),AuthorityLeaseError>>;
pub(crate) struct ReadoutProgramSourceEntryV1<'a> {
    action:&'a PreparedResearchReadoutActionV1,pair:&'a [VerifiedUseTokenWitnessV1;2],current:&'a dyn Fn(u64)->Result<()>,
}
impl ReadoutProgramSourceEntryV1<'_> {
    pub(crate) fn require_action(&self,action:&PreparedResearchReadoutActionV1) -> Result<()> {
        if !std::ptr::eq(self.action,action) {return Err("FinalUse claim differs from the actual source-bound action".into());}Ok(())
    }
    pub(crate) fn recheck_final_time(&self,now:u64) -> Result<()> {
        if self.pair.iter().any(|w|now<w.verified_at_unix_ms) {return Err("actual FinalUse clock regressed after the joint source fence".into());}
        (self.current)(now)
    }
}
impl ReadoutSourceSessionLiveV2<'_, '_, '_, '_> {
    pub(crate) fn dispatch_research_program(&self,pending:&PreparedReadoutDecisionAppendV1<'_, '_>,
        claim:&mut ClaimedResearchReadoutProgramV1,worker:&mut HeldRegisteredSoftwareV1,captured:&mut Option<ReadoutProgramPairReturnV1>) -> Result<()> {
        if captured.is_some() {return Err("original joint program admission already returned; no retry".into());}
        let session=&self.sources.session;let provenance=&session.prepared.provenance;
        let action=claim.action().clone();pending.require_program_action(&action)?;claim.require_prepared()?;
        pending.require_actual_source(&provenance.owner.learning,&provenance.owner.clock,&session.original,
            provenance.artifact,provenance.model,provenance.freeze.receipt().snapshot.dataset_digest)?;
        pending.current_parent()?;
        provenance.owner.learning.try_with_writer(|writer| -> Result<()> {
            pending.require_roots()?;provenance.owner.learning.require_current_owner_roots()?;
            action.require_current_decision(writer)?;
            let cut=provenance.freeze.current_source_cut_v1(writer,provenance.owner.clock.now_unix_ms()?)?;
            let generator=action.admit_program_generator(writer,provenance.owner.clock.now_unix_ms()?)?;
            // Source bodies, current cut and native Dataset are locked. Only
            // immutable role/window checks follow the actual FinalUse clock;
            // neither Registry nor Memory is reentered inside either fence.
            let current=|now| -> Result<()> {
                self.entry.recheck_immutable_time(now)?;cut.recheck_current_time(now)?;
                session.recheck_issued_time(writer,now)?;generator.revalidate_current(writer.verifier(),now)?;
                pending.recheck_program_time(&action,now)
            };
            let returned=self.entry.dispatch_readout_model_v1(pending.model_permission(),&provenance.owner.clock,|pair| {
                claim.dispatch_from_source(&ReadoutProgramSourceEntryV1 {action:&action,pair,current:&current},worker)
            });
            *captured=Some(returned);
            let paired=captured.as_ref().ok_or("original joint admission absent")?.as_ref().map_err(|e|format!("source-pair preparation failed: {e}"))?
                .as_ref().map_err(|e|format!("actual joint Registry admission failed: {e}"))?;
            paired.0.as_ref().map_err(|e|format!("original FinalUse entry refused: {e}").into())
        })?
    }
}
