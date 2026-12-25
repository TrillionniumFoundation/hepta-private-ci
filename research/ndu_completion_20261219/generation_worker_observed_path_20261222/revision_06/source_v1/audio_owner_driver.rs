//! Opt-in bridge to one already-owned Python process. Never spawns or kills it.
//! The original Python Owner retains launch, cancellation, wait and ECHILD duties.
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use serde_json::{Value, json};
use codex_hepta_types::Digest32;
use crate::model_worker::{DriverModelHandle, DriverRunObservation, Error, ModelDriver,
    ModelManifest, WorkerRequest};
use super::{AudioTextCompletionValidatorV1, AudioTextValidationIoV1, Binding, artifact};
#[path = "audio_owner_io.rs"]
mod io;
use io::{Mailbox, Pin};

const PROFILE: &str = "hepta.omni.audio-owned-mailbox.v1";
const MEMORY: &str = "hepta.omni.single-owner-observed-memory.v1";

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum AudioMemoryAdmissionV1 {
    /// Existing RSS and allocator counters cannot establish this.
    #[default]
    ExactSelectedModel,
    /// Explicit completed-observation profile. It charges the selected model
    /// process peak (all its threads) plus the sole visible GPU capacity.
    /// Owner RUSAGE_CHILDREN includes older waited children; it may overcharge.
    /// Neither future enforcement, exact attribution, nor a process-tree sum.
    ObservedOwnerUpperBound,
}
#[derive(Default)]
struct Shared { prepared: Option<Binding>, cancel_attempted: bool,
    cancel_reason: Option<String>, closed: bool }
struct Inner { io: Mutex<Mailbox>, shared: Mutex<Shared>, run_id: String,
    ready: Value, ready_pin: Pin, owner_ready_pin: Pin, manifest: ModelManifest, report: PathBuf }

#[derive(Clone)]
pub struct AudioOwnerControlV1(Arc<Inner>);
impl AudioOwnerControlV1 {
    pub fn report_path(&self) -> &Path { &self.0.report }
    /// Preparation has no backend effect. Only the validated existing Emit
    /// object can supply a binding; result/usage fields are never arguments.
    pub fn prepare(&self, validator: &AudioTextCompletionValidatorV1) -> Result<(), String> {
        let mut state = self.0.shared.lock().map_err(|_| "control mutex")?;
        if state.closed || state.prepared.is_some() || state.cancel_attempted {
            return Err("one prepared audio request".into());
        }
        if validator.report_path != self.0.report
            || validator.binding.model_digest != self.0.manifest.model_digest
            || validator.binding.model_manifest_digest != text(&self.0.ready, "manifest_digest")? {
            return Err("prepared request differs from actual READY".into());
        }
        state.prepared = Some(validator.binding.clone());
        Ok(())
    }
    pub fn cancel(&self) -> Result<(), String> { self.stop("host_cancelled") }
    fn stop(&self, reason: &str) -> Result<(), String> {
        let mut state = self.0.shared.lock().map_err(|_| "control mutex")?;
        if state.closed { return Err("owner already terminal".into()); }
        if state.cancel_attempted { return Err("cancel attempt already consumed".into()); }
        state.cancel_attempted = true;
        state.cancel_reason = Some(reason.into());
        drop(state);
        self.0.io.lock().map_err(|_| "mailbox mutex")?.write("CANCEL.json",
            &json!({"schema":format!("{PROFILE}.cancel"),"run_id":self.0.run_id,"reason":reason}))?;
        Ok(())
    }
}

pub struct AudioOwnerDriverV1 {
    control: AudioOwnerControlV1, memory: AudioMemoryAdmissionV1,
    load_attempted: bool, loaded: bool, run_attempted: bool,
    terminal_seen: bool, attach_pin: Option<Pin>, load_memory: Option<Value>,
    pub last_error: Option<String>,
    pub terminal_record: Option<Value>,
    pub artifact_io: AudioTextValidationIoV1,
    pub dispatch_wall_ns: u128,
}
impl AudioOwnerDriverV1 {
    /// Caller supplies only expected source/run identities and an explicit
    /// accounting profile. All model/usage/terminal facts come from held files.
    /// This attaches to an existing separately authorized original Owner;
    /// checkpoint loading cost is not hidden in this adapter's load receipt.
    pub fn open(root: &Path, run_id: &str, freeze_sha: &str, publication: &str,
        memory: AudioMemoryAdmissionV1) -> Result<(Self, AudioOwnerControlV1, ModelManifest), String> {
        if run_id.is_empty() || run_id.len() > 128 || !run_id.bytes().all(|c|
            c.is_ascii_alphanumeric() || b"-_.".contains(&c)) ||
            publication.len() != 40 || !publication.bytes().all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase()) {
            return Err("fixed audio run/source identity".into());
        }
        let freeze: Digest32 = freeze_sha.parse().map_err(|_| "source freeze digest")?;
        if freeze.is_zero() { return Err("nonzero source freeze".into()); }
        let mut mailbox = Mailbox::open(root)?;
        let (raw, ready_pin) = mailbox.read("READY.json")?.ok_or("backend not READY")?;
        let ready: Value = serde_json::from_slice(&raw).map_err(|e| e.to_string())?;
        same(&ready, "schema", &format!("{PROFILE}.ready"))?;
        same(&ready, "run_id", run_id)?;
        same(&ready, "source_freeze_sha256", freeze_sha)?;
        same(&ready, "source_publication", publication)?;
        let (raw, owner_ready_pin) = mailbox.read("OWNER_READY.json")?.ok_or("READY not observed by actual owner")?;
        let owner: Value = serde_json::from_slice(&raw).map_err(|e| e.to_string())?;
        same(&owner, "schema", &format!("{PROFILE}.owner-ready"))?;
        same(&owner, "run_id", run_id)?;
        same(&owner, "source_freeze_sha256", freeze_sha)?;
        same(&owner, "source_publication", publication)?;
        if parsed_pin(&owner, "ready")? != ready_pin ||
            number(&owner, "actual_owned_pid")? != number(&ready, "pid")? {
            return Err("READY actual child join".into());
        }
        let gate=&ready["checkpoint"];
        if gate["all_shards_verified"]!=true || number(gate,"tensor_keys")?!=1260 ||
            number(gate,"audio_keys")?!=921 || number(gate,"original_shard_bytes")?!=16075690238 ||
            gate["shards"].as_array().is_none_or(|a|a.len()!=4) {
            return Err("complete original checkpoint before load".into());
        }
        for (row,(name,size,hash)) in gate["shards"].as_array().ok_or("four shards")?.iter().zip(artifact::SHARDS) {
            same(row,"name",name)?; same(row,"sha256",hash)?;
            if number(row,"bytes")?!=size { return Err("original shard bytes".into()); }
        }
        let manifest = manifest(&ready["manifest"])?;
        let gate_raw=io::json(gate)?;
        if manifest.weights_digest!=Digest32::of_bytes(&gate_raw[..gate_raw.len()-1]).to_string() {
            return Err("manifest from actual complete weights".into());
        }
        let bytes = canonical_manifest(&manifest)?;
        same(&ready, "manifest_digest", &Digest32::of_bytes(&bytes).to_string())?;
        let work = root.parent().ok_or("owned work parent")?;
        let control = AudioOwnerControlV1(Arc::new(Inner {
            io:Mutex::new(mailbox),shared:Mutex::new(Shared::default()),run_id:run_id.into(),
            ready,ready_pin,owner_ready_pin,manifest:manifest.clone(),
            report:work.join("evidence/science/audio_request_v1/AUDIO_REQUEST.json")}));
        Ok((Self {control:control.clone(),memory,load_attempted:false,loaded:false,
            run_attempted:false,terminal_seen:false,attach_pin:None,load_memory:None,last_error:None,
            terminal_record:None,artifact_io:AudioTextValidationIoV1::default(),dispatch_wall_ns:0},control,manifest))
    }
    pub fn mailbox_io(&self)->Result<Value,String> {
        let io=self.control.0.io.lock().map_err(|_|"mailbox mutex")?;
        Ok(json!({"logical_file_read_attempts":io.reads,"file_bytes_returned":io.bytes,
            "file_write_attempts":io.writes,"write_bytes_returned":io.write_bytes,
            "metadata_calls_are_separately_bounded_not_zero":true}))
    }
    fn read(&self, name:&str) -> Result<Option<(Value,Pin)>,String> {
        self.control.0.io.lock().map_err(|_| "mailbox mutex")?.read(name)?
            .map(|(raw,p)|serde_json::from_slice(&raw).map(|v|(v,p)).map_err(|e|e.to_string())).transpose()
    }
    fn same_ready(&self)->Result<(),String> {
        let (_,pin)=self.read("READY.json")?.ok_or("READY disappeared")?;
        let (_,owner)=self.read("OWNER_READY.json")?.ok_or("OWNER_READY disappeared")?;
        if pin!=self.control.0.ready_pin || owner!=self.control.0.owner_ready_pin {
            return Err("READY/owner observation bytes changed".into());
        }
        Ok(())
    }
    fn bound(&self, envelope:&Value) -> Result<u64,String> {
        if self.memory == AudioMemoryAdmissionV1::ExactSelectedModel {
            return Err("Unsupported: no complete selected-model allocation observer".into());
        }
        let m=&envelope["memory"]; same(m,"profile",MEMORY)?;
        if m["exact_selected_model_bytes"]!=Value::Null || m["future_bound_claimed"]!=false ||
            m["pre_enforced_limit_claimed"]!=false || m["exclusive_device_claimed"]!=false ||
            m["shared_device_capacity_charged_in_full"]!=true ||
            number(m,"visible_device_count")?!=1 || number(m,"device_index")?!=0 {
            return Err("Unsupported: explicit completed-observation scope absent".into());
        }
        let p=&m["process"];
        let ready_peak=number(p,"VmRSS_bytes")?.max(number(p,"VmHWM_bytes")?)
            .max(number(p,"ru_maxrss_process_bytes")?);
        let gpu=number(m,"device_total_bytes")?;
        if ready_peak==0 || gpu==0 || number(m,"device_free_bytes_at_observation")?>gpu ||
            number(m,"ready_process_peak_bytes")?!=ready_peak {
            return Err("actual process/device observation".into());
        }
        let host=match text(m,"kind")? {
            "ready_observation"=>ready_peak,
            "attach_observation" | "reaped_owner_observation"=>{
                if m["process"]!=self.control.0.ready["memory"]["process"] ||
                    gpu!=number(&self.control.0.ready["memory"],"device_total_bytes")? ||
                    number(m,"actual_owned_pid")?!=number(&self.control.0.ready,"pid")? ||
                    m["observation_is_not_an_atomic_future_guarantee"]!=true {
                    return Err("same actual process at attach".into());
                }
                let load=ready_peak.max(number(m,"owner_observed_vmrss_bytes")?)
                    .max(number(m,"owner_observed_vmhwm_bytes")?);
                if number(m,"load_observed_host_charge_bytes")?!=load {return Err("load observation sum".into());}
                if text(m,"kind")?=="attach_observation" { load } else {
                    let prior=self.load_memory.as_ref().ok_or("actual load memory missing")?;
                    for key in ["load_observed_host_charge_bytes","owner_observed_vmrss_bytes",
                        "owner_observed_vmhwm_bytes","proc_status_identity","actual_owned_pid"] {
                        if m[key]!=prior[key] {return Err("final memory differs from actual attach".into());}
                    }
                    if m["includes_prior_reaped_children"]!=true ||
                        m["cumulative_peak_not_incremental_or_exact_model_usage"]!=true ||
                        m["concurrent_process_tree_peak_claimed"]!=false || m["model_child_reaped"]!=true {
                        return Err("reaped peak scope".into());
                    }
                    let host=load.max(number(m,"parent_reaped_children_peak_rss_bytes")?);
                    if number(m,"completed_host_charge_bytes")?!=host {return Err("completed host charge".into());}
                    host
                }
            }
            _=>return Err("unsupported memory observation kind".into())
        };
        let charge=host.checked_add(gpu).ok_or("memory observation overflow")?;
        if number(m,"charged_memory_bytes")?!=charge {return Err("actual observed charge sum".into());}
        Ok(charge)
    }
    fn failed(&mut self, message:String) -> Error {
        self.last_error=Some(message.clone()); Error::DriverFailure(message)
    }
    fn wait_terminal(&mut self, limit:Instant) -> Result<Value,String> {
        loop {
            if let Some((value,_))=self.read("OWNER_TERMINAL.json")? {
                same(&value,"schema",&format!("{PROFILE}.owner-terminal"))?;
                same(&value,"run_id",&self.control.0.run_id)?;
                same(&value,"source_freeze_sha256",text(&self.control.0.ready,"source_freeze_sha256")?)?;
                same(&value,"source_publication",text(&self.control.0.ready,"source_publication")?)?;
                let row=&value["original_owned_run"];
                if value["process_terminal_observed"]!=true || row["started"]!=true ||
                    row["pid_from_popen"].as_u64()!=self.control.0.ready["pid"].as_u64() ||
                    row["actual_wait_exit"].as_i64().is_none() || !row["terminal_unreaped"].is_object() ||
                    row["descendants"]["complete"]!=true || row["descendants"]["final_waitid"]!="ECHILD" {
                    self.terminal_record=Some(value);
                    return Err("original owner has not established wait plus ECHILD".into());
                }
                self.terminal_seen=true; self.loaded=false; self.terminal_record=Some(value.clone());
                self.control.0.shared.lock().map_err(|_|"control mutex")?.closed=true;
                return Ok(value);
            }
            if Instant::now()>=limit { return Err("owner terminal unobserved; no replay".into()); }
            std::thread::sleep(Duration::from_millis(25));
        }
    }
}
impl ModelDriver for AudioOwnerDriverV1 {
    fn load(&mut self, manifest:&ModelManifest)->Result<DriverModelHandle,Error> {
        self.load_with_budget(manifest,0) // Explicit memory grant required, never unlimited default.
    }
    fn load_with_budget(&mut self, manifest:&ModelManifest, remaining:u64)->Result<DriverModelHandle,Error> {
        if self.load_attempted || manifest!=&self.control.0.manifest { return Err(Error::ModelMismatch); }
        self.load_attempted=true;
        let bound=match self.bound(&self.control.0.ready) { Ok(v)=>v, Err(e)=>{
            self.last_error=Some(e); return Err(Error::FeatureContract); }};
        if bound>remaining { return Err(Error::ModelCapacity); }
        let result=(|| {
            self.same_ready()?;
            let attach=self.control.0.io.lock().map_err(|_|"mailbox mutex")?.write("ATTACH.json",
                &json!({"schema":format!("{PROFILE}.attach"),"run_id":self.control.0.run_id,
                        "ready_sha256":self.control.0.ready_pin.sha256}))?;
            self.attach_pin=Some(attach.clone());
            let until=Instant::now()+Duration::from_secs(5);
            loop {
                if let Some((v,_))=self.read("OWNER_ATTACHED.json")? {
                    same(&v,"schema",&format!("{PROFILE}.owner-attached"))?;
                    same(&v,"run_id",&self.control.0.run_id)?;
                    if parsed_pin(&v,"ready")?!=self.control.0.ready_pin || parsed_pin(&v,"attach")?!=attach
                        || number(&v,"actual_owned_pid")?!=number(&self.control.0.ready,"pid")?
                        || v["original_owner_observed_leader_nonterminal"]!=true {
                        return Err("same live owned child attach".into());
                    }
                    let observed=self.bound(&v)?;
                    if text(&v["memory"],"kind")?!="attach_observation" {return Err("live attach memory required".into());}
                    self.load_memory=Some(v["memory"].clone());
                    self.loaded=true;
                    // Worker rechecks this fresh observation against the unchanged grant.
                    return Ok(DriverModelHandle {opaque_id:self.control.0.run_id.clone(),observed_memory_bytes:observed});
                }
                if self.read("OWNER_TERMINAL.json")?.is_some() || Instant::now()>=until {
                    return Err("attach liveness unresolved; no replay".into());
                }
                std::thread::sleep(Duration::from_millis(25));
            }
        })();
        result.map_err(|e|self.failed(e))
    }
    fn run(&mut self, handle:&DriverModelHandle, request:&WorkerRequest)->Result<DriverRunObservation,Error> {
        if !self.loaded || self.run_attempted || handle.opaque_id!=self.control.0.run_id {
            return Err(Error::ModelNotLoaded);
        }
        if self.read("OWNER_TERMINAL.json").map_err(|e|self.failed(e))?.is_some() {
            self.wait_terminal(Instant::now()).map_err(|e|self.failed(e))?;
            return Err(Error::ModelNotLoaded);
        }
        let binding=self.control.0.shared.lock().map_err(|_|Error::IndeterminateLifecycle)?
            .prepared.clone().ok_or(Error::InvalidManifest)?;
        if request.cancelled || binding.request_id!=request.request_id || binding.reservation_id!=request.reservation_id
            || binding.model_digest!=request.model_digest || binding.payload_digest!=request.payload_digest
            || request.lease_payload_digest!=request.payload_digest ||
            request.reservation_model_digest!=request.model_digest ||
            request.maximum_tokens!=32 || request.reservation_maximum_tokens<32 ||
            binding.deadline_ms!=request.deadline_ms {
            return Err(Error::PayloadMismatch);
        }
        let now=SystemTime::now().duration_since(UNIX_EPOCH).map_err(|_|Error::DeadlineExpired)?.as_millis();
        let remaining=u128::from(request.deadline_ms).checked_sub(now)
            .filter(|v|*v>0 && *v<=60000).ok_or(Error::DeadlineExpired)?;
        let dispatch_started=Instant::now();
        self.run_attempted=true; // Consumed before first write, including partial/unknown publication.
        let result=(|| {
            self.same_ready()?;
            let request_pin=self.control.0.io.lock().map_err(|_|"mailbox mutex")?.write("REQUEST.json",
                &json!({"schema":format!("{PROFILE}.request"),"run_id":self.control.0.run_id,
                    "ready_sha256":self.control.0.ready_pin.sha256,"binding":binding}))?;
            let deadline=Instant::now()+Duration::from_millis(remaining as u64);
            while self.read("OWNER_TERMINAL.json")?.is_none() && Instant::now()<deadline {
                std::thread::sleep(Duration::from_millis(25));
            }
            if Instant::now()>=deadline &&
                !self.control.0.shared.lock().map_err(|_|"control mutex")?.cancel_attempted {
                self.control.stop("request_deadline")?;
            }
            let terminal=self.wait_terminal(Instant::now()+Duration::from_secs(180))?;
            if parsed_pin(&terminal,"ready")?!=self.control.0.ready_pin ||
                Some(parsed_pin(&terminal,"attach")?)!=self.attach_pin ||
                parsed_pin(&terminal,"request")?!=request_pin {
                return Err("whole same-run attach/request terminal join".into());
            }
            if terminal["succeeded"]!=true {
                return Err("owned process terminal but token/usage evidence incomplete; preserved".into());
            }
            let row=&terminal["original_owned_run"];
            if row["actual_wait_exit"]!=0 || row["passed"]!=true || row["timed_out"]!=false ||
                row["errors"].as_array().is_none_or(|x|!x.is_empty()) || !row["control_stop"].is_null() ||
                row["descendants"]["observed"].as_array().is_none_or(|x|!x.is_empty()) ||
                terminal["parent_checks_passed"]!=true || terminal["worker_result_passed"]!=true ||
                terminal["cancel"]!=Value::Null || number(&terminal,"consumed_token_slots")?!=32 {
                return Err("actual successful original owner terminal".into());
            }
            let bound=self.bound(&terminal)?;
            if number(&terminal["memory"],"parent_reaped_children_peak_rss_bytes")? !=
                number(row,"reaped_children_cumulative_peak_rss_bytes")? {
                return Err("same actual owner reaped-child statistic".into());
            }
            if text(&terminal["memory"],"kind")?!="reaped_owner_observation" ||
                bound<handle.observed_memory_bytes || terminal["memory_error"]!=Value::Null {
                return Err("completed observation must cover admitted load".into());
            }
            let raw=artifact::read_report(&self.control.0.report,&mut self.artifact_io)?;
            let report=io::pin(&raw);
            if parsed_pin(&terminal,"audio_report")?!=report { return Err("actual whole audio output pin".into()); }
            artifact::check(&raw,&binding)?;
            self.same_ready()?;
            let cancelled=self.control.0.shared.lock().map_err(|_|"control mutex")?.cancel_reason.is_some();
            Ok(DriverRunObservation {terminal_observed:true,succeeded:!cancelled,
                output_digest:Some(report.sha256),consumed_tokens:32,observed_memory_bytes:bound})
        })();
        self.dispatch_wall_ns=dispatch_started.elapsed().as_nanos();
        result.map_err(|e|self.failed(e))
    }
    fn unload(&mut self, handle:DriverModelHandle)->Result<(),Error> {
        if handle.opaque_id!=self.control.0.run_id { return Err(Error::ModelMismatch); }
        let result=(|| {
            if !self.terminal_seen {
                let cancelled=self.control.0.shared.lock().map_err(|_|"control mutex")?.cancel_attempted;
                if !cancelled { self.control.stop("unload")?; }
                self.wait_terminal(Instant::now()+Duration::from_secs(180))?;
            }
            self.loaded=false;
            self.control.0.io.lock().map_err(|_|"mailbox mutex")?.close()?;
            Ok(())
        })();
        result.map_err(|e|self.failed(e))
    }
}
fn text<'a>(v:&'a Value,k:&str)->Result<&'a str,String> { v[k].as_str().ok_or_else(||format!("string field {k}")) }
fn number(v:&Value,k:&str)->Result<u64,String> { v[k].as_u64().ok_or_else(||format!("integer field {k}")) }
fn same(v:&Value,k:&str,want:&str)->Result<(),String> {
    if text(v,k)?==want {Ok(())} else {Err(format!("identity field {k}"))}
}
fn parsed_pin(v:&Value,k:&str)->Result<Pin,String> { serde_json::from_value(v[k].clone()).map_err(|e|e.to_string()) }
fn manifest(v:&Value)->Result<ModelManifest,String> {
    if v.as_object().is_none_or(|m|m.len()!=9) || number(v,"maximum_tokens")?!=32 {
        return Err("complete fixed observed ModelManifest".into());
    }
    Ok(ModelManifest { model_id:text(v,"model_id")?.into(),model_digest:text(v,"model_digest")?.into(),
        weights_digest:text(v,"weights_digest")?.into(),tokenizer_digest:text(v,"tokenizer_digest")?.into(),
        preprocessor_digest:text(v,"preprocessor_digest")?.into(),quantization_digest:text(v,"quantization_digest")?.into(),
        runtime_digest:text(v,"runtime_digest")?.into(),device_digest:text(v,"device_digest")?.into(),maximum_tokens:32 })
}
fn canonical_manifest(m:&ModelManifest)->Result<Vec<u8>,String> {
    let fields=std::collections::BTreeMap::from([
        ("model_id",json!(m.model_id)),("model_digest",json!(m.model_digest)),("weights_digest",json!(m.weights_digest)),
        ("tokenizer_digest",json!(m.tokenizer_digest)),("preprocessor_digest",json!(m.preprocessor_digest)),
        ("quantization_digest",json!(m.quantization_digest)),("runtime_digest",json!(m.runtime_digest)),
        ("device_digest",json!(m.device_digest)),("maximum_tokens",json!(m.maximum_tokens))]);
    serde_json::to_vec(&fields).map_err(|e|e.to_string())
}

#[cfg(test)]
#[path = "audio_owner_driver_tests.rs"]
mod tests;
