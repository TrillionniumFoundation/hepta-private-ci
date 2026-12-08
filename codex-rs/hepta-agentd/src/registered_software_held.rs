//! Linux-only prestarted registered actor. The fixed bootstrap blocks before
//! importing any task implementation. Only a private live FinalUse entry may
//! release its one bounded header; process waiting is outside that fence.
use super::*;
use crate::research_learning_namespace::ResearchProgramDispatchEntryV1;
use rustix::fs::{OFlags,fcntl_getfl,fcntl_setfl};
use rustix::process::{Pid,Signal,WaitId,WaitIdOptions,kill_process_group,test_kill_process_group,waitid};
use std::collections::BTreeMap;
use std::io::Write;
use std::os::unix::fs::{MetadataExt,OpenOptionsExt,PermissionsExt};
use std::os::unix::process::CommandExt;
use std::process::{ChildStdin,ExitStatus,Stdio};

const BOOTSTRAP:&str=r#"import sys,os,signal,hashlib,json,runpy
from pathlib import Path
root=Path(sys.argv[1]);limit=int(sys.argv[2]);expected=sys.argv[3];pins_sha=sys.argv[4];workload_sha=sys.argv[5]
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.setitimer(signal.ITIMER_REAL,limit/1e9)
with (root/'HOLD-READY.json').open('x') as ready:
    json.dump(dict(schema='hepta.held-registered-program-ready.v1',pid=os.getpid(),request_sha256=expected,input_bytes_read=0),ready)
    ready.flush();os.fsync(ready.fileno())
head=sys.stdin.buffer.read(65)
assert head==expected.encode('ascii')+b'\n' and sys.stdin.buffer.read(1)==b''
raw=(root/'request.json').read_bytes()
assert raw[-1:]==b'\n' and hashlib.sha256(raw[:-1]).hexdigest()==expected
pins_raw=(root/'HELD-SOURCE-PINS.json').read_bytes()
assert hashlib.sha256(pins_raw).hexdigest()==pins_sha
pins=json.loads(pins_raw);assert type(pins) is dict and 1<=len(pins)<=64
for name,digest in pins.items():
    path=Path(name);assert not path.is_absolute() and all(p not in ('..','.') for p in path.parts)
    data=(root/'package'/path).read_bytes();assert len(data)<=512*1024 and hashlib.sha256(data).hexdigest()==digest
import site
site.main()
sys.path.insert(0,str(root/'package'));sys.stdin=(root/'request.json').open('r')
sys.argv=['registered-software-action','execute','--workload',str(root/'workload.json'),'--workload-sha',workload_sha,'--directory',str(root/'actor-result')]
runpy.run_module('experiments.verification_cell_verify1.software_action',run_name='__main__')
"#;
#[path="registered_software_held_finish.rs"]
mod finish;
pub(crate) use finish::CapturedHeldRegisteredProgramV1;

struct OriginalHeaderRelease {
    written:std::io::Result<usize>,witness:VerifiedUseTokenWitnessV1,elapsed_nanos:u128,
}
impl OriginalHeaderRelease {
    fn checked(&self) -> SemanticPredictionResultV1<()> {
        match &self.written {
            Ok(65)=>Ok(()),Ok(_)=>Err("original held header was partial; never send again".into()),
            Err(error)=>Err(format!("original held header failed; never send again: {error}").into()),
        }
    }
    fn report(&self) -> serde_json::Value {serde_json::json!({"actual_bytes_written":self.written.as_ref().ok(),
        "original_write_error":self.written.as_ref().err().map(ToString::to_string),"actual_dispatch_witness":self.witness,
        "elapsed_nanos":self.elapsed_nanos,"write_calls":1,"automatic_retry":false})}
}

pub(crate) struct HeldRegisteredSoftwareV1 {
    request:RegisteredSoftwareActionRequestV1,binding:codex_hepta_contracts::FinalUseBinding,basis:RegisteredExecutionBasisV1,
    path:PathBuf,child:Option<Child>,stdin:Option<ChildStdin>,stdout:File,stderr:File,
    started:Instant,maximum_elapsed:Duration,preparation:Vec<u8>,prepared:SemanticPredictionResultV1<()>,
    release:Option<OriginalHeaderRelease>,
}

impl StagedRegisteredSoftwareV1 {
    /// Staging and this spawn run before acquiring a live Memory/source entry.
    /// The selected program is not imported or executed by this preparation.
    pub(crate) fn prepare_held(self,sources:&BTreeMap<PathBuf,Digest32>) -> SemanticPredictionResultV1<HeldRegisteredSoftwareV1> {
        if !matches!(self.basis,RegisteredExecutionBasisV1::ResearchLearnedDecision {..}) {
            return Err("held worker is exclusive to the new learned research profile".into());
        }
        let input=public_canonical_bytes(&serde_json::to_value(&self.request)?)?;
        let request_sha=Digest32::of_bytes(&input);
        if self.binding.request_sha256!=request_sha.into_array() {return Err("held worker request differs from exact FinalUse binding".into());}
        let pins=sources.iter().map(|(name,digest)| {
            if name.is_absolute() || name.components().any(|p|!matches!(p,std::path::Component::Normal(_))) {
                return Err("held source path escapes its private package".into());
            }
            read_pinned(&self.path.join("package").join(name),*digest,512*1024)?;
            Ok((name.to_str().ok_or("source path is not UTF-8")?.to_owned(),digest.to_string()))
        }).collect::<SemanticPredictionResultV1<BTreeMap<_,_>>>()?;
        if !(1..=64).contains(&pins.len()) {return Err("bounded complete held source manifest required".into());}
        let pins=serde_json::to_vec(&pins)?;write_new(&self.path.join("HELD-SOURCE-PINS.json"),&pins)?;
        let preparation=serde_json::to_vec(&serde_json::json!({"schema":"hepta.original-held-registered-program-preparation.v1",
            "request_sha256":request_sha.to_string(),"source_pins_sha256":Digest32::of_bytes(&pins).to_string(),
            "bootstrap_sha256":Digest32::of_bytes(BOOTSTRAP.as_bytes()).to_string(),"binding":self.binding,
            "maximum_elapsed_nanos":self.maximum_elapsed.as_nanos(),"input_bytes_sent":0,
            "program_execution_started":false,"containment":"new original process group; fixed registered fixture, not OS sandbox"}))?;
        write_new(&self.path.join("HELD-PREPARATION.json"),&preparation)?;
        let open_output=|name:&str| -> SemanticPredictionResultV1<File> {
            let file=std::fs::OpenOptions::new().read(true).write(true).custom_flags((OFlags::NOFOLLOW|OFlags::CLOEXEC).bits() as i32)
                .open(self.path.join(name))?;
            let metadata=file.metadata()?;
            if !metadata.is_file() || metadata.len()!=0 || metadata.nlink()!=1 || metadata.permissions().mode()&0o077!=0 {
                return Err("original empty private held output required".into());
            }Ok(file)
        };
        let stdout=open_output("stdout.json")?;let stderr=open_output("stderr.log")?;
        File::open(&self.path)?.sync_all()?;
        let mut command=Command::new(self.command.get_program());
        command.args(["-I","-B","-S","-c",BOOTSTRAP]).arg(&self.path).arg(self.maximum_elapsed.as_nanos().to_string())
            .arg(request_sha.to_string()).arg(Digest32::of_bytes(&pins).to_string()).arg(self.basis.workload().to_string())
            .current_dir(&self.path).env_remove("PYTHONPATH").stdin(Stdio::piped())
            .stdout(Stdio::from(stdout.try_clone()?)).stderr(Stdio::from(stderr.try_clone()?)).process_group(0);
        let started=Instant::now();
        let child=match command.spawn() {
            Ok(child)=>child,
            Err(error)=> {
                let archive=write_new(&self.path.join("HELD-SPAWN-ERROR.json"),&serde_json::to_vec(&serde_json::json!({
                    "child_started":false,"error":error.to_string(),"automatic_retry":false}))?);
                return Err(format!("held child spawn: {error}; archive: {archive:?}").into());
            }
        };
        let mut value=HeldRegisteredSoftwareV1 {request:self.request,binding:self.binding,basis:self.basis,path:self.path,
            child:Some(child),stdin:None,stdout,stderr,started,maximum_elapsed:self.maximum_elapsed,preparation,prepared:Ok(()),release:None};
        value.stdin=value.child.as_mut().and_then(|child|child.stdin.take());
        // After actual spawn, retain this live object even if setup/archive
        // fails; it owns the same child until finish or acknowledged Drop.
        value.prepared=(|| -> SemanticPredictionResultV1<()> {
            let input=value.stdin.as_ref().ok_or("held child stdin absent")?;
            fcntl_setfl(input,fcntl_getfl(input)?|OFlags::NONBLOCK)?;
            write_new(&value.path.join("HELD-STARTED.json"),&serde_json::to_vec(&serde_json::json!({
                "pid":value.child.as_ref().ok_or("held child absent")?.id(),"process_group":"same original PID",
                "preparation_sha256":Digest32::of_bytes(&value.preparation).to_string(),"input_bytes_sent":0}))?)?;
            File::open(&value.path)?.sync_all()?;Ok(())
        })();Ok(value)
    }
}

impl HeldRegisteredSoftwareV1 {
    pub(crate) fn preparation_report(&self) -> serde_json::Value {serde_json::json!({
        "original_preparation":self.preparation,"pid":self.child.as_ref().map(Child::id),
        "preparation_error":self.prepared.as_ref().err().map(ToString::to_string),
        "original_header_release":self.release.as_ref().map(OriginalHeaderRelease::report)})}
    pub(crate) fn require_prepared(&self) -> SemanticPredictionResultV1<()> {
        self.prepared.as_ref().map_err(|error|format!("original held preparation failed: {error}"))?;
        if self.release.is_some() || self.stdin.is_none() || self.started.elapsed()>=self.maximum_elapsed {
            return Err("held worker is no longer an unused bounded preparation".into());
        }Ok(())
    }
    /// One nonblocking <= PIPE_BUF write and EOF only. No fsync, source I/O,
    /// retry, process spawn or wait occurs inside the kernel dispatch fence.
    pub(crate) fn release_from_entry(&mut self,entry:&ResearchProgramDispatchEntryV1<'_>) -> SemanticPredictionResultV1<()> {
        self.require_prepared()?;entry.require_binding(&self.binding)?;
        let started=Instant::now();let mut input=self.stdin.take().ok_or("original held input missing")?;
        let header=format!("{}\n",Digest32::from_array(self.binding.request_sha256));
        let written=input.write(header.as_bytes());drop(input);
        self.release=Some(OriginalHeaderRelease {written,witness:entry.witness().clone(),elapsed_nanos:started.elapsed().as_nanos()});
        self.release.as_ref().ok_or("original release capture absent")?.checked()
    }
    fn original_pid(&self) -> SemanticPredictionResultV1<Pid> {
        let pid=self.child.as_ref().ok_or("original held child absent")?.id();
        if pid<=1 {return Err("invalid original held process group".into());}
        Ok(Pid::from_raw(i32::try_from(pid)?).ok_or("invalid original held PID")?)
    }
    fn probe_unreaped(&self) -> SemanticPredictionResultV1<bool> {
        Ok(waitid(WaitId::Pid(self.original_pid()?),WaitIdOptions::EXITED|WaitIdOptions::NOHANG|WaitIdOptions::NOWAIT)?.is_some())
    }
    fn terminate_and_reap(&mut self) -> (Option<ExitStatus>,serde_json::Value) {
        let pid=self.child.as_ref().map(Child::id);
        self.stdin.take();
        let known=self.probe_unreaped();
        let group=self.original_pid();
        // WNOWAIT keeps our leader PID reserved until this one group signal.
        // If another reaper lost that custody, do not signal a reused PID.
        let signalled=match (&known,&group) {
            (Ok(_),Ok(group))=>kill_process_group(*group,Signal::KILL).map_err(|error|error.to_string()),
            _=>Err("original unreaped leader custody unavailable; no signal to a possibly reused group".into()),
        };
        let waited=match (known,self.child.take()) {
            (Ok(_),Some(mut child))=>child.wait().map_err(|error|error.to_string()),
            _=>Err("original child wait acknowledgement unavailable".into()),
        };
        let gone=group.map(|group|matches!(test_kill_process_group(group),Err(rustix::io::Errno::SRCH)));
        let status=waited.as_ref().ok().copied();
        (status,serde_json::json!({"original_pid":pid,"original_group":pid,"group_signal":signalled,"original_wait":waited.map(|status|status.to_string()),
            "group_absence_observed":gone.as_ref().ok(),"group_probe_error":gone.as_ref().err().map(ToString::to_string),
            "boundary":"no post-reap group signal; unknown descendants never become success"}))
    }
}
impl Drop for HeldRegisteredSoftwareV1 {
    fn drop(&mut self) {
        if self.child.is_some() {
            let (_,cleanup)=self.terminate_and_reap();
            if let Ok(bytes)=serde_json::to_vec(&serde_json::json!({"schema":"hepta.original-held-program-abandoned.v1",
                "preparation":self.preparation_report(),"cleanup":cleanup,"outcome":"UNKNOWN","automatic_retry":false})) {
                let _=write_new(&self.path.join("HELD-ABANDONED.json"),&bytes);
            }
        }
    }
}

#[cfg(test)]
#[path="registered_software_held_tests.rs"]
mod tests;
