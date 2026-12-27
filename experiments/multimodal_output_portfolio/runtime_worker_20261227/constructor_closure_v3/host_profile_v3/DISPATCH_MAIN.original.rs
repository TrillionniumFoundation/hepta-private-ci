//! Fixed normal-host entry over the published V4 worker and real main types.
//! This executable performs no production registry change. The normal host
//! supplies the pinned registration; callers supply only canonical artifacts.
use codex_hepta_bounded_numeric_worker_proposal::{
    artifacts::{self,Cas,BodySummary},
    bounded_worker::{BoundedNumericWorker,InputBoundary,PinnedFile,WorkerMode,WorkerRegistration},
    request_decode::decode_request,
    research_contract::{ArtifactRef,ResearchRequest,ModelVariant},
    runtime_envelope::{prepare,Invocation,PreparedRequest},
};
use codex_hepta_types::{AuthorityPosture,Digest32,ExecutionStatusV1,Generation,StableId};
use std::{collections::BTreeMap,fs::{self,File},path::{Path,PathBuf},
    future::Future,pin::pin,sync::Arc,task::{Context,Poll,Wake,Waker},thread,time::Duration};
use std::os::unix::fs::DirBuilderExt;

type R<T> = Result<T,String>;
fn err(e:impl std::fmt::Display)->String{e.to_string()}
fn json(s:&str)->String{
    let mut out=String::from("\"");
    for c in s.chars(){match c{'"'=>out.push_str("\\\""),'\\'=>out.push_str("\\\\"),
        c if c<' '=>out.push_str(&format!("\\u{:04x}",c as u32)),c=>out.push(c)}}
    out.push('"');out
}
fn ref_json(r:ArtifactRef)->String{format!("{{\"bytes\":{},\"sha256\":\"{}\"}}",r.bytes,r.digest)}
fn hash(raw:&[u8])->ArtifactRef{ArtifactRef{bytes:raw.len() as u64,digest:Digest32::of_bytes(raw)}}
fn hex(s:&str)->R<Digest32>{
    if s.len()!=64||!s.bytes().all(|x|x.is_ascii_digit()||(b'a'..=b'f').contains(&x)){
        return Err("canonical SHA256 hexadecimal required".into());}
    let mut a=[0u8;32];
    for (i,x) in s.as_bytes().chunks_exact(2).enumerate(){
        let v=|b:u8|if b<=b'9'{b-b'0'}else{b-b'a'+10};a[i]=(v(x[0])<<4)|v(x[1]);
    }Ok(Digest32::from_array(a))
}
struct Reader<'a>{raw:&'a[u8],pos:usize}
impl<'a> Reader<'a>{
    fn new(raw:&'a[u8])->Self{Self{raw,pos:0}}
    fn take(&mut self,n:usize)->R<&'a[u8]>{let end=self.pos.checked_add(n).ok_or("wire overflow")?;
        let x=self.raw.get(self.pos..end).ok_or("truncated host wire")?;self.pos=end;Ok(x)}
    fn tag(&mut self,s:&[u8])->R<()>{if self.take(s.len())?!=s{return Err("wrong fixed host tag".into());}Ok(())}
    fn u16(&mut self)->R<u16>{Ok(u16::from_be_bytes(self.take(2)?.try_into().map_err(err)?))}
    fn u32(&mut self)->R<u32>{Ok(u32::from_be_bytes(self.take(4)?.try_into().map_err(err)?))}
    fn u64(&mut self)->R<u64>{Ok(u64::from_be_bytes(self.take(8)?.try_into().map_err(err)?))}
    fn text(&mut self,cap:usize)->R<String>{let n=usize::from(self.u16()?);
        if n==0||n>cap{return Err("bounded nonempty host text".into());}
        Ok(std::str::from_utf8(self.take(n)?).map_err(err)?.to_owned())}
    fn id(&mut self)->R<StableId>{StableId::new(self.text(256)?).map_err(err)}
    fn digest(&mut self)->R<Digest32>{Ok(Digest32::from_array(self.take(32)?.try_into().map_err(err)?))}
    fn pinned(&mut self)->R<PinnedFile>{let path=PathBuf::from(self.text(4096)?);
        let reference=ArtifactRef{bytes:self.u64()?,digest:self.digest()?};
        reference.validate(64<<20).map_err(err)?;Ok(PinnedFile{path,reference})}
    fn end(&self)->R<()>{if self.pos!=self.raw.len(){return Err("trailing host wire".into());}Ok(())}
}
fn registration(raw:&[u8])->R<WorkerRegistration>{
    if raw.len()>65536{return Err("registration cap".into());}
    let mut r=Reader::new(raw);r.tag(b"hepta.ndu.fixed-host-registration.v1\0")?;
    r.tag(b"RESEARCH_TIAV_F64_ONLY\0RETAINED_NDU_VJP\0")?;
    let tool_id=r.id()?;let host_scope=r.id()?;let payload_kind=r.id()?;
    let source_manifest=r.digest()?;let environment_manifest=r.digest()?;let numerical_profile=r.digest()?;
    let prior_qualification=r.digest()?;let retained_leaf_origin=r.digest()?;
    let python=r.pinned()?;let entry=r.pinned()?;let profile=r.pinned()?;
    let cas_root=PathBuf::from(r.text(4096)?);let owned_runs=PathBuf::from(r.text(4096)?);r.end()?;
    Ok(WorkerRegistration{mode:WorkerMode::RetainedNduVjp,input_boundary:InputBoundary::ResearchTiavF64,
        tool_id,host_scope,payload_kind,source_manifest,environment_manifest,numerical_profile,
        prior_qualification,retained_leaf_origin,python,entry,profile,cas_root,owned_runs})
}
fn envelope(raw:&[u8])->R<(ResearchRequest,PreparedRequest)>{
    if raw.len()>66560{return Err("invocation cap".into());}
    let mut c=Reader::new(raw);c.tag(b"hepta.ndu.research-worker.invocation.v1\0")?;
    let operation_id=c.id()?;let cell_id=c.id()?;let organ_id=c.id()?;let tool_id=c.id()?;
    let idempotency_key=c.id()?;let host_scope=c.id()?;let payload_kind=c.id()?;
    let generation=Generation::new(c.u64()?).map_err(err)?;let deadline_ms=c.u64()?;
    let size=usize::try_from(c.u32()?).map_err(err)?;let body=c.take(size)?;c.end()?;
    let request=decode_request(body).map_err(err)?;
    let prepared=prepare(&request,Invocation{operation_id,cell_id,organ_id,tool_id,
        idempotency_key,host_scope,payload_kind,generation,deadline_ms}).map_err(err)?;
    // This independently reconstructs only real main execution types. The
    // published V4 adapter later repeats its own full invocation/intent check.
    if prepared.payload()!=raw{return Err("noncanonical native envelope".into());}
    prepared.intent().validate().map_err(err)?;Ok((request,prepared))
}
fn compatible(c:&WorkerRegistration,r:&ResearchRequest,p:&PreparedRequest)->R<()>{
    let i=p.intent();
    if r.variant!=ModelVariant::Learned22||r.batch!=2||i.tool_id!=c.tool_id
        ||i.host_scope!=c.host_scope||i.cell.final_payload.payload_kind!=c.payload_kind
        ||r.source_manifest!=c.source_manifest||r.environment_manifest!=c.environment_manifest
        ||r.numerical_profile!=c.numerical_profile||r.prior_qualification!=c.prior_qualification{
        return Err("fixed learned22/N2 host scope differs".into());}
    Ok(())
}
fn summary_json(s:&BodySummary)->String{format!("{{\"tensor_words\":{},\"unique_artifacts\":{},\"bytes\":{},\"leaf_words\":{},\"retained_leaf_origin\":\"{}\"}}",s.tensor_words,s.unique_artifacts,s.bytes,s.leaf_words,s.frozen_leaf_source)}
struct WakeThread(thread::Thread);
impl Wake for WakeThread{fn wake(self:Arc<Self>){self.0.unpark();}fn wake_by_ref(self:&Arc<Self>){self.0.unpark();}}
fn wait<F:Future>(future:F)->F::Output{
    let mut future=pin!(future);let waker=Waker::from(Arc::new(WakeThread(thread::current())));
    let mut cx=Context::from_waker(&waker);
    loop{match future.as_mut().poll(&mut cx){Poll::Ready(v)=>return v,
        Poll::Pending=>thread::park_timeout(Duration::from_millis(100))}}
}
fn read_retained(path:&Path,want:Digest32,output:&Path,name:&str,cap:u64)->R<Vec<u8>>{
    let raw=artifacts::read_file(path,cap).map_err(err)?;
    artifacts::write_new(&output.join(name),&raw).map_err(err)?;
    if Digest32::of_bytes(&raw)!=want{return Err("host-supplied original SHA differs".into());}Ok(raw)
}
struct Args{execute:bool,registration:PathBuf,registration_sha:Digest32,invocation:PathBuf,invocation_sha:Digest32,output:PathBuf}
fn arguments()->R<Args>{
    let a=std::env::args().skip(1).collect::<Vec<_>>();
    if a.len()!=9||!matches!(a[0].as_str(),"--validate-only"|"--execute")
        ||a[1]!="--registration"||a[4]!="--invocation"||a[7]!="--output"{
        return Err("expected exact fixed mode, registration path/SHA, invocation path/SHA and output".into());}
    Ok(Args{execute:a[0]=="--execute",registration:PathBuf::from(&a[2]),registration_sha:hex(&a[3])?,
        invocation:PathBuf::from(&a[5]),invocation_sha:hex(&a[6])?,output:PathBuf::from(&a[8])})
}
fn run(a:&Args)->R<bool>{
    let parent=a.output.parent().ok_or("owned output parent")?;
    artifacts::nonsymlink_absolute(parent).map_err(err)?;
    fs::DirBuilder::new().mode(0o700).create(&a.output).map_err(err)?;
    File::open(parent).and_then(|f|f.sync_all()).map_err(err)?;
    let result:R<bool>=(||{
        let reg_raw=read_retained(&a.registration,a.registration_sha,&a.output,"HOST_REGISTRATION.original.bin",65536)?;
        let inv_raw=read_retained(&a.invocation,a.invocation_sha,&a.output,"INVOCATION.original.bin",66560)?;
        let config=registration(&reg_raw)?;let (request,prepared)=envelope(&inv_raw)?;
        compatible(&config,&request,&prepared)?;
        let native=format!("{{\"operation_id\":{},\"generation\":{},\"request_sha256\":\"{}\",\"payload_sha256\":\"{}\",\"native_intent_digest\":\"{}\",\"tool_id\":{},\"host_scope\":{},\"authority\":\"DENY_ALL\"}}\n",
            json(prepared.intent().cell.operation_id.as_str()),prepared.intent().cell.generation.get(),prepared.request_digest(),
            prepared.intent().arguments_digest,prepared.intent().cell.intent_digest(),json(prepared.intent().tool_id.as_str()),json(prepared.intent().host_scope.as_str()));
        artifacts::write_new(&a.output.join("NATIVE_INTENT_FIELDS.json"),native.as_bytes()).map_err(err)?;
        let worker=BoundedNumericWorker::new(config.clone()).map_err(err)?;
        if !a.execute{
            let cas=Cas::new(config.cas_root.clone()).map_err(err)?;
            if cas.payload(prepared.intent().arguments_digest,66560).map_err(err)?!=inv_raw{
                return Err("actual invocation CAS body differs".into());}
            let (_bodies,summary)=artifacts::resolve_request(&cas,&request).map_err(err)?;
            if summary.frozen_leaf_source!=config.retained_leaf_origin{return Err("actual leaf origin differs".into());}
            let value=format!("{{\"schema\":\"ndu.registered-dispatch.artifact-validation.v1\",\"passed\":true,\"actual_body_summary\":{},\"native_intent_validated\":true,\"new_python_child_calls\":0,\"new_scientific_calls\":0,\"execution_authorized\":false,\"authority\":\"DENY_ALL\"}}\n",summary_json(&summary));
            artifacts::write_new(&a.output.join("VALIDATE_ONLY_RESULT.json"),value.as_bytes()).map_err(err)?;
            print!("{value}");return Ok(true);
        }
        // Exactly one invocation of the published adapter. No fallback to the
        // Python entry, no alternative worker and no automatic retry.
        let value=wait(worker.execute_with_artifacts(prepared.intent().clone())).map_err(err)?;
        value.receipt.validate_against(prepared.intent()).map_err(err)?;
        let r=&value.receipt;
        let terminal_ok=value.complete&&r.execution.status==ExecutionStatusV1::Completed
            &&r.execution.authority==AuthorityPosture::DENY_ALL&&r.tool_outcome.terminal_observed
            &&r.tool_outcome.exit_code==Some(0)&&!r.tool_outcome.retryable;
        let receipt_path=value.output.join("RUNTIME_RECEIPT.original.bin");
        let receipt_file=artifacts::hash_file(&receipt_path,1<<20).map_err(err)?;
        let mut catalog=BTreeMap::new();
        for (name,reference) in &value.artifacts{catalog.insert(name.clone(),ref_json(*reference));}
        let members=catalog.into_iter().map(|(k,v)|format!("{}:{}",json(&k),v)).collect::<Vec<_>>().join(",");
        let exit=r.tool_outcome.exit_code.map_or("null".to_owned(),|x|x.to_string());
        let fields=format!("{{\"operation_id\":{},\"generation\":{},\"intent_digest\":\"{}\",\"payload_kind\":{},\"payload_digest\":\"{}\",\"outcome_digest\":\"{}\",\"status\":{},\"recovery\":{},\"authority\":\"DENY_ALL\",\"terminal_observed\":{},\"exit_code\":{},\"retryable\":{}}}\n",
            json(r.execution.operation_id.as_str()),r.execution.generation.get(),r.execution.intent_digest,
            json(r.execution.final_payload_digest.payload_kind.as_str()),r.execution.final_payload_digest.digest,
            r.tool_outcome.outcome_digest(),json(&format!("{:?}",r.execution.status)),json(&format!("{:?}",r.execution.recovery)),
            r.tool_outcome.terminal_observed,exit,r.tool_outcome.retryable);
        artifacts::write_new(&a.output.join("RUNTIME_RECEIPT_FIELDS.json"),fields.as_bytes()).map_err(err)?;
        let report=format!("{{\"schema\":\"ndu.registered-dispatch.actual-return.v1\",\"passed\":{},\"worker_output\":{},\"body_summary\":{},\"runtime_receipt\":{{\"path\":{},\"artifact\":{}}},\"stdout\":{},\"stderr\":{},\"artifacts\":{{{}}},\"native_receipt_matches_intent\":true,\"authority\":\"DENY_ALL\",\"outer_normal_success_still_required\":true,\"new_adapter_dispatch_calls\":1}}\n",
            terminal_ok,json(value.output.to_str().ok_or("output UTF8")?),summary_json(&value.body_summary),
            json(receipt_path.to_str().ok_or("receipt UTF8")?),ref_json(receipt_file),ref_json(value.stdout),ref_json(value.stderr),members);
        artifacts::write_new(&a.output.join("DISPATCH_RESULT.json"),report.as_bytes()).map_err(err)?;
        println!("{{\"passed\":{},\"dispatch_result\":{},\"new_adapter_dispatch_calls\":1,\"authority\":\"DENY_ALL\"}}",terminal_ok,ref_json(hash(report.as_bytes())));
        Ok(terminal_ok)
    })();
    if let Err(e)=&result{
        let raw=format!("{{\"error\":{},\"automatic_retry\":false,\"original_operation_must_be_reconciled\":true}}\n",json(e));
        if let Err(write_error)=artifacts::write_new(&a.output.join("DISPATCH_FAILURE.json"),raw.as_bytes()){
            eprintln!("additional failure-retention error: {write_error}");
        }
    }
    result
}
fn main(){
    let result=arguments().and_then(|a|run(&a));
    match result{Ok(true)=>{},Ok(false)=>std::process::exit(1),Err(e)=>{eprintln!("{e}");std::process::exit(1)}}
}
