//! Complete numerical ancestry for continued readouts. This is descriptive
//! material: its hashes/claimed Dataset union do not prove native custody,
//! CURRENT, source eligibility, selection, ModelUpdate or adoption.
use super::*;
use super::fit::{FitSources,ParameterAttempt,ParameterStart,Progress,fit_parameters};
use super::model::{Measurements,normalize,logit,sigmoid};
use super::numeric_wire;
use serde::{Deserialize,Serialize};
use std::collections::BTreeSet;

pub(super) const PROFILE:&str="hepta.continued-software-goal-error-readout.f64le.v2";
const RECIPE_V2:&str="hepta.continued-readout.actual-selected-software-failure.dev-fit.v2";
const NUMBERS:&[u8]=b"hepta.continued-software-goal-error-parameters.f64le.v2";
const MAXIMUM_DEPTH:u32=31;
const MAXIMUM_BYTES:usize=4*1024*1024;

#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct MetadataV2 {
    pub schema:String,pub recipe:String,pub authority:String,
    pub initialization:String,pub continuation_depth:u32,pub parent_readout:String,
    pub root:String,pub basis:String,pub dataset:String,pub native_dataset:String,
    pub native_dataset_union:Vec<String>,pub training_code:String,
    pub plan:FreshGoalErrorFitPlanV1,pub measurements:Measurements,
}

/// Decodes either the unchanged zero-initialized V1 result or the separate V2
/// continued result. It is never a verified parent or an adopted model handle.
pub(crate) struct CompleteGoalErrorReadoutV2 {
    root:AuthoredGoalErrorRootV1,coefficients:Vec<f64>,bias:f64,
    depth:u32,parent:Option<Digest32>,datasets:Vec<Digest32>,
    payload:Vec<u8>,metadata:Vec<u8>,
}

pub(super) fn frames(bytes:&[u8]) -> Result<[&[u8];4]> {
    let mut tail=bytes.strip_prefix(PROFILE.as_bytes()).ok_or("continued readout profile differs")?;
    let mut parts=[&[][..];4];
    for part in &mut parts {
        let size=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("continued frame missing")?.try_into()?))?;
        tail=&tail[8..];*part=tail.get(..size).ok_or("continued frame incomplete")?;tail=&tail[size..];
    }
    if !tail.is_empty() || parts[1].len()>64*1024 {return Err("bounded complete continued frames required".into());}
    Ok(parts)
}

impl CompleteGoalErrorReadoutV2 {
    /// Authenticity is not inferred from a caller-supplied expected hash. The
    /// actual learner must authenticate all full Artifact ancestors and every
    /// Dataset withdrawal/current-use gate before using these numerical bytes.
    pub(crate) fn from_original_bytes(bytes:&[u8],expected:Digest32) -> Result<Self> {
        if bytes.len()>MAXIMUM_BYTES || Digest32::of_bytes(bytes)!=expected {return Err("bounded exact complete readout bytes required".into());}
        Self::decode(bytes,MAXIMUM_DEPTH)
    }
    fn decode(bytes:&[u8],remaining:u32) -> Result<Self> {
        if bytes.starts_with(super::model::PROFILE.as_bytes()) {
            let model=FreshGoalErrorReadoutV1::from_original_bytes(bytes,Digest32::of_bytes(bytes))?;
            let native=crate::cell_semantic_wire::require_digest(&model.metadata.native_dataset)?;
            let metadata=model.metadata_bytes()?;
            return Ok(Self {root:model.root,coefficients:model.coefficients,bias:model.bias,depth:0,parent:None,
                datasets:vec![native],payload:bytes.to_vec(),metadata});
        }
        if remaining==0 {return Err("complete readout continuation depth exceeded".into());}
        let parts=frames(bytes)?;let mut m:MetadataV2=serde_json::from_slice(parts[1])?;
        numeric_wire::restore_measurements(&mut m.plan,&mut m.measurements,parts[3])?;
        numeric_wire::validate_measurements(&m.plan,&m.measurements)?;
        if serde_json::to_vec(&m)?!=parts[1] {return Err("continued metadata differs from original numerical bits".into());}
        let parent=Self::decode(parts[0],remaining-1)?;
        let native=crate::cell_semantic_wire::require_digest(&m.native_dataset)?;
        for value in [&m.dataset,&m.training_code] {crate::cell_semantic_wire::require_digest(value)?;}
        let mut union=parent.datasets.iter().copied().collect::<BTreeSet<_>>();union.insert(native);
        let datasets=union.into_iter().collect::<Vec<_>>();
        if m.schema!=PROFILE || m.recipe!=RECIPE_V2 || m.authority!="NO_ADOPTION"
            || m.initialization!="exact-full-parent-weights-and-bias" || m.continuation_depth!=parent.depth+1
            || m.parent_readout!=parent.digest().to_string() || m.root!=parent.root.digest().to_string()
            || m.basis!=parent.root.basis().digest().to_string()
            || m.native_dataset_union!=datasets.iter().map(ToString::to_string).collect::<Vec<_>>() {
            return Err("complete parent or continued numerical provenance differs".into());
        }
        let (coefficients,bias)=numeric_wire::decode_parameters(NUMBERS,parts[2])?;
        Ok(Self {root:parent.root.clone(),coefficients,bias,depth:m.continuation_depth,parent:Some(parent.digest()),
            datasets,payload:bytes.to_vec(),metadata:parts[1].to_vec()})
    }

    fn from_parameters(parent:&Self,source:&FitSources<'_>,plan:&FreshGoalErrorFitPlanV1,parameters:super::fit::Parameters) -> Result<Self> {
        let mut union=parent.datasets.iter().copied().collect::<BTreeSet<_>>();union.insert(source.native_dataset);
        let measured=numeric_wire::encode_measurements(plan,&parameters.measurements);
        let numbers=numeric_wire::encode_parameters(NUMBERS,&parameters.weights,parameters.bias);
        let metadata=serde_json::to_vec(&MetadataV2 {schema:PROFILE.into(),recipe:RECIPE_V2.into(),authority:"NO_ADOPTION".into(),
            initialization:"exact-full-parent-weights-and-bias".into(),continuation_depth:parent.depth+1,parent_readout:parent.digest().to_string(),
            root:parent.root.digest().to_string(),basis:parent.root.basis().digest().to_string(),dataset:source.dataset.to_string(),
            native_dataset:source.native_dataset.to_string(),native_dataset_union:union.iter().map(ToString::to_string).collect(),
            training_code:source.training_code.to_string(),plan:plan.clone(),measurements:parameters.measurements})?;
        let mut bytes=PROFILE.as_bytes().to_vec();
        for part in [parent.payload(),metadata.as_slice(),numbers.as_slice(),measured.as_slice()] {
            bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());bytes.extend_from_slice(part);
        }
        Self::from_original_bytes(&bytes,Digest32::of_bytes(&bytes))
    }
    pub(crate) fn payload(&self) -> &[u8] {&self.payload}
    pub(crate) fn digest(&self) -> Digest32 {Digest32::of_bytes(&self.payload)}
    pub(crate) fn root(&self) -> &AuthoredGoalErrorRootV1 {&self.root}
    /// Numerical history depth, not a claimed actual Artifact generation.
    pub(crate) fn continuation_depth(&self) -> u32 {self.depth}
    pub(crate) fn parent_readout_digest(&self) -> Option<Digest32> {self.parent}
    pub(crate) fn described_native_dataset_union(&self) -> &[Digest32] {&self.datasets}
    pub(crate) fn metadata_bytes(&self) -> &[u8] {&self.metadata}
    pub(crate) fn estimate_uncalibrated_goal_error(&self,features:&[f32]) -> Result<f64> {
        Ok(sigmoid(logit(&self.coefficients,self.bias,&normalize(features)?)?))
    }
}

pub(super) struct ContinuedNumericalAttemptV2 {pub model:Result<CompleteGoalErrorReadoutV2>,pub progress:Progress}

/// Private numerical mechanism only. The actual owner must supply all source,
/// current-parent and ModelUpdate checks; raw restored bytes grant none of them.
pub(super) fn continue_numerical(source:FitSources<'_>,parent:&CompleteGoalErrorReadoutV2,
    plan:&FreshGoalErrorFitPlanV1,check:&dyn Fn()->Result<()>) -> Result<ContinuedNumericalAttemptV2> {
    if source.root!=parent.root() || parent.depth>=MAXIMUM_DEPTH {return Err("same complete authored basis and bounded numerical ancestry required".into());}
    let started=std::time::Instant::now();
    let ParameterAttempt {parameters,mut progress}=fit_parameters(&source,plan,check,
        ParameterStart::CompletePrior {weights:&parent.coefficients,bias:parent.bias});
    let model=parameters.and_then(|parameters| {
        progress.phase="encode_complete_continued_model";CompleteGoalErrorReadoutV2::from_parameters(parent,&source,plan,parameters)
    });
    progress.elapsed_nanos=started.elapsed().as_nanos();
    if model.is_ok() {progress.phase="returned_complete_continued_model";}
    Ok(ContinuedNumericalAttemptV2 {model,progress})
}
