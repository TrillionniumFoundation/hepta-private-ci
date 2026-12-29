//! One-shot Linux process adapter over the actual main execution types.
//! The configured executable/profile are host-owned; request bytes cannot name
//! commands or paths. This does not register a worker in production main.
use crate::artifacts::{self,Cas,BodySummary};
use crate::research_contract::{ArtifactRef,ModelVariant,ResearchRequest};
use crate::request_decode::{decode_invocation,Cursor};
use codex_hepta_types::{AuthorityPosture,Digest32,ExecutionReceiptV1,ExecutionStatusV1,
    NativeExecutionAdapter,RecoveryDispositionV1,RuntimeExecutionError,RuntimeReceiptV1,
    RuntimeToolIntentV1,StableId,ToolOutcomeV1};
use std::{collections::BTreeMap,fs::{self,File,OpenOptions},io::{Read,Write},path::{Path,PathBuf},
    process::{Command,Stdio},sync::{Arc,Mutex,atomic::{AtomicBool,Ordering}},
    future::Future,pin::Pin,task::{Context,Poll,Waker},thread,time::{Duration,Instant,SystemTime,UNIX_EPOCH}};
use std::os::unix::{fs::{DirBuilderExt,OpenOptionsExt},process::CommandExt};

#[derive(Clone,Copy,Debug,Eq,PartialEq)]
pub enum WorkerMode { ArtifactInspection, RetainedNduVjp }
/// No positional cast from main MP1's Text/Audio/Image/Video order and no
/// interpretation of its Q24 integer words as research binary64 is provided.
#[derive(Clone,Copy,Debug,Eq,PartialEq)]
pub enum InputBoundary { ResearchTiavF64, UnsupportedMp1Taiv, UnsupportedMainQ24 }
impl WorkerMode {
    fn tag(self)->u8{match self{Self::ArtifactInspection=>0,Self::RetainedNduVjp=>1}}
    fn argument(self)->&'static str{match self{Self::ArtifactInspection=>"inspect",Self::RetainedNduVjp=>"retained-ndu-vjp"}}
}
#[derive(Clone,Debug)]
pub struct PinnedFile {pub path:PathBuf,pub reference:ArtifactRef}
impl PinnedFile {
    fn read(&self,cap:u64)->Result<Vec<u8>,RuntimeExecutionError>{
        let raw=artifacts::read_file(&self.path,cap).map_err(io_error)?;
        if self.reference.bytes!=raw.len() as u64||self.reference.digest!=Digest32::of_bytes(&raw){return Err(fail("registered file identity differs"));}Ok(raw)
    }
}
/// Values are supplied by the authorized host configuration, not by a caller's
/// request. A matching digest proves no approval by itself. No default exists.
#[derive(Clone,Debug)]
pub struct WorkerRegistration {
    pub mode:WorkerMode,pub input_boundary:InputBoundary,pub tool_id:StableId,pub host_scope:StableId,pub payload_kind:StableId,
    pub source_manifest:Digest32,pub environment_manifest:Digest32,
    pub numerical_profile:Digest32,pub prior_qualification:Digest32,pub retained_leaf_origin:Digest32,
    pub python:PinnedFile,pub entry:PinnedFile,pub profile:PinnedFile,
    pub cas_root:PathBuf,pub owned_runs:PathBuf,
}
#[derive(Clone)]
pub struct BoundedNumericWorker {config:WorkerRegistration}
#[derive(Debug)]
pub struct WorkerReturn {
    pub receipt:RuntimeReceiptV1,pub output:PathBuf,pub complete:bool,
    pub artifacts:BTreeMap<String,ArtifactRef>,pub body_summary:BodySummary,
    pub stdout:ArtifactRef,pub stderr:ArtifactRef,
}
fn fail(message:&str)->RuntimeExecutionError{RuntimeExecutionError::Transport(message.to_owned())}
fn io_error(e:std::io::Error)->RuntimeExecutionError{RuntimeExecutionError::Transport(e.to_string())}
fn json_text(s:&str)->String{
    let mut out=String::from("\"");for c in s.chars(){match c{
        '"'=>out.push_str("\\\""),'\\'=>out.push_str("\\\\"),c if c<' '=>out.push_str(&format!("\\u{:04x}",c as u32)),
        c=>out.push(c)}}out.push('"');out
}
fn epoch_ms()->Result<u64,RuntimeExecutionError>{
    u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH).map_err(|_|fail("system clock"))?.as_millis()).map_err(|_|fail("clock range"))
}
fn directory(path:&Path)->Result<(),RuntimeExecutionError>{
    fs::DirBuilder::new().mode(0o700).create(path).map_err(io_error)?;
    File::open(path.parent().ok_or_else(||fail("owned parent"))?).and_then(|f|f.sync_all()).map_err(io_error)
}

impl BoundedNumericWorker {
    pub fn new(config:WorkerRegistration)->Result<Self,RuntimeExecutionError>{
        if config.input_boundary!=InputBoundary::ResearchTiavF64{return Err(RuntimeExecutionError::Rejected);}
        for path in [&config.owned_runs,&config.cas_root]{artifacts::nonsymlink_absolute(path).map_err(io_error)?;
            if !path.is_dir(){return Err(fail("registered directory missing"));}}
        for d in [config.source_manifest,config.environment_manifest,config.numerical_profile,
            config.prior_qualification,config.retained_leaf_origin]{if d.is_zero(){return Err(fail("unidentified registration"));}}
        config.python.read(32<<20)?;config.entry.read(1<<20)?;config.profile.read(1<<20)?;
        Ok(Self{config})
    }
    fn admit(&self,intent:&RuntimeToolIntentV1,r:&ResearchRequest)->Result<(),RuntimeExecutionError>{
        let c=&self.config;
        if intent.tool_id!=c.tool_id||intent.host_scope!=c.host_scope||intent.cell.final_payload.payload_kind!=c.payload_kind
            ||r.source_manifest!=c.source_manifest||r.environment_manifest!=c.environment_manifest
            ||r.numerical_profile!=c.numerical_profile||r.prior_qualification!=c.prior_qualification{
            return Err(fail("request is outside the configured producer/profile/route"));}
        // The compiled descriptor also knows N1/actor23. This operation does not.
        if r.variant!=ModelVariant::Learned22||r.batch!=2{return Err(fail("this worker admits learned22 N2 only"));}
        if intent.cell.deadline_ms<=epoch_ms()?{return Err(fail("expired before admission"));}
        if c.mode==WorkerMode::RetainedNduVjp && (r.resources.cpu_millis<50_000||r.resources.memory_bytes<256<<20
            ||r.resources.retained_bytes<512<<20){return Err(fail("insufficient fixed scientific family budget"));}
        Ok(())
    }
    /// Full result interface. `execute` below returns the same real native
    /// receipt; the complete result catalog and original files remain here.
    pub fn execute_with_artifacts(&self,intent:RuntimeToolIntentV1)->impl Future<Output=Result<WorkerReturn,RuntimeExecutionError>>+Send {
        let this=self.clone();Background::new(move||this.execute_blocking(intent))
    }
    fn execute_blocking(&self,intent:RuntimeToolIntentV1)->Result<WorkerReturn,RuntimeExecutionError>{
        intent.validate().map_err(RuntimeExecutionError::InvalidIntent)?;
        let cas=Cas::new(self.config.cas_root.clone()).map_err(io_error)?;
        let payload=cas.payload(intent.arguments_digest,66_560).map_err(io_error)?;
        let (request,prepared)=decode_invocation(&payload,&intent).map_err(|e|fail(e.0))?;
        self.admit(&intent,&request)?;
        self.config.python.read(32<<20)?;let entry=self.config.entry.read(1<<20)?;
        let profile=self.config.profile.read(1<<20)?;
        let (bodies,summary)=artifacts::resolve_request(&cas,&request).map_err(io_error)?;
        if summary.frozen_leaf_source!=self.config.retained_leaf_origin{return Err(fail("retained scalar provenance differs"));}
        // Same key never silently spawns again, including an unknown/failed
        // prior operation. Reconciliation is an explicit host read-only path.
        let key=Digest32::of_parts(&[intent.tool_id.as_str().as_bytes(),b"\0",intent.idempotency_key.as_str().as_bytes()]);
        let output=self.config.owned_runs.join(format!("{key}"));
        if output.exists(){return Err(RuntimeExecutionError::Indeterminate);}
        directory(&output)?;
        let result=self.run_claimed(&intent,&prepared,&request,&payload,&entry,&profile,bodies,summary,&output);
        if let Err(error)=&result{
            // Already observed process/stream prefixes are never discarded.
            let text=format!("{{\"adapter_error\":{},\"fresh_retry_allowed\":false}}\n",json_text(&format!("{error}")));
            let _=artifacts::write_new(&output.join("ADAPTER_FAILURE.json"),text.as_bytes());
        }
        result
    }
    #[allow(clippy::too_many_arguments)]
    fn run_claimed(&self,intent:&RuntimeToolIntentV1,prepared:&crate::runtime_envelope::PreparedRequest,
        request:&ResearchRequest,payload:&[u8],_entry:&[u8],profile:&[u8],bodies:BTreeMap<Digest32,Vec<u8>>,
        summary:BodySummary,output:&Path)->Result<WorkerReturn,RuntimeExecutionError>{
        artifacts::write_new(&output.join("REQUEST.bin"),payload).map_err(io_error)?;
        artifacts::write_new(&output.join("REGISTERED_PROFILE.original.json"),profile).map_err(io_error)?;
        directory(&output.join("inputs"))?;
        for (sha,raw) in bodies{artifacts::write_new(&output.join("inputs").join(format!("{sha}.blob")),&raw).map_err(io_error)?;}
        let now=epoch_ms()?;
        let allowed=request.resources.wall_millis.min(intent.cell.deadline_ms.saturating_sub(now));
        if allowed==0{return Err(fail("deadline after input preservation"));}
        let start=Instant::now();let stopped=Arc::new(AtomicBool::new(false));
        let mut command=Command::new(&self.config.python.path);
        command.args(["-I","-B"]).arg(&self.config.entry.path)
            .arg("--mode").arg(self.config.mode.argument())
            .arg("--request").arg(output.join("REQUEST.bin"))
            .arg("--input-root").arg(output.join("inputs"))
            .arg("--output").arg(output.join("science"))
            .arg("--profile").arg(output.join("REGISTERED_PROFILE.original.json"))
            .arg("--profile-sha256").arg(self.config.profile.reference.digest.to_string())
            .arg("--wall-millis").arg(allowed.to_string())
            .current_dir(output).env_clear().env("PATH","/usr/bin:/bin")
            .env("PYTHONNOUSERSITE","1").env("PYTHONDONTWRITEBYTECODE","1")
            .env("OMP_NUM_THREADS","1").env("OPENBLAS_NUM_THREADS","1")
            .env("MKL_NUM_THREADS","1").env("NUMEXPR_NUM_THREADS","1")
            .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).process_group(0);
        // The registered normal host job ID is only provenance, not authority.
        if let Some(id)=std::env::var_os("HEPTA_RUNTIME_JOB_ID"){command.env("HEPTA_RUNTIME_JOB_ID",id);}
        let child=command.spawn().map_err(io_error)?;let pid=child.id();
        let mut guard=ChildGuard{child,armed:true};
        artifacts::write_new(&output.join("SPAWN.original.txt"),format!("pid={pid}\nmode={}\n",self.config.mode.argument()).as_bytes()).map_err(io_error)?;
        let out=guard.child.stdout.take().ok_or_else(||fail("stdout pipe"))?;
        let err=guard.child.stderr.take().ok_or_else(||fail("stderr pipe"))?;
        let out_thread=stream_thread(out,output.join("stdout.original"),stopped.clone());
        let err_thread=stream_thread(err,output.join("stderr.original"),stopped.clone());
        let mut timed_out=false;
        let status=loop{
            if stopped.load(Ordering::SeqCst)||start.elapsed()>=Duration::from_millis(allowed){
                timed_out=true;kill_group(pid);break guard.child.wait().map_err(io_error)?;
            }
            if let Some(status)=guard.child.try_wait().map_err(io_error)?{break status;}
            thread::sleep(Duration::from_millis(10));
        };
        // The fixed worker reaps its native child before normal exit. An open
        // inherited pipe after terminal status is still bounded by this same
        // deadline; only then stop the owned process group. No fresh retry.
        while !out_thread.is_finished()||!err_thread.is_finished(){
            if stopped.load(Ordering::SeqCst)||start.elapsed()>=Duration::from_millis(allowed){
                timed_out=true;kill_group(pid);break;
            }
            thread::sleep(Duration::from_millis(10));
        }
        guard.armed=false;
        let stdout=out_thread.join().map_err(|_|fail("stdout collector panicked"))?.map_err(io_error)?;
        let stderr=err_thread.join().map_err(|_|fail("stderr collector panicked"))?.map_err(io_error)?;
        let mut catalog=BTreeMap::new();let mut complete=false;let mut validation_error=None;
        if status.success()&&!timed_out{
            match read_catalog(&output.join("science"),self.config.mode,intent,prepared.request_digest(),request.resources.retained_bytes){
                Ok(value)=>{catalog=value;complete=true;}
                Err(error)=>validation_error=Some(error.to_string()),
            }
        }
        if start.elapsed()>=Duration::from_millis(allowed){complete=false;timed_out=true;}
        let tool_outcome=ToolOutcomeV1{terminal_observed:true,exit_code:status.code(),stdout_digest:Some(stdout.digest),
            stderr_digest:Some(stderr.digest),retryable:false};
        let receipt=RuntimeReceiptV1{execution:ExecutionReceiptV1{operation_id:intent.cell.operation_id.clone(),
            intent_digest:intent.cell.intent_digest(),generation:intent.cell.generation,
            final_payload_digest:intent.cell.final_payload.clone(),outcome_digest:Some(tool_outcome.outcome_digest()),
            status:if complete{ExecutionStatusV1::Completed}else{ExecutionStatusV1::Failed},
            recovery:if complete{RecoveryDispositionV1::None}else{RecoveryDispositionV1::ReconcileSameOperation},
            authority:AuthorityPosture::DENY_ALL},tool_outcome};
        receipt.validate_against(intent).map_err(RuntimeExecutionError::InvalidIntent)?;
        let process=format!("complete={complete}\nexit_code={:?}\ntimed_out={timed_out}\nwall_millis={}\nvalidation_error={validation_error:?}\nstdout_bytes={}\nstdout_sha256={}\nstderr_bytes={}\nstderr_sha256={}\n",
            status.code(),start.elapsed().as_millis(),stdout.bytes,stdout.digest,stderr.bytes,stderr.digest);
        artifacts::write_new(&output.join("PROCESS.original.txt"),process.as_bytes()).map_err(io_error)?;
        artifacts::write_new(&output.join("RUNTIME_RECEIPT.original.bin"),&receipt_bytes(&receipt)).map_err(io_error)?;
        Ok(WorkerReturn{receipt,output:output.to_owned(),complete,artifacts:catalog,body_summary:summary,stdout,stderr})
    }
}
impl NativeExecutionAdapter for BoundedNumericWorker {
    fn execute(&self,intent:RuntimeToolIntentV1)->impl Future<Output=Result<RuntimeReceiptV1,RuntimeExecutionError>>+Send{
        let future=self.execute_with_artifacts(intent);async move{Ok(future.await?.receipt)}
    }
}

fn kill_group(pid:u32){
    if let Ok(pid)=i32::try_from(pid){
        // Only a child started above with process_group(0), never caller input.
        unsafe{libc::kill(-pid,libc::SIGKILL);}
    }
}
fn stream_thread(mut stream:impl Read+Send+'static,path:PathBuf,stop:Arc<AtomicBool>)
    ->thread::JoinHandle<std::io::Result<ArtifactRef>>{
    thread::spawn(move||{
        let result=(||{
            let mut file=OpenOptions::new().write(true).create_new(true).mode(0o600).open(&path)?;
            let mut n=0u64;let mut block=[0u8;65_536];
            loop{let k=stream.read(&mut block)?;if k==0{break;}
                // Every returned chunk is written before testing the limit.
                file.write_all(&block[..k])?;n+=k as u64;
                if n>1<<20{file.sync_all()?;return Err(std::io::Error::other("complete stream exceeded 1 MiB cap"));}}
            file.sync_all()?;drop(file);artifacts::hash_file(&path,(1<<20)+65_536)
        })();if result.is_err(){stop.store(true,Ordering::SeqCst);}result
    })
}

pub fn read_catalog(root:&Path,mode:WorkerMode,intent:&RuntimeToolIntentV1,request:Digest32,cap:u64)
    ->Result<BTreeMap<String,ArtifactRef>,RuntimeExecutionError>{
    let raw=artifacts::read_file(&root.join("RETURN_INDEX.bin"),1<<20).map_err(io_error)?;
    let mut c=Cursor::new(&raw);
    let wire=|e:crate::request_decode::WireError|fail(e.0);
    c.literal(b"hepta.ndu.worker-return.v1\0").map_err(wire)?;
    if c.u8().map_err(wire)?!=mode.tag()||c.u8().map_err(wire)?!=1{return Err(fail("worker lane or success marker"));}
    let n=usize::from(c.u16().map_err(wire)?);let op=c.text(n).map_err(wire)?;
    if op!=intent.cell.operation_id.as_str()||c.u64().map_err(wire)?!=intent.cell.generation.get()
        ||c.digest().map_err(wire)?!=request||c.digest().map_err(wire)?!=intent.arguments_digest{return Err(fail("return operation/request binding"));}
    let count=c.u32().map_err(wire)?;if count==0||count>4096{return Err(fail("result file count"));}
    let mut entries=BTreeMap::new();let mut total=raw.len() as u64;let mut previous=String::new();
    for _ in 0..count{let n=usize::from(c.u16().map_err(wire)?);let name=c.text(n).map_err(wire)?;
        if name<=previous||name=="RETURN_INDEX.bin"{return Err(fail("strict sorted distinct result files"));}previous=name.clone();
        let expected=c.artifact().map_err(wire)?;total=total.checked_add(expected.bytes).ok_or_else(||fail("result sum overflow"))?;
        if total>cap{return Err(fail("complete result byte budget"));}
        let path=artifacts::relative(root,&name).map_err(io_error)?;
        if artifacts::hash_file(&path,cap).map_err(io_error)?!=expected{return Err(fail("complete result artifact bytes differ"));}
        entries.insert(name,expected);
    }c.end().map_err(wire)?;
    for name in ["RESULT.json","PROCESS.json","SOURCE_AFTER.json","ARTIFACTS.zip","ARCHIVE_RECEIPT.json","FINAL_STATUS.json"]{
        if !entries.contains_key(name){return Err(fail("required complete worker originals"));}}
    if mode==WorkerMode::RetainedNduVjp{for name in ["records/GROUP_CLOSE.json","FINAL_CALL_INDEX.json","TYPED_READBACK.json","NUMERICAL_RESULT.json"]{
        if !entries.contains_key(name){return Err(fail("complete grouped numerical return required"));}}}
    let mut actual=Vec::new();enumerate(root,root,&mut actual)?;actual.sort();
    let mut wanted=entries.keys().cloned().collect::<Vec<_>>();wanted.push("RETURN_INDEX.bin".to_owned());wanted.sort();
    if actual!=wanted{return Err(fail("complete result catalog omits or adds an original"));}
    Ok(entries)
}
fn enumerate(root:&Path,path:&Path,out:&mut Vec<String>)->Result<(),RuntimeExecutionError>{
    if out.len()>4096{return Err(fail("bounded output enumeration"));}
    for item in fs::read_dir(path).map_err(io_error)?{
        let p=item.map_err(io_error)?.path();let m=fs::symlink_metadata(&p).map_err(io_error)?;
        if m.file_type().is_symlink(){return Err(fail("output symlink"));}
        if m.is_dir(){enumerate(root,&p,out)?;}else if m.is_file(){
            let n=p.strip_prefix(root).map_err(|_|fail("output scope"))?.to_str().ok_or_else(||fail("output UTF8"))?;
            artifacts::relative(root,n).map_err(io_error)?;out.push(n.to_owned());
        }else{return Err(fail("non-regular output"));}
    }Ok(())
}
struct ChildGuard{child:std::process::Child,armed:bool}
impl Drop for ChildGuard{fn drop(&mut self){if self.armed{kill_group(self.child.id());let _=self.child.wait();}}}
fn receipt_bytes(r:&RuntimeReceiptV1)->Vec<u8>{
    let mut v=b"hepta.ndu.native-receipt.v1\0".to_vec();
    for s in [r.execution.operation_id.as_str(),r.execution.final_payload_digest.scope_id.as_str(),r.execution.final_payload_digest.payload_kind.as_str()]{
        v.extend_from_slice(&(s.len() as u16).to_be_bytes());v.extend_from_slice(s.as_bytes());}
    v.extend_from_slice(&r.execution.generation.get().to_be_bytes());
    for d in [r.execution.intent_digest,r.execution.final_payload_digest.digest,r.tool_outcome.outcome_digest()]{v.extend_from_slice(d.as_array());}
    v.push(if r.execution.status==ExecutionStatusV1::Completed{1}else{0});
    v.push(u8::from(r.tool_outcome.terminal_observed));
    if let Some(code)=r.tool_outcome.exit_code{v.push(1);v.extend_from_slice(&code.to_be_bytes());}else{v.push(0);}
    for d in [r.tool_outcome.stdout_digest,r.tool_outcome.stderr_digest]{if let Some(d)=d{v.push(1);v.extend_from_slice(d.as_array());}else{v.push(0);}}
    v.extend_from_slice(b"DENY_ALL\0NO_FRESH_RETRY\0");v
}

struct Shared<T>{value:Option<T>,waker:Option<Waker>}
struct Background<T>{shared:Arc<Mutex<Shared<Result<T,RuntimeExecutionError>>>>}
impl<T:Send+'static> Background<T>{
    fn new(f:impl FnOnce()->Result<T,RuntimeExecutionError>+Send+'static)->Self{
        let shared=Arc::new(Mutex::new(Shared{value:None,waker:None}));let other=shared.clone();
        thread::spawn(move||{let value=std::panic::catch_unwind(std::panic::AssertUnwindSafe(f))
            .unwrap_or_else(|_|Err(fail("isolated adapter thread panicked; reconcile original operation")));
            let waker={let mut s=other.lock().unwrap_or_else(|e|e.into_inner());s.value=Some(value);s.waker.take()};if let Some(w)=waker{w.wake();}});
        Self{shared}
    }
}
impl<T> Future for Background<T>{type Output=Result<T,RuntimeExecutionError>;
    fn poll(self:Pin<&mut Self>,cx:&mut Context<'_>)->Poll<Self::Output>{let mut s=self.shared.lock().unwrap_or_else(|e|e.into_inner());
        if let Some(value)=s.value.take(){Poll::Ready(value)}else{s.waker=Some(cx.waker().clone());Poll::Pending}}
}
