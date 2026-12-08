//! Closed alternatives for the existing numerical consumer: original current
//! grants or a newly signed, actually issued source session. No callback/hash
//! can be substituted for either owner-backed live scope.
use super::*;
use crate::registered_software_outcome::fresh::{RecordedFreshReadoutSourcesV1,RecordedFreshReadoutLiveV1,
    IssuedReadoutSourceSessionV2,ReadoutSourceSessionLiveV2,FreshGoalErrorUseV1,ReadoutNumericalSourceEntryV1};
use crate::current_artifact_replay_source::{CurrentArtifactReplayEntryV1,CurrentArtifactReplayOutcomeV1};

pub(super) enum Sources<'a,'parent,'namespace> {
    Original {sources:RecordedFreshReadoutSourcesV1,consumer:&'a FederationConsumerAccess},
    Session(&'a IssuedReadoutSourceSessionV2<'parent,'namespace>),
}
pub(super) enum Live<'a,'source,'entry,'parent,'namespace> {
    Original(&'a RecordedFreshReadoutLiveV1<'source,'entry>),
    Session(&'a ReadoutSourceSessionLiveV2<'source,'entry,'parent,'namespace>),
}
impl Sources<'_, '_, '_> {
    pub(super) fn require_candidate(&self,decoded:&DecodedFreshReadoutArtifactV1) -> Result<()> {
        let observed=match self {
            Self::Original {sources,..}=>(sources.artifact_digest(),sources.model_digest(),sources.native_dataset_digest()),
            Self::Session(sources)=>(sources.artifact_digest(),sources.model_digest(),sources.native_dataset_digest()),
        };
        if observed!=(decoded.digest(),decoded.readout_digest(),decoded.dataset_digest()?) {return Err("exact cold original source candidate required".into());}
        Ok(())
    }
    pub(super) fn preparation_elapsed_nanos(&self) -> u128 {
        match self {Self::Original {sources,..}=>sources.preparation_elapsed_nanos(),Self::Session(sources)=>sources.preparation_elapsed_nanos()}
    }
    pub(super) fn description(&self) -> serde_json::Value {
        match self {
            Self::Original {..}=>serde_json::json!({"mode":"original-current-Replay","historical_ttl_renewed":false}),
            Self::Session(sources)=> {
                let evidence=sources.original_evidence();
                serde_json::json!({"mode":"distinct-current-source-session","original_evidence_id":evidence.evidence_id.as_str(),
                    "fresh_signed_payload_sha256":evidence.payload_digest.to_string(),"fresh_issued_at_original_ms":evidence.issued_at,
                    "fresh_expires_at_original_ms":evidence.expires_at,"historical_ttl_renewed":false})
            }
        }
    }
    pub(super) async fn with_live<T>(&self,budget:SharedReplayConsumerBudgetV1,
        consume:impl FnOnce(Live<'_, '_, '_, '_, '_>)->T) -> Result<FreshGoalErrorUseV1<T>> {
        match self {
            Self::Original {sources,consumer}=>sources.with_live(consumer,budget,|live|consume(Live::Original(live))).await,
            Self::Session(sources)=> {
                let original=sources.with_live(budget,|live|consume(Live::Session(live))).await?;
                Ok(FreshGoalErrorUseV1 {outcome:original.outcome,dataset_postcheck:original.provenance_postcheck,
                    source_postcheck:original.memory_postcheck,elapsed_nanos:original.elapsed_nanos})
            }
        }
    }
}
impl Live<'_, '_, '_, '_, '_> {
    pub(super) fn check_current(&self) -> Result<()> {
        match self {Self::Original(live)=>live.check_current(),Self::Session(live)=>live.check_current()}
    }
    pub(super) fn with_numerical_source<T>(&self,consume:impl FnOnce(&ReadoutNumericalSourceEntryV1<'_>)->T) -> Result<T> {
        match self {Self::Original(live)=>live.with_numerical_source(consume),Self::Session(live)=>live.with_numerical_source(consume)}
    }
    pub(super) fn with_artifact<T>(&self,source:&mut CurrentArtifactReplaySourceV1,
        consume:impl FnOnce(&CurrentArtifactReplayEntryV1<'_>)->T) -> Result<CurrentArtifactReplayOutcomeV1<T>> {
        match self {Self::Original(live)=>live.with_artifact(source,consume),Self::Session(live)=>live.with_artifact(source,consume)}
    }
}
