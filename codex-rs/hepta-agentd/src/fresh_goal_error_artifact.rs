//! A complete fresh readout and original training sources. Only a successful
//! actual capture inside its original live source scope can prepare publication.
use super::*;
use crate::{AuthoredGoalErrorRootPinsV1,cell_semantic_process::read_pinned};
use codex_hepta_learning_artifacts::{ArtifactKind,LearningArtifactManifestV2,ProvenanceModeV1,ValidatedArtifactManifestV2,validate_artifact_manifest_v2};
use codex_hepta_memory::{FederationConsumerAccess,SharedReplayConsumerBudgetV1};
use codex_hepta_types::{Generation,StableId};
use std::collections::BTreeMap;

pub(crate) const BUNDLE_PROFILE:&str="hepta.fresh-readout.complete-native-training-artifact.v1";
/// Descriptive decoded bytes. This value is not a Current source or selection.
pub(crate) struct DecodedFreshReadoutArtifactV1 {
    pub(super) model:FreshGoalErrorReadoutV1,pub(super) files:BTreeMap<&'static str,Vec<u8>>,
    pub(super) original_return:Vec<u8>,payload:Vec<u8>,
}
impl DecodedFreshReadoutArtifactV1 {
    pub(crate) fn original_readout_bytes(&self) -> &[u8] {self.model.payload()}
    pub(crate) fn decode(bytes:&[u8],expected:Digest32) -> Result<Self> {
        if bytes.len()>32*1024*1024 || Digest32::of_bytes(bytes)!=expected {return Err("full bounded native readout artifact required".into());}
        let mut tail=bytes.strip_prefix(BUNDLE_PROFILE.as_bytes()).ok_or("fresh native readout Artifact profile differs")?;
        let mut parts=Vec::new();
        for _ in 0..=super::recovery::FILES.len() {
            let len=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("native artifact frame absent")?.try_into()?))?;
            tail=&tail[8..];parts.push(tail.get(..len).ok_or("native artifact frame incomplete")?.to_vec());tail=&tail[len..];
        }
        if !tail.is_empty() {return Err("native readout Artifact has extra bytes".into());}
        let original_return=parts.remove(0);
        let files=super::recovery::FILES.into_iter().zip(parts).collect::<BTreeMap<_,_>>();
        let (model,report)=super::recovery::decode_original_files(&original_return,&files)?;
        for name in ["numerical_error","model_postcheck_error","dataset_postcheck_error","source_postcheck_error"] {
            if !report[name].is_null() {return Err("a failed original fit remains unavailable as a candidate".into());}
        }
        Ok(Self {model,files,original_return,payload:bytes.to_vec()})
    }
    pub(crate) fn root(&self) -> &AuthoredGoalErrorRootV1 {&self.model.root}
    pub(crate) fn payload(&self) -> &[u8] {&self.payload}
    pub(crate) fn digest(&self) -> Digest32 {Digest32::of_bytes(&self.payload)}
}

/// Private construction keeps an externally decoded bundle from entering the
/// new publication route as if this process had actually performed the fit.
pub(crate) struct FreshReadoutArtifactMaterialV1 {decoded:DecodedFreshReadoutArtifactV1}
impl FreshGoalErrorTrainingCaptureV1 {
    /// Reuse only this actual attempt's original opaque grants. The callback
    /// obtains current sources, never another ModelUpdate permission.
    pub(crate) async fn with_original_publication_sources<T>(&self,dataset:&FreshGoalErrorDatasetV1,consumer:&FederationConsumerAccess,
        budget:SharedReplayConsumerBudgetV1,consume:impl FnOnce(&FreshGoalErrorLiveV1<'_, '_>)->T) -> Result<FreshGoalErrorUseV1<T>> {
        let model=self.checked_original()?;
        if model.root!=dataset.root || model.metadata.dataset!=dataset.digest.to_string() || model.metadata.native_dataset!=dataset.frozen.snapshot.dataset_digest.to_string() {
            return Err("publication scope differs from the actual original fit sources".into());
        }
        dataset.with_live(consumer,&self.uses,budget,consume).await
    }

    pub(crate) async fn prepare_artifact(&self,dataset:&FreshGoalErrorDatasetV1,consumer:&FederationConsumerAccess,
        budget:SharedReplayConsumerBudgetV1) -> Result<FreshReadoutArtifactMaterialV1> {
        let actual=self.checked_original()?;
        if actual.root!=dataset.root || actual.metadata.dataset!=dataset.digest.to_string() || actual.metadata.native_dataset!=dataset.frozen.snapshot.dataset_digest.to_string() {
            return Err("actual fresh fit differs from its original Dataset".into());
        }
        let admitted=dataset.with_live(consumer,&self.uses,budget,|live| -> Result<_> {
            live.check_current()?;
            let returned=read_pinned(&self.directory.join("ORIGINAL-RETURN.json"),self.archive_digest().ok_or("original return archive absent")?,128*1024)?;
            let report:serde_json::Value=serde_json::from_slice(&returned)?;
            let mut payload=BUNDLE_PROFILE.as_bytes().to_vec();
            payload.extend_from_slice(&(returned.len() as u64).to_le_bytes());payload.extend_from_slice(&returned);
            for name in super::recovery::FILES {
                let bytes=read_pinned(&self.directory.join(name),report["original_files"][name].as_str().ok_or("original source pin absent")?.parse()?,16*1024*1024)?;
                payload.extend_from_slice(&(bytes.len() as u64).to_le_bytes());payload.extend_from_slice(&bytes);
            }
            let decoded=DecodedFreshReadoutArtifactV1::decode(&payload,Digest32::of_bytes(&payload))?;
            if decoded.model.payload()!=actual.payload() || decoded.files["COMPLETE-SOURCES.bin"]!=dataset.complete_sources()
                || decoded.files["NATIVE-DATASET-FREEZE.json"]!=dataset.original_freeze {return Err("original complete fit sources differ".into());}
            live.check_current()?;Ok(FreshReadoutArtifactMaterialV1 {decoded})
        }).await?;
        admitted.dataset_postcheck?;admitted.source_postcheck?;admitted.outcome
    }
}
impl FreshReadoutArtifactMaterialV1 {
    pub(crate) fn root(&self) -> &AuthoredGoalErrorRootV1 {self.decoded.root()}
    pub(crate) fn payload(&self) -> &[u8] {self.decoded.payload()}
    pub(crate) fn digest(&self) -> Digest32 {self.decoded.digest()}
    pub(crate) fn readout_digest(&self) -> Digest32 {self.decoded.model.digest()}
    pub(crate) fn dataset_digest(&self) -> Result<Digest32> {Ok(self.decoded.model.metadata.native_dataset.parse()?)}
    pub(crate) fn root_manifest(&self,id:StableId,producer:StableId,created:u64,expires:u64) -> Result<LearningArtifactManifestV2> {
        self.decoded.root_manifest(id,producer,created,expires)
    }
    pub(crate) fn derived_manifest(&self,parent:&ValidatedArtifactManifestV2,id:StableId,producer:StableId,created:u64,expires:u64) -> Result<LearningArtifactManifestV2> {
        self.decoded.derived_manifest(parent,id,producer,created,expires)
    }
}
impl DecodedFreshReadoutArtifactV1 {
    pub(crate) fn readout_digest(&self) -> Digest32 {self.model.digest()}
    pub(crate) fn dataset_digest(&self) -> Result<Digest32> {Ok(self.model.metadata.native_dataset.parse()?)}
    pub(crate) fn estimate_uncalibrated_goal_error(&self,features:&[f32]) -> Result<f64> {self.model.estimate_uncalibrated_goal_error(features)}
    /// Full descriptive equality only. Actual signed CURRENT/withdrawals and
    /// original Memory/native Dataset authority are required by the consumer.
    pub(crate) fn validate_lineage(&self,parent:&ValidatedArtifactManifestV2,trained:&ValidatedArtifactManifestV2) -> Result<()> {
        let m=&trained.manifest;
        if self.derived_manifest(parent,m.artifact_id.clone(),m.producer_id.clone(),m.created_at,m.expires_at)?!=*m {
            return Err("full cold readout manifest differs from original complete training bytes".into());
        }Ok(())
    }
    fn root_manifest(&self,id:StableId,producer:StableId,created:u64,expires:u64) -> Result<LearningArtifactManifestV2> {
        let runtime:serde_json::Value=serde_json::from_slice(&self.files["TRAINING-RUNTIME.json"])?;
        if runtime["schema"]!="hepta.actual-native-readout-runtime.v1" || runtime["running_image_file_bound"]!=true
            || runtime["identity_source"]!="kernel /proc/self/exe opened FD"
            || runtime["device_profile_sha256"]!=Digest32::of_bytes(&serde_json::to_vec(&runtime["logical_device"])?).to_string() {
            return Err("this Linux publication profile requires the actual executable FD and exact logical device bytes".into());
        }
        let (receipt,_,_)=super::freeze_wire::decode(&self.files["NATIVE-DATASET-FREEZE.json"])?;
        self.root().manifest(AuthoredGoalErrorRootPinsV1 {artifact_id:id,objective_class_digest:receipt.snapshot.objective_digest,
            runtime_tuple_digest:Digest32::of_bytes(&self.files["TRAINING-RUNTIME.json"]),device_profile_digest:runtime["device_profile_sha256"].as_str().ok_or("actual logical device pin absent")?.parse()?,
            producer_id:producer},created,expires)
    }
    fn derived_manifest(&self,parent:&ValidatedArtifactManifestV2,id:StableId,producer:StableId,created:u64,expires:u64) -> Result<LearningArtifactManifestV2> {
        if parent.manifest!=self.root_manifest(parent.manifest.artifact_id.clone(),parent.manifest.producer_id.clone(),parent.manifest.created_at,parent.manifest.expires_at)?
            || expires>parent.manifest.expires_at {return Err("exact complete authored-root manifest required for the first trained descendant".into());}
        let metadata=&self.model.metadata;
        let manifest=LearningArtifactManifestV2 {artifact_id:id,kind:ArtifactKind::Model,generation:Generation::new(2)?,provenance_mode:ProvenanceModeV1::DatasetDerived,
            source_dataset_digests:vec![self.dataset_digest()?],lineage_digests:vec![parent.manifest_digest,self.root().digest(),self.root().basis().digest(),self.readout_digest(),
                Digest32::of_bytes(&self.original_return),Digest32::of_bytes(&self.files["NATIVE-DATASET-FREEZE.json"]),
                Digest32::of_bytes(&self.files["MODEL-LEASE.json"]),Digest32::of_bytes(&self.files["ADMITTED.json"])],
            predecessor_ids:vec![parent.manifest.artifact_id.clone()],rollback_predecessor:None,bytes_digest:self.digest(),encoded_size_bytes:self.payload().len() as u64,
            training_code_digest:metadata.training_code.parse()?,runtime_tuple_digest:parent.manifest.runtime_tuple_digest,device_profile_digest:parent.manifest.device_profile_digest,
            objective_class_digest:parent.manifest.objective_class_digest,compatibility_digest:Digest32::of_bytes(&serde_json::to_vec(&(BUNDLE_PROFILE,self.root().basis().digest().to_string()))?),
            schema_profile_digest:Digest32::of_bytes(BUNDLE_PROFILE.as_bytes()),normalization_digest:parent.manifest.normalization_digest,producer_id:producer,created_at:created,expires_at:expires};
        Ok(validate_artifact_manifest_v2(manifest,created)?.manifest)
    }
}
