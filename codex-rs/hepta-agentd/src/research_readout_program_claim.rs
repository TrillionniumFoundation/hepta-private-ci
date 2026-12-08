//! Exactly one durable claim and one short dispatch, retaining the actual
//! kernel returns before any archive or source postcheck. No retry constructor.
use super::*;
use crate::registered_software_outcome::fresh::ReadoutProgramSourceEntryV1;
use crate::registered_software_process::HeldRegisteredSoftwareV1;
use codex_hepta_contracts::{FinalUseError,VerifiedUseToken,VerifiedUseTokenWitnessV1,claim_final_use,dispatch_final_use_with_witness};

type DispatchReturn=std::result::Result<(Result<()>,VerifiedUseTokenWitnessV1),FinalUseError>;
pub(crate) struct ClaimedResearchReadoutProgramV1 {
    grant:ResearchLearnedEffectGrantAttemptV1,token:Option<VerifiedUseToken>,
    claim:Option<std::result::Result<[u8;32],FinalUseError>>,preparation:Result<()>,
    claim_archive:Result<()>,dispatch:Option<DispatchReturn>,claim_elapsed_nanos:u128,
}
impl ResearchLearnedEffectGrantAttemptV1 {
    /// Runs before entering source/Registry/writer fences. Even a failed claim
    /// can be indeterminate; this consumed object never tries a replacement.
    pub(crate) fn claim_once(self) -> ClaimedResearchReadoutProgramV1 {
        let started=std::time::Instant::now();let mut token=None;let mut claim=None;
        let preparation=(|| -> Result<()> {
            self.require_preclaim_current()?;
            files::write_new(&self.issuer.custody,"CLAIM-INTENT.json",&serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.learned-research-final-use-claim-intent.v1","binding":self.action().binding(),
                "original_grant":self.checked_original()?,"status":"PENDING; no retry"}))?)?;
            let returned=claim_final_use(self.authority(),self.checked_original()?,self.action().binding());
            // Move the real opaque capability, retaining the actual return's
            // status/witness even if the immediately following archive fails.
            claim=Some(match returned {Ok(value)=>{let sha=value.witness_sha256();token=Some(value);Ok(sha)},Err(error)=>Err(error)});
            Ok(())
        })();
        let claim_archive=(|| -> Result<()> {
            files::write_new(&self.issuer.custody,"CLAIM-RETURN.json",&serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.learned-research-final-use-claim-return.v1",
                "actual_claim_returned":claim.is_some(),"original_claim_witness_sha256":claim.as_ref().and_then(|v|v.as_ref().ok()).map(|v|Digest32::from_array(*v).to_string()),
                "original_claim_error":claim.as_ref().and_then(|v|v.as_ref().err()).map(ToString::to_string),
                "preparation_error":preparation.as_ref().err().map(ToString::to_string),
                "elapsed_before_archive_nanos":started.elapsed().as_nanos(),"automatic_retry":false}))?)?;Ok(())
        })();
        ClaimedResearchReadoutProgramV1 {grant:self,token,claim,preparation,claim_archive,dispatch:None,claim_elapsed_nanos:started.elapsed().as_nanos()}
    }
}
impl ClaimedResearchReadoutProgramV1 {
    pub(crate) fn action(&self) -> &Arc<PreparedResearchReadoutActionV1> {self.grant.action()}
    pub(crate) fn original_grant(&self) -> Option<&SignedFinalUseGrant> {self.grant.original_signed_grant()}
    pub(crate) fn require_prepared(&self) -> Result<()> {
        self.preparation.as_ref().map_err(|e|format!("original claim preparation failed: {e}"))?;
        self.claim_archive.as_ref().map_err(|e|format!("original claim archive failed: {e}"))?;
        self.claim.as_ref().ok_or("original claim never returned")?.as_ref().map_err(|e|format!("original claim failed or is indeterminate: {e}"))?;
        if self.token.is_none() || self.dispatch.is_some() {return Err("original claim is unavailable or already consumed".into());}Ok(())
    }
    /// The only caller holds actual Memory/SQLite/ledger exclusions and the
    /// joint Memory-owner/ModelUse Registry fence. Only pure checks and one
    /// nonblocking 65-byte header write execute under the final effect mutex.
    pub(crate) fn dispatch_from_source(&mut self,source:&ReadoutProgramSourceEntryV1<'_>,worker:&mut HeldRegisteredSoftwareV1) -> Result<()> {
        self.require_prepared()?;worker.require_prepared()?;
        source.require_action(self.action())?;
        let token=self.token.take().ok_or("original claim already consumed")?;
        let binding=self.grant.action().binding();
        let returned=dispatch_final_use_with_witness(self.grant.authority(),token,binding,|witness| -> Result<()> {
            source.recheck_final_time(witness.verified_at_unix_ms)?;
            worker.release_from_entry(&ResearchProgramDispatchEntryV1 {binding,witness})
        });
        // Includes the real dispatch witness when the callback itself failed.
        self.dispatch=Some(returned);self.checked_dispatch()
    }
    pub(crate) fn checked_dispatch(&self) -> Result<()> {
        let (returned,_)=self.dispatch.as_ref().ok_or("no actual FinalUse dispatch returned")?.as_ref()
            .map_err(|e|format!("original FinalUse dispatch refused: {e}"))?;
        returned.as_ref().map_err(|e|format!("original bounded program release failed: {e}").into())
    }
    pub(crate) fn report(&self) -> serde_json::Value {serde_json::json!({
        "schema":"hepta.learned-research-final-use-originals.v1","original_issue":self.grant.report(),
        "original_signed_grant":self.original_grant(),"claim_returned":self.claim.is_some(),
        "original_claim_witness_sha256":self.claim.as_ref().and_then(|v|v.as_ref().ok()).map(|v|Digest32::from_array(*v).to_string()),
        "claim_error":self.claim.as_ref().and_then(|v|v.as_ref().err()).map(ToString::to_string),
        "claim_preparation_error":self.preparation.as_ref().err().map(ToString::to_string),
        "claim_archive_error":self.claim_archive.as_ref().err().map(ToString::to_string),"claim_elapsed_nanos":self.claim_elapsed_nanos,
        "actual_dispatch_returned":self.dispatch.is_some(),"dispatch_error":self.dispatch.as_ref().and_then(|v|v.as_ref().err()).map(ToString::to_string),
        "original_dispatch_witness":self.dispatch.as_ref().and_then(|v|v.as_ref().ok()).map(|v|&v.1),
        "original_release_error":self.dispatch.as_ref().and_then(|v|v.as_ref().ok()).and_then(|v|v.0.as_ref().err()).map(ToString::to_string),
        "automatic_retry":false,"qualified_risk":null,"adoption":"NO_ADOPTION"
    })}
}
