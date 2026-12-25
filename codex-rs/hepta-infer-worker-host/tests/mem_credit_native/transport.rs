//! Bounded one-shot child transport. Complete late/nonzero returns remain raw.
use super::Result;
use super::files::Clock;
use super::files::Config;
use super::files::{self};
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::fs::OpenOptions;
use std::fs::{self};
use std::os::unix::process::CommandExt;
use std::os::unix::process::ExitStatusExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::process::Stdio;
use std::sync::Arc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

fn active_group(group: u32) -> Result<Vec<u32>> {
    let mut found = Vec::new();
    let mut traversed = 0_u32;
    for entry in fs::read_dir("/proc")? {
        traversed += 1;
        if traversed > 32768 {
            return Err("bounded process-group observation exceeded".into());
        }
        let entry = entry?;
        let Ok(pid) = entry.file_name().to_string_lossy().parse::<u32>() else {
            continue;
        };
        let Ok(raw) = fs::read_to_string(entry.path().join("stat")) else {
            continue;
        };
        if raw.len() > 16384 {
            return Err("bounded process metadata exceeded".into());
        }
        let Some((_, tail)) = raw.rsplit_once(") ") else {
            continue;
        };
        let fields: Vec<_> = tail.split_whitespace().collect();
        if fields.len() > 2 && fields[2].parse::<u32>()? == group && fields[0] != "Z" {
            found.push(pid);
        }
    }
    Ok(found)
}
struct OwnedChild {
    child: Child,
    root: PathBuf,
    kill: PathBuf,
    reaped: bool,
    terminal: Option<ExitStatus>,
}
impl OwnedChild {
    fn stop_and_wait(&mut self) -> Result<ExitStatus> {
        if let Some(status) = self.terminal {
            return Ok(status);
        }
        // Only the still-unreaped child owns this group identity.
        if let Some(status) = self.child.try_wait()? {
            self.reaped = true;
            self.terminal = Some(status);
            return Ok(status);
        }
        let pid = self.child.id();
        let status = Command::new(&self.kill)
            .args(["-KILL", "--", &format!("-{pid}")])
            .status()?;
        files::save_json(
            &self.root.join("KILL_REQUEST.json"),
            &json!({
            "group":pid, "command_success":status.success(), "native_completion_not_inferred":true}),
        )?;
        let began = Instant::now();
        while began.elapsed() < Duration::from_secs(2) {
            if let Some(status) = self.child.try_wait()? {
                self.reaped = true;
                self.terminal = Some(status);
                return Ok(status);
            }
            thread::sleep(Duration::from_millis(10));
        }
        Err("task child termination unconfirmed".into())
    }
}
impl Drop for OwnedChild {
    fn drop(&mut self) {
        if self.reaped {
            return;
        }
        let result = self.stop_and_wait();
        let _ = files::save_json(
            &self.root.join("EARLY_ERROR_CLEANUP.json"),
            &json!({
            "leader_reaped":self.reaped,"leader_code":self.terminal.and_then(|s|s.code()),
            "leader_signal":self.terminal.and_then(|s|s.signal()),"cleanup_error":result.err().map(|e|e.to_string()),
            "native_outcome_not_inferred":true,"automatic_retry":false}),
        );
    }
}

pub struct Bridge {
    pub config: Arc<Config>,
    pub clock: Clock,
    root: PathBuf,
    begun: u32,
    complete: u32,
    blocked: bool,
}
impl Bridge {
    pub fn new(config: Arc<Config>, clock: Clock, root: PathBuf) -> Result<Self> {
        files::create_dir(&root)?;
        Ok(Self {
            config,
            clock,
            root,
            begun: 0,
            complete: 0,
            blocked: false,
        })
    }
    pub fn counts(&self) -> (u32, u32) {
        (self.begun, self.complete)
    }
    pub fn reject_return(&mut self, kind: &str, reason: &str) -> Result<()> {
        self.blocked = true;
        if !matches!(kind, "quarter" | "trace" | "memory") || self.begun == 0 {
            return Err("no actual port return to annotate".into());
        }
        let root = self.root.join(format!("c{:02}-{kind}", self.begun));
        files::save_json(
            &root.join("HOST_PORT_REJECTION.json"),
            &json!({
            "reason":reason,"begun":self.begun,"complete_raw_returns":self.complete,
            "pending_owner_must_not_redispatch":true,"automatic_retry":false}),
        )
    }
    pub fn call(&mut self, kind: &str, input: &[u8], command: Option<&[u8]>) -> Result<Value> {
        if self.blocked || self.begun >= 21 {
            return Err("blocked/finite native call budget".into());
        }
        self.clock.check()?;
        self.config.check()?;
        if !matches!(kind, "quarter" | "trace" | "memory") {
            return Err("fixed native kind".into());
        }
        let width = match kind {
            "quarter" => 128,
            "trace" => 832,
            _ => 68,
        };
        if input.len() != width
            || (kind == "memory") != command.is_some()
            || command.is_some_and(|v| v.len() != 68)
        {
            return Err("native request ABI width".into());
        }
        self.begun += 1;
        let call_id = format!("c{:02}-{kind}", self.begun);
        let root = self.root.join(&call_id);
        files::create_dir(&root)?;
        let request = json!({"schema":"hepta.mem-credit.native-request.v1","kind":kind,
            "call_id":call_id,"input":input,"command":command,"clock_epoch":self.clock.epoch,
            "deadline_ns":self.clock.deadline_ns,"automatic_retry":false});
        let path = root.join("REQUEST.json");
        files::save_json(&path, &request)?;
        let request_bytes = files::read_bounded(&path, 16384)?;
        let request_sha = Digest32::of_bytes(&request_bytes).to_string();
        let result = self.call_once(&root, &request, &path, &request_sha);
        match result {
            Ok(value) => {
                self.complete += 1;
                Ok(value)
            }
            Err(error) => {
                self.blocked = true;
                files::save_json(
                    &root.join("HOST_FAILURE.json"),
                    &json!({
                    "error":error.to_string(),"complete":self.complete,"begun":self.begun,
                    "pending_owner_must_not_redispatch":true,"automatic_retry":false}),
                )?;
                Err(error)
            }
        }
    }
    fn call_once(
        &self,
        root: &Path,
        request: &Value,
        path: &Path,
        request_sha: &str,
    ) -> Result<Value> {
        let started = Instant::now();
        let stdout = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(root.join("STDOUT.raw"))?;
        let stderr = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(root.join("STDERR.raw"))?;
        self.clock.check()?;
        let cache = root.join("PYCACHE_UNCREATED");
        if cache.try_exists()? || cache.symlink_metadata().is_ok() {
            return Err("unique pycache prefix already exists".into());
        }
        files::save_json(
            &root.join("PYTHON_CACHE_BEFORE.json"),
            &json!({
            "prefix":cache,"exists":false,"flags":["-I","-S","-B","-X pycache_prefix"]}),
        )?;
        let child = Command::new(files::field(&self.config.value["python"], "path")?)
            .args(["-I", "-S", "-B", "-X"])
            .arg(format!("pycache_prefix={}", cache.display()))
            .args([
                files::field(&self.config.value["bridge"], "path")?,
                "--config",
            ])
            .arg(&self.config.path)
            .arg("--config-sha256")
            .arg(self.config.digest.to_string())
            .arg("--request")
            .arg(path)
            .arg("--request-sha256")
            .arg(request_sha)
            .env_clear()
            .env("PATH", "/usr/bin:/bin")
            .env("LC_ALL", "C")
            .stdin(Stdio::null())
            .stdout(stdout.try_clone()?)
            .stderr(stderr.try_clone()?)
            .process_group(0)
            .spawn()?;
        let pid = child.id();
        let mut owned = OwnedChild {
            child,
            root: root.to_owned(),
            kill: PathBuf::from(files::field(&self.config.value["kill"], "path")?),
            reaped: false,
            terminal: None,
        };
        files::save_json(
            &root.join("START.json"),
            &json!({"pid":pid,"group":pid,
            "original_deadline_ns":self.clock.deadline_ns,"automatic_retry":false}),
        )?;
        let mut forced = None;
        let status = loop {
            if let Some(status) = owned.child.try_wait()? {
                owned.reaped = true;
                owned.terminal = Some(status);
                break status;
            }
            if self.clock.check().is_err()
                || stdout.metadata()?.len() > 131072
                || stderr.metadata()?.len() > 131072
            {
                forced = Some("original_deadline_or_output_cap");
                break owned.stop_and_wait()?;
            }
            thread::sleep(Duration::from_millis(10));
        };
        stdout.sync_all()?;
        stderr.sync_all()?;
        let active = active_group(pid)?;
        files::save_json(
            &root.join("HOST_TERMINAL.json"),
            &json!({
            "leader_reaped":owned.reaped,"leader_status":status.to_string(),
            "leader_code":status.code(),"leader_signal":status.signal(),
            "active_group":active,"forced":forced,
            "host_transport_wall_ns":u64::try_from(started.elapsed().as_nanos())?,
            "process_termination_does_not_prove_native_completion":true}),
        )?;
        if !owned.reaped || !active.is_empty() {
            return Err("original child scope incomplete".into());
        }
        if stdout.metadata()?.len() > 131072 || stderr.metadata()?.len() > 131072 {
            return Err("output cap".into());
        }
        // A nonzero/late exit is not by itself grounds to discard complete raw RETURN.
        let raw = files::read_bounded(&root.join("PORT_RETURN.json"), 131072)?;
        let value: Value = serde_json::from_slice(&raw)?;
        if value["schema"] != "hepta.mem-credit.native-return.v1"
            || value["kind"] != request["kind"]
            || value["call_id"] != request["call_id"]
            || value["request_sha256"] != request_sha
            || value["clock_epoch"] != request["clock_epoch"]
            || value["original_deadline_ns"] != request["deadline_ns"]
            || value["native_calls"] != json!([1, 1])
            || value["identity_verified"] != true
            || value["status"]
                .as_u64()
                .is_none_or(|n| n > u64::from(u32::MAX))
        {
            return Err("complete RETURN identity mismatch".into());
        }
        let names = [
            ("input_before", "input.before.bin"),
            ("input_after", "input.after.bin"),
            ("output_before", "output.before.bin"),
            ("output_after", "output.after.bin"),
            ("workspace_before", "workspace.before.bin"),
            ("workspace_after", "workspace.after.bin"),
        ];
        let pins = value["buffer_pins"]
            .as_object()
            .ok_or("six original buffer pins")?;
        if pins.len() != 6 {
            return Err("six original buffer pins".into());
        }
        for (name, filename) in names {
            let mut pin = pins.get(filename).ok_or("original buffer pin")?.clone();
            let original_path = root
                .join("calls")
                .join(files::field(request, "call_id")?)
                .join(filename);
            pin["path"] = json!(original_path);
            let original = files::pinned(&pin, 16384)?;
            let returned: Vec<u8> = serde_json::from_value(value[name].clone())?;
            if original != returned {
                return Err("original complete buffer mismatch".into());
            }
        }
        self.config.check()?;
        if cache.try_exists()? || cache.symlink_metadata().is_ok() {
            return Err("pycache prefix changed during child execution".into());
        }
        if files::epoch()? != self.clock.epoch {
            return Err("clock epoch drift".into());
        }
        files::save_json(
            &root.join("HOST_VERIFIED_RETURN.json"),
            &json!({
            "request_sha256":request_sha,"port_return_sha256":Digest32::of_bytes(&raw).to_string(),
            "six_original_buffers_verified":true,"native_calls":[1,1],
            "observed_monotonic_ns":files::monotonic_ns()?,
            "late_delivery_must_be_classified_by_original_owner_window":true,
            "semantic_and_guard_validation_deferred_to_original_typed_owner":true}),
        )?;
        Ok(value)
    }
}
