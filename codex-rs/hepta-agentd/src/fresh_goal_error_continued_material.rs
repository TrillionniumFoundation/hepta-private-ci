//! Only an actual completed fit in its actual current cumulative Replay scope
//! can construct publication material. A decoded historical bundle cannot.
use super::*;
use crate::cell_semantic_process::read_pinned;
use codex_hepta_learning_artifacts::{ArtifactKind,LearningArtifactManifestV2,ProvenanceModeV1,ValidatedArtifactManifestV2,validate_artifact_manifest_v2};
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_types::{Generation,StableId};
use std::collections::{BTreeMap,BTreeSet};

pub(crate) struct ContinuedReadoutArtifactMaterialV2 {decoded:DecodedContinuedReadoutArtifactV2}
pub(crate) struct ContinuedReadoutMaterialAttemptV2 {
    pub(crate) material:Result<ContinuedReadoutArtifactMaterialV2>,pub(crate) dataset_postcheck:Result<()>,
    pub(crate) source_postcheck:Result<()>,pub(crate) elapsed_nanos:u128,
}
impl ContinuedReadoutMaterialAttemptV2 {
    pub(crate) fn checked(&self) -> Result<&ContinuedReadoutArtifactMaterialV2> {
        for gate in [&self.dataset_postcheck,&self.source_postcheck] {
            if let Err(error)=gate {return Err(format!("continued material source postcheck refused: {error}").into());}
        }
        self.material.as_ref().map_err(|error|format!("continued material unavailable: {error}").into())
    }
    pub(crate) fn report(&self) -> serde_json::Value {
        serde_json::json!({"schema":"hepta.continued-readout.actual-material-return.v2",
            "payload_sha256":self.material.as_ref().ok().map(|m|m.digest().to_string()),"material_error":self.material.as_ref().err().map(ToString::to_string),
            "dataset_postcheck_error":self.dataset_postcheck.as_ref().err().map(ToString::to_string),
            "source_postcheck_error":self.source_postcheck.as_ref().err().map(ToString::to_string),"actual_elapsed_nanos":self.elapsed_nanos,"adoption":"NO_ADOPTION"})
    }
}
impl ContinuedReadoutTrainingCaptureV2 {
    pub(crate) async fn prepare_continued_artifact(&self,sources:&IssuedContinuedReadoutSourcesV2<'_, '_, '_>,budget:SharedReplayConsumerBudgetV1)
        -> Result<ContinuedReadoutMaterialAttemptV2> {
        let started=std::time::Instant::now();let actual=self.checked_original()?;let prepared=&sources.recorded.prepared;
        if self.directory!=sources.recorded.directory || self.originals["CONTINUATION-SOURCE-INTENT.json"]!=prepared.payload()
            || self.originals["CONTINUATION-SOURCE-RETURN.json"]!=sources.original_return || actual.root()!=&prepared.dataset.root {
            return Err("actual original continuation and same cumulative source scope required".into());
        }
        let admitted=sources.with_live(budget,|_live| -> Result<_> {
            let returned=read_pinned(&self.directory.join("CONTINUATION-ORIGINAL-RETURN.json"),self.archive_digest().ok_or("continued original return absent")?,256*1024)?;
            let mut files=BTreeMap::new();
            for (name,known) in &self.originals {
                files.insert(name.clone(),read_pinned(&self.directory.join(name),Digest32::of_bytes(known),32*1024*1024)?);
            }
            let payload=super::continued_codec::encode(&returned,&files)?;
            let decoded=DecodedContinuedReadoutArtifactV2::decode(&payload,Digest32::of_bytes(&payload))?;
            if decoded.model.payload()!=actual.payload() || decoded.native_dataset_digest()?!=prepared.dataset.frozen.snapshot.dataset_digest
                || decoded.files["COMPLETE-SOURCES.bin"]!=prepared.dataset.complete_sources()
                || decoded.files["NATIVE-DATASET-FREEZE.json"]!=prepared.dataset.original_freeze
                || decoded.files["PARENT-ARTIFACT.bin"]!=prepared.parent.session.prepared.parent.original_artifact_bytes()
                || decoded.parents!=prepared.parent.session.prepared.parent.complete_manifests() {
                return Err("full continued material differs from actual original parent or native sources".into());
            }
            Ok(ContinuedReadoutArtifactMaterialV2 {decoded})
        }).await?;
        Ok(ContinuedReadoutMaterialAttemptV2 {material:admitted.outcome,dataset_postcheck:admitted.dataset_postcheck,
            source_postcheck:admitted.source_postcheck,elapsed_nanos:started.elapsed().as_nanos()})
    }
}
impl ContinuedReadoutArtifactMaterialV2 {
    pub(crate) fn require_live_source(&self,live:&ContinuedReadoutLiveV2<'_, '_, '_, '_, '_>) -> Result<()> {
        let actual=&live.sources.recorded.prepared;
        if self.root()!=&actual.dataset.root || self.native_dataset_digest()?!=actual.dataset.frozen.snapshot.dataset_digest
            || self.decoded.files["CONTINUATION-SOURCE-INTENT.json"]!=actual.payload()
            || self.decoded.files["CONTINUATION-SOURCE-RETURN.json"]!=live.sources.original_return
            || self.decoded.files["PARENT-ARTIFACT.bin"]!=actual.parent.session.prepared.parent.original_artifact_bytes()
            || self.decoded.parents!=actual.parent.session.prepared.parent.complete_manifests() {
            return Err("same actual completed source session, native Dataset and entire parent required".into());
        }Ok(())
    }
    pub(crate) fn root(&self) -> &AuthoredGoalErrorRootV1 {self.decoded.root()}
    pub(crate) fn payload(&self) -> &[u8] {self.decoded.payload()}
    pub(crate) fn digest(&self) -> Digest32 {self.decoded.digest()}
    pub(crate) fn readout_digest(&self) -> Digest32 {self.decoded.readout_digest()}
    pub(crate) fn native_dataset_digest(&self) -> Result<Digest32> {self.decoded.native_dataset_digest()}
    pub(crate) fn parent_manifests(&self) -> &[ValidatedArtifactManifestV2] {&self.decoded.parents}
    pub(crate) fn original_proof(&self) -> &[u8] {&self.decoded.original_return}
    pub(crate) fn derived_manifest(&self,id:StableId,producer:StableId,created:u64,expires:u64) -> Result<LearningArtifactManifestV2> {
        self.decoded.derived_manifest(id,producer,created,expires)
    }
}
impl DecodedContinuedReadoutArtifactV2 {
    /// Descriptive complete manifest only. Actual publication/current-owner
    /// checks and later inference authority remain separate required gates.
    pub(crate) fn derived_manifest(&self,id:StableId,producer:StableId,created:u64,expires:u64) -> Result<LearningArtifactManifestV2> {
        let parent=self.parents.last().ok_or("exact gen2 parent manifest absent")?;
        let (freeze,_,_)=freeze_wire::decode(&self.files["NATIVE-DATASET-FREEZE.json"])?;
        let runtime:serde_json::Value=serde_json::from_slice(&self.files["TRAINING-RUNTIME.json"])?;
        let metadata:serde_json::Value=serde_json::from_slice(self.model.metadata_bytes())?;
        if self.parents.len()!=2 || parent.manifest.generation.get()!=2 || self.model.continuation_depth()!=1
            || producer!=parent.manifest.producer_id || id==parent.manifest.artifact_id || created<parent.manifest.created_at
            || expires>parent.manifest.expires_at || freeze.snapshot.objective_digest!=parent.manifest.objective_class_digest
            || runtime["schema"]!="hepta.actual-native-readout-runtime.v1" || runtime["running_image_file_bound"]!=true
            || runtime["identity_source"]!="kernel /proc/self/exe opened FD"
            || runtime["device_profile_sha256"]!=Digest32::of_bytes(&serde_json::to_vec(&runtime["logical_device"])?).to_string() {
            return Err("actual complete gen3 ancestry, original objective and native runtime required".into());
        }
        let mut lineage=self.parents.iter().map(|m|m.manifest_digest).collect::<BTreeSet<_>>();
        lineage.extend([self.root().digest(),self.root().basis().digest(),self.readout_digest(),Digest32::of_bytes(&self.original_return)]);
        lineage.extend(self.files.values().map(|bytes|Digest32::of_bytes(bytes)));
        let manifest=LearningArtifactManifestV2 {artifact_id:id,kind:ArtifactKind::Model,generation:Generation::new(3)?,
            provenance_mode:ProvenanceModeV1::DatasetDerived,source_dataset_digests:self.model.described_native_dataset_union().to_vec(),lineage_digests:lineage.into_iter().collect(),
            predecessor_ids:vec![parent.manifest.artifact_id.clone()],rollback_predecessor:None,bytes_digest:self.digest(),encoded_size_bytes:self.payload().len() as u64,
            training_code_digest:metadata["training_code"].as_str().ok_or("actual continued training code absent")?.parse()?,
            runtime_tuple_digest:Digest32::of_bytes(&self.files["TRAINING-RUNTIME.json"]),device_profile_digest:runtime["device_profile_sha256"].as_str().ok_or("actual device digest absent")?.parse()?,
            objective_class_digest:parent.manifest.objective_class_digest,
            compatibility_digest:Digest32::of_bytes(&serde_json::to_vec(&(CONTINUED_BUNDLE_PROFILE,self.root().basis().digest().to_string()))?),
            schema_profile_digest:Digest32::of_bytes(CONTINUED_BUNDLE_PROFILE.as_bytes()),normalization_digest:parent.manifest.normalization_digest,
            producer_id:producer,created_at:created,expires_at:expires};
        Ok(validate_artifact_manifest_v2(manifest,created)?.manifest)
    }
    pub(crate) fn validate_lineage(&self,current:&ValidatedArtifactManifestV2) -> Result<()> {
        let m=&current.manifest;
        if self.derived_manifest(m.artifact_id.clone(),m.producer_id.clone(),m.created_at,m.expires_at)?!=*m {
            return Err("full gen3 manifest differs from complete original training material".into());
        }Ok(())
    }
}
