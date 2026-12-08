//! Full readout bytes and uncalibrated numerical meaning. This is a research
//! candidate, never an Artifact CURRENT proof, risk bound or adoption token.
use super::*;
use serde::{Deserialize,Serialize};

pub(super) const WIDTH:usize=1024;
pub(super) const PROFILE:&str="hepta.fresh-software-goal-error-readout.f64le.v1";
const NUMBERS:&[u8]=b"hepta.fresh-software-goal-error-parameters.f64le.v1";

#[derive(Clone,Debug,Deserialize,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct FreshGoalErrorFitPlanV1 {
    pub(crate) steps:u32,
    pub(crate) requested_learning_rate:f64,
    pub(crate) l2:f64,
    pub(crate) maximum_elapsed_micros:u64,
}
impl FreshGoalErrorFitPlanV1 {
    pub(crate) fn validate(&self) -> Result<()> {
        if !(1..=16).contains(&self.steps) || !self.requested_learning_rate.is_finite()
            || self.requested_learning_rate<=0.0 || self.requested_learning_rate>1.0 || !self.l2.is_finite()
            || !(0.0..=1.0).contains(&self.l2) || !(1_000..=20_000_000).contains(&self.maximum_elapsed_micros) {
            return Err("bounded explicit fresh readout gradient plan required".into());
        }
        Ok(())
    }
}

#[derive(Clone,Debug,Deserialize,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Measurements {
    pub rows:usize,pub steps:u32,pub elapsed_nanos:u128,
    pub logit_multiply_accumulates:u64,pub gradient_multiply_accumulates:u64,
    pub hessian_upper_bound:f64,pub effective_learning_rate:f64,
    pub initial_bce:f64,pub final_bce:f64,pub objectives:Vec<f64>,
    pub descent_bound_gaps:Vec<f64>,pub maximum_training_probability_change:f64,
}
#[derive(Clone,Debug,Deserialize,PartialEq,Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Metadata {
    pub schema:String,pub recipe:String,pub authority:String,
    pub root:String,pub basis:String,pub dataset:String,pub native_dataset:String,pub training_code:String,
    pub plan:FreshGoalErrorFitPlanV1,pub measurements:Measurements,
}

pub(crate) struct FreshGoalErrorReadoutV1 {
    pub(super) root:AuthoredGoalErrorRootV1,
    pub(super) coefficients:Vec<f64>,pub(super) bias:f64,
    pub(super) metadata:Metadata,
    payload:Vec<u8>,
}
impl FreshGoalErrorReadoutV1 {
    pub(super) fn from_parameters(root:AuthoredGoalErrorRootV1,coefficients:Vec<f64>,bias:f64,metadata:Metadata) -> Result<Self> {
        let numbers=super::numeric_wire::encode_parameters(NUMBERS,&coefficients,bias);
        let measured=super::numeric_wire::encode_measurements(&metadata.plan,&metadata.measurements);
        let metadata=serde_json::to_vec(&metadata)?;
        let mut bytes=PROFILE.as_bytes().to_vec();
        for part in [root.payload(),metadata.as_slice(),numbers.as_slice(),measured.as_slice()] {
            bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());bytes.extend_from_slice(part);
        }
        Self::from_original_bytes(&bytes,Digest32::of_bytes(&bytes))
    }
    /// Exact descriptive restoration. A supplied digest authenticates no
    /// authority: actual Artifact/source owners must separately admit its use.
    pub(crate) fn from_original_bytes(bytes:&[u8],expected:Digest32) -> Result<Self> {
        if bytes.len()>256*1024 || Digest32::of_bytes(bytes)!=expected { return Err("exact bounded full readout payload required".into()); }
        let mut tail=bytes.strip_prefix(PROFILE.as_bytes()).ok_or("fresh readout profile differs")?;
        let mut parts=Vec::new();
        for _ in 0..4 {
            let len=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("fresh readout frame missing")?.try_into()?))?;
            tail=&tail[8..];parts.push(tail.get(..len).ok_or("fresh readout frame incomplete")?);tail=&tail[len..];
        }
        if !tail.is_empty() { return Err("fresh readout has trailing data".into()); }
        let root=AuthoredGoalErrorRootV1::from_original_bytes(parts[0],Digest32::of_bytes(parts[0]))?;
        let mut metadata:Metadata=serde_json::from_slice(parts[1])?;metadata.plan.validate()?;
        // Preserve every floating-point plan/measurement bit independently of
        // JSON decimal parsing, then require the exact original JSON view.
        super::numeric_wire::restore_measurements(&mut metadata.plan,&mut metadata.measurements,parts[3])?;
        if serde_json::to_vec(&metadata)?!=parts[1] { return Err("JSON metadata differs from original exact numerical bytes".into()); }
        for value in [&metadata.dataset,&metadata.native_dataset,&metadata.training_code] { crate::cell_semantic_wire::require_digest(value)?; }
        super::numeric_wire::validate_measurements(&metadata.plan,&metadata.measurements)?;
        if metadata.schema!=PROFILE || metadata.recipe!=RECIPE || metadata.authority!="NO_ADOPTION"
            || metadata.root!=root.digest().to_string() || metadata.basis!=root.basis().digest().to_string() {
            return Err("fresh readout provenance profile differs".into());
        }
        let (coefficients,bias)=super::numeric_wire::decode_parameters(NUMBERS,parts[2])?;
        Ok(Self {root,coefficients,bias,metadata,payload:bytes.to_vec()})
    }
    pub(crate) fn payload(&self) -> &[u8] { &self.payload }
    pub(crate) fn digest(&self) -> Digest32 { Digest32::of_bytes(&self.payload) }
    pub(crate) fn metadata_bytes(&self) -> Result<Vec<u8>> { Ok(serde_json::to_vec(&self.metadata)?) }
    pub(crate) fn estimate_uncalibrated_goal_error(&self,features:&[f32]) -> Result<f64> {
        let vector=normalize(features)?;
        Ok(sigmoid(logit(&self.coefficients,self.bias,&vector)?))
    }
}
pub(super) fn normalize(features:&[f32]) -> Result<Vec<f64>> {
    if features.len()!=WIDTH || features.iter().any(|v|!v.is_finite()) { return Err("complete finite original signed FP32 features required".into()); }
    Ok(features.iter().map(|v|f64::from(*v)/32.0).collect())
}
pub(super) fn logit(weights:&[f64],bias:f64,x:&[f64]) -> Result<f64> {
    let value=weights.iter().zip(x).fold(bias,|sum,(w,x)|sum+w*x);
    if weights.len()!=WIDTH || x.len()!=WIDTH || !value.is_finite() { return Err("fresh readout logit is not finite or complete".into()); }
    Ok(value)
}
pub(super) fn sigmoid(z:f64) -> f64 { if z>=0.0 {1.0/(1.0+(-z).exp())} else {let e=z.exp();e/(1.0+e)} }
