//! Same actual cold numerical consumer under an explicitly NEW source session.
//! Returned signatures/grants remain in the report on any subsequent failure.
use super::*;
use crate::ResearchReadoutSourceSessionPlanV2;

impl ResearchColdReadoutV1 {
    /// A distinct gen3 source authorization over the exact actual cold gen2
    /// parent. The original predecessor is historical; actual SQL still must
    /// accept its latest revision before the returned preparation can be used.
    pub(crate) async fn prepare_continued_source_session_v3<'a,'namespace>(&self,
        owner:&'a std::cell::RefCell<ResearchReadoutArtifactOwnerV1<'namespace>>,
        outcomes:&Arc<RegisteredSoftwareOutcomeOwnerV1>,memory:&ResearchReadoutMemoryV1,
        prior:&crate::registered_software_outcome::fresh::ReadoutSourceSessionRecoveryPinsV2,
        plan:&ResearchReadoutSourceSessionPlanV2)
        -> Result<crate::registered_software_outcome::fresh::PreparedReadoutSourceSessionV2<'a,'namespace>> {
        let parent=self.bind_managed_original_source_parent(owner)?;
        outcomes.prepare_readout_source_successor_v3(&self.decoded,parent,memory,prior,
            StableId::new(&plan.session_id)?,plan.maximum_lifetime_seconds).await
    }

    pub(crate) async fn predict_in_new_source_session(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,
        outcomes:&Arc<RegisteredSoftwareOutcomeOwnerV1>,memory:&ResearchReadoutMemoryV1,
        features:&FrozenSoftwareFeaturesV1,budget:SharedReplayConsumerBudgetV1,plan:&ResearchReadoutSourceSessionPlanV2)
        -> Result<ResearchReadoutShadowV1> {
        let started=std::time::Instant::now();
        let parent=self.bind_original_source_parent(owner)?;
        let prepared=outcomes.prepare_readout_source_session_v2(&self.decoded,parent,memory,
            StableId::new(&plan.session_id)?,plan.maximum_lifetime_seconds).await?;
        let preparation_nanos=prepared.preparation_nanos();
        let evaluator=owner.namespace.readout_source_evaluator(plan.maximum_lifetime_seconds.checked_mul(1000).ok_or("source signature lifetime overflow")?)?;
        let signed=evaluator.authorize(prepared)?;
        // Everything after this real signature is captured, including refused
        // admission and partially returned source-policy writes.
        let mut authorization=serde_json::json!({"schema":"hepta.normal-readout.new-source-session-attempt.v2","session_id":plan.session_id,
            "complete_original_signing_bytes":signed.original.signing_bytes(),"original_signature":signed.original.signature.to_vec(),
            "original_evidence_id":signed.original.evidence_id.as_str(),"fresh_payload_sha256":signed.original.payload_digest.to_string(),
            "preparation_elapsed_nanos":preparation_nanos,"signature_elapsed_nanos":signed.elapsed_nanos,
            "signature_archive_error":signed.original_archive.as_ref().err().map(ToString::to_string),
            "signature_admission_error":signed.admission.as_ref().err().map(ToString::to_string),"grant_batch":null,"numerical_consumer_submitted":false,
            "historical_signatures_or_policies_renewed":false,"model_update_authorized":false,"adoption":"NO_ADOPTION"});
        let returned:Result<ResearchReadoutShadowV1>=async {
            signed.original_archive?;
            let signed=signed.admission?;
            let issued=signed.issue_replay().await?;
            authorization["grant_batch"]=issued.original_return.clone();
            authorization["grant_archive_error"]=serde_json::json!(issued.original_archive.as_ref().err().map(ToString::to_string));
            authorization["grant_admission_error"]=serde_json::json!(issued.admission.as_ref().err().map(ToString::to_string));
            issued.original_archive?;
            let issued=issued.admission?;
            authorization["numerical_consumer_submitted"]=serde_json::json!(true);
            self.predict_current_session(owner,&issued,features,budget).await
        }.await;
        authorization["complete_attempt_elapsed_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        match returned {
            Ok(mut numerical)=> {numerical.report["new_source_session"]=authorization;Ok(numerical)}
            Err(error)=> {
                let report=serde_json::json!({"schema":"hepta.actual-cold-native-readout-next-software-shadow.v1",
                    "status":"SOURCE_SESSION_OR_NUMERICAL_ENTRY_REFUSED","artifact_payload_sha256":self.decoded.digest().to_string(),
                    "readout_sha256":self.decoded.readout_digest().to_string(),"new_source_session":authorization,
                    "error":error.to_string(),"completed_dot_products":null,"training_steps":0,"qualified_risk":null,
                    "selected_action_changed":false,"adoption":"NO_ADOPTION"});
                Ok(ResearchReadoutShadowV1 {report,completion:Err(error),scores:Vec::new()})
            }
        }
    }
}
