//! Complete immutable gen3 originals. Parsing and checksums describe history;
//! they cannot recreate a current source grant, model permission or publication.
use super::*;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use std::collections::{BTreeMap,BTreeSet};

#[path="fresh_goal_error_continued_decode.rs"]
mod decode;
pub(crate) const CONTINUED_BUNDLE_PROFILE:&str="hepta.continued-readout.complete-native-training-artifact.v2";
const LIMIT:usize=64*1024*1024;
const FILES:[&str;22]=["AUTHORED-ROOT.bin","PARENT-ARTIFACT.bin","PARENT-READOUT.bin","PARENT-MANIFESTS.json",
    "ROWS.json","COMPLETE-SOURCES.bin","NATIVE-DATASET-FREEZE.json","TRAINING-RUNTIME.json","CONTINUATION-TRAINING-INTENT.json",
    "CONTINUATION-SOURCE-INTENT.json","CONTINUATION-SOURCE-RETURN.json","CONTINUATION-SESSION-ORIGINALS.bin",
    "CONTINUATION-MODEL-INTENT.json","CONTINUATION-MODEL-0-LEASE.json","CONTINUATION-MODEL-1-LEASE.json",
    "CONTINUATION-MODEL-0-RETURN.json","CONTINUATION-MODEL-1-RETURN.json","CONTINUATION-MODEL-0-ADMITTED.json",
    "CONTINUATION-MODEL-1-ADMITTED.json","CONTINUATION-MODEL-RETURN.json","UNADMITTED-CONTINUED-READOUT.bin","CONTINUED-MEASUREMENTS.json"];

pub(crate) struct DecodedContinuedReadoutArtifactV2 {
    pub(super) model:CompleteGoalErrorReadoutV2,pub(super) files:BTreeMap<String,Vec<u8>>,
    pub(super) original_return:Vec<u8>,pub(super) parents:Vec<ValidatedArtifactManifestV2>,payload:Vec<u8>,
}
fn frame<'a>(tail:&mut &'a [u8]) -> Result<&'a [u8]> {
    let size=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("continued original frame absent")?.try_into()?))?;
    *tail=&tail[8..];let value=tail.get(..size).ok_or("continued original frame incomplete")?;*tail=&tail[size..];Ok(value)
}
fn canonical(bytes:&[u8]) -> Result<serde_json::Value> {
    let value:serde_json::Value=serde_json::from_slice(bytes)?;
    if serde_json::to_vec(&value)?!=bytes {return Err("exact original JSON bytes required; duplicate or reordered fields refused".into());}Ok(value)
}
pub(super) fn encode(returned:&[u8],files:&BTreeMap<String,Vec<u8>>) -> Result<Vec<u8>> {
    if returned.len()>256*1024 || !(FILES.len()+1..=FILES.len()+16).contains(&files.len()) {
        return Err("bounded complete continued original set required".into());
    }
    let mut bytes=CONTINUED_BUNDLE_PROFILE.as_bytes().to_vec();
    bytes.extend_from_slice(&(returned.len() as u64).to_le_bytes());bytes.extend_from_slice(returned);
    bytes.extend_from_slice(&(files.len() as u64).to_le_bytes());
    for (name,raw) in files {
        for part in [name.as_bytes(),raw.as_slice()] {
            if bytes.len().checked_add(8).and_then(|n|n.checked_add(part.len())).is_none_or(|n|n>LIMIT) {
                return Err("complete continued Artifact exceeds its bound".into());
            }
            bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());bytes.extend_from_slice(part);
        }
    }Ok(bytes)
}
impl DecodedContinuedReadoutArtifactV2 {
    pub(crate) fn decode(bytes:&[u8],expected:Digest32) -> Result<Self> {
        if bytes.len()>LIMIT || Digest32::of_bytes(bytes)!=expected {return Err("exact complete bounded continued Artifact required".into());}
        let mut tail=bytes.strip_prefix(CONTINUED_BUNDLE_PROFILE.as_bytes()).ok_or("continued Artifact profile differs")?;
        let original_return=frame(&mut tail)?.to_vec();
        if original_return.len()>256*1024 {return Err("bounded original continued return required".into());}
        let count=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("continued file count absent")?.try_into()?))?;tail=&tail[8..];
        if !(FILES.len()+1..=FILES.len()+16).contains(&count) {return Err("full gen3 originals and actual new-source returns required".into());}
        let mut files=BTreeMap::new();let mut previous=String::new();
        for _ in 0..count {
            let name=frame(&mut tail)?;
            if name.len()>128 {return Err("bounded original file name required".into());}
            let name=std::str::from_utf8(name)?.to_owned();let raw=frame(&mut tail)?;
            if name<=previous || raw.len()>32*1024*1024 {return Err("ordered unique bounded original files required".into());}
            previous=name.clone();files.insert(name,raw.to_vec());
        }
        if !tail.is_empty() || FILES.iter().any(|name|!files.contains_key(*name)) {return Err("complete continued original coverage differs".into());}
        let source=canonical(&files["CONTINUATION-SOURCE-RETURN.json"])?;
        let added=usize::try_from(source["expected_new_policy_returns"].as_u64().ok_or("new source return count absent")?)?;
        let required=FILES.iter().map(|name|name.to_string()).chain((0..added).map(|index|format!("CONTINUATION-FIRST-GRANT-{index:02}.json"))).collect::<BTreeSet<_>>();
        if !(1..=16).contains(&added) || files.keys().cloned().collect::<BTreeSet<_>>()!=required {return Err("unexpected or missing actual new-source original".into());}
        let (model,parents)=decode::validate(&original_return,&files)?;
        Ok(Self {model,files,original_return,parents,payload:bytes.to_vec()})
    }
    pub(crate) fn root(&self) -> &AuthoredGoalErrorRootV1 {self.model.root()}
    pub(crate) fn payload(&self) -> &[u8] {&self.payload}
    pub(crate) fn digest(&self) -> Digest32 {Digest32::of_bytes(&self.payload)}
    pub(crate) fn readout_digest(&self) -> Digest32 {self.model.digest()}
    pub(crate) fn original_model(&self) -> &CompleteGoalErrorReadoutV2 {&self.model}
    pub(crate) fn parent_manifests(&self) -> &[ValidatedArtifactManifestV2] {&self.parents}
    pub(crate) fn parent_artifact_bytes(&self) -> &[u8] {&self.files["PARENT-ARTIFACT.bin"]}
    pub(crate) fn native_dataset_digest(&self) -> Result<Digest32> {
        Ok(freeze_wire::decode(&self.files["NATIVE-DATASET-FREEZE.json"])?.0.snapshot.dataset_digest)
    }
}
