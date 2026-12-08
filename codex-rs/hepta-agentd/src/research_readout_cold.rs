//! Full cold Artifact payload and actual source-current shadow use. Neither
//! the cold model nor its uncalibrated outputs authorize action selection.
use super::*;
use crate::{FrozenSoftwareFeaturesV1,RegisteredSoftwareOutcomeOwnerV1};
use crate::registered_software_outcome::fresh::DecodedFreshReadoutArtifactV1;
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use codex_hepta_memory::{FederationConsumerAccess,SharedReplayConsumerBudgetV1};

#[path="research_readout_ranking.rs"]
pub(crate) mod ranking;
use ranking::{NumericalUse,Score};
#[path="research_readout_behavior.rs"]
pub(crate) mod behavior;
#[path="research_readout_decision_plan.rs"]
pub(crate) mod decision_plan;
#[path="research_readout_decision_use.rs"]
pub(crate) mod decision_use;
#[path="research_readout_decision_scoring.rs"]
pub(crate) mod decision_scoring;
#[path="research_readout_decision_draw.rs"]
pub(crate) mod decision_draw;
#[path="research_readout_decision_material.rs"]
pub(crate) mod decision_material;
#[path="research_readout_decision_append.rs"]
pub(crate) mod decision_append;
#[path="research_readout_prediction_sources.rs"]
mod prediction_sources;
#[path="research_readout_session_shadow.rs"]
mod session_shadow;
#[cfg(target_os="linux")]
#[path="research_readout_program_entry.rs"]
mod program_entry;
#[cfg(target_os="linux")]
pub use program_entry::{ResearchReadoutSessionPredecessorV1,ResearchLearnedDecisionPlanV1,ResearchLearnedProgramResultV1,execute_research_learned_program_v1};

pub(crate) struct ResearchColdReadoutV1 {
    decoded:DecodedFreshReadoutArtifactV1,source:CurrentArtifactReplaySourceV1,
    root:ValidatedArtifactManifestV2,trained:ValidatedArtifactManifestV2,
    identity_sha256:String,load_elapsed_nanos:u128,
}
pub(crate) struct ResearchReadoutShadowV1 {report:serde_json::Value,completion:Result<()>,scores:Vec<Score>}
impl ResearchReadoutShadowV1 {
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    pub(crate) fn checked(&self) -> Result<()> {self.completion.as_ref().map(|_|()).map_err(|error|format!("original shadow result retained; current use refused: {error}").into())}
}

impl ResearchReadoutArtifactOwnerV1<'_> {
    /// Load complete immutable bytes using the real signed CURRENT receipt and
    /// independently retained floor. Final numerical use refreshes both owners.
    pub(crate) fn load_current_fresh_readout(&self) -> Result<ResearchColdReadoutV1> {
        let started=std::time::Instant::now();let now=self.current()?;
        let root=manifest::decode(&files::read(&self.data,"ROOT-MANIFEST.json",128*1024)?,now)?;
        let trained=manifest::decode(&files::read(&self.data,"TRAINED-MANIFEST.json",128*1024)?,now)?;
        if root.manifest.artifact_id!=self.identity.id("authored-readout-root")? || trained.manifest.artifact_id!=self.identity.id("fresh-readout-generation-2")?
            || root.manifest.bytes_digest.to_string()!=self.identity.readout_root {return Err("exact original research readout lineage required".into());}
        self.require_manifest_current(&root)?;self.require_manifest_current(&trained)?;
        let reader=ArtifactOwnerCurrentReaderV1::open_existing(&self.root,self.identity.trust()?,
            self.expected.current.as_ref().ok_or("independent CURRENT floor absent")?.native()?,self.current()?)?;
        let view=reader.current_registry_view(self.current()?)?;
        let now=self.current()?;reader.revalidate_current_registry_view(&view,now)?;self.owner.revalidate_current_registry_view(&view,now)?;
        let store=files::open_directory(&self.data,"store")?;
        let registries=files::open_directory(&store,"registries")?;let payloads=files::open_directory(&store,"payloads")?;
        let receipt=view.receipt();
        let load=|full:&ValidatedArtifactManifestV2| -> Result<LoadedPinnedCandidate> {
            let spec=PinnedCandidateSpec {registry_receipt:receipt,manifest:manifest::projection(full)};
            Ok(load_pinned_candidate(files::open_file(&registries,&format!("{}-{}.snapshot",receipt.head_digest,receipt.file_digest))?,
                files::open_file(&payloads,&format!("{}-{}.bin",full.manifest.artifact_id,full.manifest.bytes_digest))?,spec)?)
        };
        let original_root=load(&root)?;let loaded=load(&trained)?;
        let decoded=DecodedFreshReadoutArtifactV1::decode(loaded.bytes(),trained.manifest.bytes_digest)?;
        if original_root.bytes()!=decoded.root().payload() {return Err("cold derived model differs from the full published authored root bytes".into());}
        decoded.validate_lineage(&root,&trained)?;
        // The same actual owner view checks every complete predecessor and
        // inherited Dataset, after full payload interpretation has completed.
        ReadoutSourceParentV2::from_fresh_cold(self,&decoded,&root,&trained,&self.expected.identity_sha256)?;
        Ok(ResearchColdReadoutV1 {decoded,source:CurrentArtifactReplaySourceV1::new(reader,loaded),root,trained,
            identity_sha256:self.expected.identity_sha256.clone(),load_elapsed_nanos:started.elapsed().as_nanos()})
    }
}

impl ResearchColdReadoutV1 {
    /// A new source-session may verify original provenance after an old grant
    /// expires. This descriptor does not authorize use of the model itself.
    pub(crate) fn bind_original_source_parent<'a,'namespace>(&self,owner:&'a ResearchReadoutArtifactOwnerV1<'namespace>)
        -> Result<ReadoutSourceParentV2<'a,'namespace>> {
        ReadoutSourceParentV2::from_fresh_cold(owner,&self.decoded,&self.root,&self.trained,&self.identity_sha256)
    }
    /// Same original full parent, held by a host that will later publish a
    /// continuation. No owner borrow or numerical authority escapes this call.
    pub(crate) fn bind_managed_original_source_parent<'a,'namespace>(&self,owner:&'a std::cell::RefCell<ResearchReadoutArtifactOwnerV1<'namespace>>)
        -> Result<ReadoutSourceParentV2<'a,'namespace>> {
        ReadoutSourceParentV2::from_managed_fresh_cold(owner,&self.decoded,&self.root,&self.trained,&self.identity_sha256)
    }

    pub(crate) fn payload_digest(&self) -> Digest32 {self.decoded.digest()}
    pub(crate) fn readout_digest(&self) -> Digest32 {self.decoded.readout_digest()}
    pub(crate) fn native_dataset_digest(&self) -> Result<Digest32> {self.decoded.dataset_digest()}
    pub(crate) fn manifest_digest(&self) -> Digest32 {self.trained.manifest_digest}

    pub(crate) async fn predict_current(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,outcomes:&Arc<RegisteredSoftwareOutcomeOwnerV1>,
        consumer:&FederationConsumerAccess,features:&FrozenSoftwareFeaturesV1,budget:SharedReplayConsumerBudgetV1) -> Result<ResearchReadoutShadowV1> {
        self.predict_with_use(owner,outcomes,consumer,features,budget,&NumericalUse::Shadow).await
    }

    async fn predict_with_use(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,outcomes:&Arc<RegisteredSoftwareOutcomeOwnerV1>,
        consumer:&FederationConsumerAccess,features:&FrozenSoftwareFeaturesV1,budget:SharedReplayConsumerBudgetV1,numerical_use:&NumericalUse<'_>) -> Result<ResearchReadoutShadowV1> {
        let started=std::time::Instant::now();
        if features.basis()!=self.decoded.root().basis() {return Err("next software task uses another frozen encoder basis".into());}
        let sources=outcomes.prepare_recorded_readout_sources(&self.decoded,consumer).await?;
        self.predict_with_sources(owner,features,budget,numerical_use,prediction_sources::Sources::Original {sources,consumer},started).await
    }

    pub(crate) async fn predict_current_session(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,
        session:&crate::registered_software_outcome::fresh::IssuedReadoutSourceSessionV2<'_, '_>,
        features:&FrozenSoftwareFeaturesV1,budget:SharedReplayConsumerBudgetV1) -> Result<ResearchReadoutShadowV1> {
        self.predict_with_sources(owner,features,budget,&NumericalUse::Shadow,prediction_sources::Sources::Session(session),std::time::Instant::now()).await
    }

    async fn predict_with_sources(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,features:&FrozenSoftwareFeaturesV1,
        budget:SharedReplayConsumerBudgetV1,numerical_use:&NumericalUse<'_>,sources:prediction_sources::Sources<'_, '_, '_>,
        started:std::time::Instant) -> Result<ResearchReadoutShadowV1> {
        if features.basis()!=self.decoded.root().basis() {return Err("next software task uses another frozen encoder basis".into());}
        sources.require_candidate(&self.decoded)?;
        // Split immutable material from the mutable current reader, without
        // constructing a new model/material capability from copied wire hashes.
        let Self {decoded,source,root,trained,identity_sha256,load_elapsed_nanos}=self;
        let original=sources.with_live(budget,|live| -> Result<_> {
            let artifact=live.with_artifact(source,|entry| -> Result<_> {
                let check=|| -> Result<()> {
                    live.check_current()?;owner.current()?;numerical_use.check_current()?;
                    let observed=entry.current_observation_for_owner(&owner.owner)?;let now=observed.observed_at().0/1000;
                    let withdrawal_head=owner.owner.withdrawal_registry().head_digest();
                    if *identity_sha256!=owner.expected.identity_sha256 || entry.payload()!=decoded.payload() || entry.spec().manifest!=manifest::projection(trained) {
                        return Err("cold candidate differs at actual numerical use".into());
                    }
                    for full in [&*root,&*trained] {
                        if owner.owner.withdrawal_registry().admit_manifest(full.manifest.clone(),now)?!=*full
                            || owner.owner.registry().manifest(&full.manifest.artifact_id)!=Some(&manifest::projection(full))
                            || !owner.owner.registry().is_eligible(&full.manifest.artifact_id) {return Err("actual current ancestor or source withdrawal differs".into());}
                    }
                    let after=entry.current_observation_for_owner(&owner.owner)?;let fresh=after.observed_at().0/1000;
                    if after.receipt()!=observed.receipt() || after.trust_digest()!=observed.trust_digest()
                        || after.witness_digest()!=observed.witness_digest() || owner.owner.withdrawal_registry().head_digest()!=withdrawal_head
                        || [&*root,&*trained].iter().any(|full|fresh<full.manifest.created_at || fresh>full.manifest.expires_at) {
                        return Err("readout CURRENT or ancestor time changed during full numerical-source verification".into());
                    }Ok(())
                };
                check()?;let numerical_started=std::time::Instant::now();let mut values=Vec::new();
                let numerical:Result<()>=(|| {
                    for activation in features.activations() {
                        let value=live.with_numerical_source(|source_entry|numerical_use.compute_with_source(source_entry,|| {
                            // Run after ModelUse waits, before the final time.
                            // Neither root check reenters the held writer.
                            owner.namespace.roots.current()?;owner.roots.current()
                        },|fresh| -> Result<f64> {
                            let now=fresh/1000;let head=owner.expected.current.as_ref().ok_or("original current head absent")?;
                            if owner.fenced.get() || fresh<owner.namespace.identity.issued_at_unix_ms || fresh>owner.namespace.identity.expires_at_unix_ms
                                || now<owner.identity.issued_at || now>owner.identity.expires_at || now<head.issued_at || now>head.expires_at
                                || [&*root,&*trained].iter().any(|full|now<full.manifest.created_at || now>full.manifest.expires_at) {
                                return Err("readout authority or ancestor expired before actual numerical entry".into());
                            }
                            decoded.estimate_uncalibrated_goal_error(activation.values())
                        }))??;
                        values.push(Score {candidate_id:activation.candidate_id().into(),evidence_sha256:activation.evidence_digest().to_string(),
                            feature_operation:activation.feature_operation_id().into(),feature_f32le_sha256:activation.tensor_digest().to_string(),
                            authored_baseline:0.5,new_uncalibrated_goal_error:value,qualified_upper_risk:None});
                    }Ok(())
                })();
                let numerical_nanos=numerical_started.elapsed().as_nanos();let postcheck=check();
                Ok((values,numerical,postcheck,numerical_nanos))
            })?;
            Ok((artifact.outcome,artifact.source_postcheck,artifact.cost))
        }).await?;
        let (returned,artifact_postcheck,cost)=original.outcome?;
        let (values,numerical,numerical_postcheck,numerical_nanos)=returned?;
        let completion=(|| -> Result<()> {
            for (name,checked) in [("numeric",&numerical),("numerical source",&numerical_postcheck),
                ("Dataset",&original.dataset_postcheck),("Memory",&original.source_postcheck)] {
                if let Err(error)=checked {return Err(format!("original {name} failed: {error}").into());}
            }
            artifact_postcheck.as_ref().map_err(|error|format!("original Artifact postcheck failed: {error}"))?;Ok(())
        })();
        let completed_dot_products=values.len();
        let decision_use=matches!(numerical_use,NumericalUse::Decision(_));
        let mut report=serde_json::json!({"schema":"hepta.actual-cold-native-readout-next-software-shadow.v1","status":if completion.is_ok(){"CURRENT_SHADOW_RETURN"}else{"ORIGINAL_RETAINED_USE_REFUSED"},
            "artifact_payload_sha256":decoded.digest().to_string(),"readout_sha256":decoded.readout_digest().to_string(),"full_manifest_sha256":trained.manifest_digest.to_string(),
            "native_dataset_sha256":decoded.dataset_digest()?.to_string(),"feature_source_sha256":features.source_digest().to_string(),"next_task_run_id":features.request().request_id,
            "source_use":sources.description(),
            "returned_values":&values,"numerical_use":numerical_use.description(),"numerical_error":numerical.err().map(|e|e.to_string()),"numerical_postcheck_error":numerical_postcheck.err().map(|e|e.to_string()),
            "dataset_postcheck_error":original.dataset_postcheck.err().map(|e|e.to_string()),"memory_postcheck_error":original.source_postcheck.err().map(|e|e.to_string()),
            "artifact_postcheck_error":artifact_postcheck.err().map(|e|e.to_string()),"actual_source_preparation_nanos":sources.preparation_elapsed_nanos(),
            "actual_live_scope_nanos":original.elapsed_nanos,"artifact_checks":cost,"numerical_nanos":numerical_nanos,
            "completed_dot_products":completed_dot_products,"completed_logit_multiply_accumulates":completed_dot_products*1024,"load_elapsed_nanos":*load_elapsed_nanos,
            "total_shadow_elapsed_nanos":started.elapsed().as_nanos(),"training_steps":0,"new_encoder_forwards_in_this_consumer":0,
            "target_visibility":"prediction returned before next task actual program outcome","qualified_risk":null,"selected_action_changed":false,"adoption":"NO_ADOPTION"});
        if decision_use {
            report["schema"]=serde_json::json!("hepta.actual-cold-native-readout-research-decision-scores.v1");
            if completion.is_ok() {report["status"]=serde_json::json!("CURRENT_RESEARCH_DECISION_SCORES");}
            let total=report.as_object_mut().and_then(|v|v.remove("total_shadow_elapsed_nanos"));
            report["total_score_elapsed_nanos"]=total.unwrap_or(serde_json::Value::Null);
        }
        Ok(ResearchReadoutShadowV1 {report,completion,scores:values})
    }
}
