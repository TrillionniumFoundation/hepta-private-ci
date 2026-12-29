//! Decode the already compiled v1 format and verify its canonical round trip.
use crate::research_contract::{ArtifactRef,F64TensorRef,InitialMode,ModelVariant,
    ParameterRef,ResearchRequest,ResourceLimits,CONTRACT,MAX_REQUEST_BYTES};
use crate::runtime_envelope::{prepare,Invocation,PreparedRequest};
use codex_hepta_types::{Digest32,Generation,RuntimeToolIntentV1,StableId};
use std::fmt;
const INVOCATION:&[u8]=b"hepta.ndu.research-worker.invocation.v1\0";
const TAGS:&[u8]=b"f64le-c:8-320-64-8:r16:EAB:d2:t16:reference:diagnostic\0";
#[derive(Clone,Debug,Eq,PartialEq)]
pub struct WireError(pub &'static str);
impl fmt::Display for WireError {fn fmt(&self,f:&mut fmt::Formatter<'_>)->fmt::Result{f.write_str(self.0)}}
impl std::error::Error for WireError {}
pub(crate) struct Cursor<'a>{raw:&'a [u8],offset:usize}
impl<'a> Cursor<'a>{
    pub(crate) fn new(raw:&'a [u8])->Self{Self{raw,offset:0}}
    pub(crate) fn take(&mut self,n:usize)->Result<&'a [u8],WireError>{
        let end=self.offset.checked_add(n).ok_or(WireError("length overflow"))?;
        let v=self.raw.get(self.offset..end).ok_or(WireError("truncated wire value"))?;
        self.offset=end;Ok(v)
    }
    pub(crate) fn literal(&mut self,want:&[u8])->Result<(),WireError>{
        if self.take(want.len())?!=want{return Err(WireError("wire tag differs"));}Ok(())
    }
    pub(crate) fn u8(&mut self)->Result<u8,WireError>{Ok(self.take(1)?[0])}
    pub(crate) fn u16(&mut self)->Result<u16,WireError>{Ok(u16::from_be_bytes(self.take(2)?.try_into().map_err(|_|WireError("u16"))?))}
    pub(crate) fn u32(&mut self)->Result<u32,WireError>{Ok(u32::from_be_bytes(self.take(4)?.try_into().map_err(|_|WireError("u32"))?))}
    pub(crate) fn u64(&mut self)->Result<u64,WireError>{Ok(u64::from_be_bytes(self.take(8)?.try_into().map_err(|_|WireError("u64"))?))}
    pub(crate) fn digest(&mut self)->Result<Digest32,WireError>{Ok(Digest32::from_array(self.take(32)?.try_into().map_err(|_|WireError("digest"))?))}
    pub(crate) fn text(&mut self,n:usize)->Result<String,WireError>{
        Ok(std::str::from_utf8(self.take(n)?).map_err(|_|WireError("UTF8 required"))?.to_owned())
    }
    pub(crate) fn artifact(&mut self)->Result<ArtifactRef,WireError>{Ok(ArtifactRef{bytes:self.u64()?,digest:self.digest()?})}
    fn tensor(&mut self)->Result<F64TensorRef,WireError>{
        let n=self.u8()?;if !(1..=4).contains(&n){return Err(WireError("bounded tensor rank"));}
        let mut shape=Vec::new();for _ in 0..n{shape.push(self.u32()?);}
        Ok(F64TensorRef{shape,artifact:self.artifact()?})
    }
    pub(crate) fn end(&self)->Result<(),WireError>{if self.offset!=self.raw.len(){return Err(WireError("trailing wire bytes"));}Ok(())}
}
pub fn decode_request(raw:&[u8])->Result<ResearchRequest,WireError>{
    if raw.len()>MAX_REQUEST_BYTES{return Err(WireError("request size cap"));}
    let mut c=Cursor::new(raw);c.literal(CONTRACT)?;
    let variant=match c.u8()?{1=>ModelVariant::Learned22,2=>ModelVariant::AdaptiveActor23,_=>return Err(WireError("model variant"))};
    let batch=c.u8()?;
    let initial_mode=match c.u8()?{0=>InitialMode::LegacyExact,1=>InitialMode::TrainableMixture,_=>return Err(WireError("initial mode"))};
    if !(1..=2).contains(&batch){return Err(WireError("batch"));}c.literal(TAGS)?;
    let source_manifest=c.digest()?;let environment_manifest=c.digest()?;
    let numerical_profile=c.digest()?;let prior_qualification=c.digest()?;
    let owner_identity=c.digest()?;let encoder_model=c.digest()?;let encoder_environment=c.digest()?;
    let encoder_return_and_conversion=c.digest()?;let visible_input_manifest=c.digest()?;
    let count=c.u8()?;if count!=if variant==ModelVariant::Learned22{22}else{23}{return Err(WireError("exact parameter count"));}
    let mut parameters=Vec::new();
    for _ in 0..count{let n=usize::from(c.u8()?);if n==0||n>64{return Err(WireError("parameter name bound"));}
        parameters.push(ParameterRef{name:c.text(n)?,tensor:c.tensor()?});}
    let mut visible_packets=Vec::new();
    for _ in 0..batch{visible_packets.push([c.artifact()?,c.artifact()?,c.artifact()?,c.artifact()?]);}
    let embedding=c.tensor()?;let missing=c.tensor()?;let kernel_weight=c.tensor()?;let kernel_bias=c.tensor()?;
    let qualification_initial_fee=c.tensor()?;let retained_leaf_diagnostic=c.artifact()?;
    let resources=ResourceLimits{wall_millis:c.u64()?,cpu_millis:c.u64()?,memory_bytes:c.u64()?,retained_bytes:c.u64()?};c.end()?;
    let request=ResearchRequest{variant,initial_mode,batch,source_manifest,environment_manifest,numerical_profile,
        prior_qualification,owner_identity,encoder_model,encoder_environment,encoder_return_and_conversion,
        visible_input_manifest,parameters,visible_packets,embedding,missing,kernel_weight,kernel_bias,
        retained_leaf_diagnostic,qualification_initial_fee,resources};
    if request.canonical_bytes().map_err(|_|WireError("descriptor validation"))?!=raw{return Err(WireError("noncanonical request"));}Ok(request)
}
pub fn decode_invocation(raw:&[u8],intent:&RuntimeToolIntentV1)->Result<(ResearchRequest,PreparedRequest),WireError>{
    if raw.len()>66_560{return Err(WireError("invocation size cap"));}
    intent.validate().map_err(|_|WireError("native intent invalid"))?;
    let mut c=Cursor::new(raw);c.literal(INVOCATION)?;let mut ids=Vec::new();
    for _ in 0..7{let n=usize::from(c.u16()?);if n==0||n>256{return Err(WireError("stable ID size"));}
        ids.push(StableId::new(c.text(n)?).map_err(|_|WireError("stable ID"))?);}
    let generation=Generation::new(c.u64()?).map_err(|_|WireError("generation"))?;let deadline_ms=c.u64()?;
    let n=usize::try_from(c.u32()?).map_err(|_|WireError("body length"))?;let body=c.take(n)?;c.end()?;
    let request=decode_request(body)?;
    let inv=Invocation{operation_id:ids[0].clone(),cell_id:ids[1].clone(),organ_id:ids[2].clone(),
        tool_id:ids[3].clone(),idempotency_key:ids[4].clone(),host_scope:ids[5].clone(),
        payload_kind:ids[6].clone(),generation,deadline_ms};
    let prepared=prepare(&request,inv).map_err(|_|WireError("prepare roundtrip"))?;
    if prepared.payload()!=raw||prepared.intent()!=intent{return Err(WireError("actual payload and all native/outer fields differ"));}
    Ok((request,prepared))
}
