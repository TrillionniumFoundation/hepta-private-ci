//! One new exact-loss child; the old MEM/quarter/trace libraries are never loaded.
use super::Result;
use super::files;
use super::owner_setup;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemExactLossNativeReturnV1;
use codex_hepta_neuron::CellMemExactLossPortV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::thread;
use std::time::Duration;

pub struct Port {
    config: Value,
    root: PathBuf,
    clock: owner_setup::Clock,
    approval: Digest32,
    config_digest: Digest32,
    library: Digest32,
    pub attempted: bool,
    pub source_or_child_bound_unknown: bool,
}
impl Port {
    pub fn new(
        config: Value,
        root: PathBuf,
        clock: owner_setup::Clock,
        approval: Digest32,
        config_digest: Digest32,
    ) -> Result<Self> {
        let library = files::field(&config["library"], "sha256")?.parse()?;
        Ok(Self {
            config,
            root,
            clock,
            approval,
            config_digest,
            library,
            attempted: false,
            source_or_child_bound_unknown: false,
        })
    }
    fn original_return(&self) -> Result<CellMemExactLossNativeReturnV1> {
        let case = self.root.join("child/native/accepted-first-a-prefix");
        let returned: Value =
            serde_json::from_slice(&files::read_bounded(&case.join("RETURN.json"), 32768)?)?;
        let before: Value =
            serde_json::from_slice(&files::read_bounded(&case.join("BEGIN.json"), 32768)?)?;
        for (key, value) in before.as_object().ok_or("original BEGIN")? {
            if &returned[key] != value {
                return Err("actual BEGIN/RETURN mismatch".into());
            }
        }
        if returned["return_confirmed"] != true
            || returned["native_calls"] != 1
            || returned["library"]["sha256"] != self.library.to_string()
        {
            return Err("original returned call identity".into());
        }
        let status = u32::try_from(returned["status_u32"].as_u64().ok_or("u32 native status")?)?;
        let read = |name: &str| files::read_bounded(&case.join(name), 224);
        let raw = CellMemExactLossNativeReturnV1 {
            status,
            input_before: read("input.before.bin")?,
            input_after: read("input.after.bin")?,
            output_before: read("output.before.bin")?,
            output_after: read("output.after.bin")?,
            workspace_before: read("workspace.before.bin")?,
            workspace_after: read("workspace.after.bin")?,
        };
        let after = [&raw.input_after, &raw.output_after, &raw.workspace_after];
        if after
            .iter()
            .map(|b| Digest32::of_bytes(b).to_string())
            .collect::<Vec<_>>()
            != serde_json::from_value::<Vec<String>>(returned["after_sha256"].clone())?
        {
            return Err("actual raw return pins".into());
        }
        Ok(raw)
    }
    pub fn confirmed_lower_bound(&self) -> u64 {
        u64::from(self.original_return().is_ok())
    }
    pub fn observe_child_bound(&mut self) {
        let observed = (|| -> Result<Value> {
            Ok(serde_json::from_slice(&files::read_bounded(
                &self.root.join("child/RESULT.json"),
                32768,
            )?)?)
        })();
        if observed.as_ref().map_or(true, |r| {
            r["source_intact"] != true
                || r["source_failure_observed"] != false
                || r["source_proof_lost"] != false
                || r["native_call_interval"][1].as_u64() != Some(1)
        }) {
            self.source_or_child_bound_unknown = true;
        }
    }
    fn invoke_once(&mut self, input: &[u8; 192]) -> Result<CellMemExactLossNativeReturnV1> {
        if self.attempted {
            return Err("one dispatch token cannot be reused".into());
        }
        self.attempted = true;
        self.clock.check()?;
        files::create_dir(&self.root)?;
        files::save(&self.root.join("INPUT.frame.bin"), input)?;
        let input_sha = Digest32::of_bytes(input);
        let original_deadline = self.clock.deadline_ns.min(
            files::monotonic_ns()?
                .checked_add(30_000_000_000)
                .ok_or("child deadline overflow")?,
        );
        let root = self.root.parent().ok_or("attempt root")?;
        files::pinned(&self.config["python"], 16 * 1024 * 1024)?;
        files::pinned(&self.config["native_child"], 65536)?;
        files::pinned(&self.config["library"], 1024 * 1024)?;
        let cache = self.root.join("empty-pycache-prefix");
        if cache.try_exists()? {
            return Err("fresh import cache prefix".into());
        }
        let argv = vec![
            "-I".to_owned(),
            "-S".to_owned(),
            "-B".to_owned(),
            "-X".to_owned(),
            format!("pycache_prefix={}", cache.display()),
            files::field(&self.config["native_child"], "path")?.to_owned(),
            "--config".to_owned(),
            root.join("CONFIG.raw").display().to_string(),
            "--config-sha256".to_owned(),
            self.config_digest.to_string(),
            "--root-go".to_owned(),
            root.join("ROOT_GO.raw").display().to_string(),
            "--root-go-sha256".to_owned(),
            self.approval.to_string(),
            "--input".to_owned(),
            self.root.join("INPUT.frame.bin").display().to_string(),
            "--input-sha256".to_owned(),
            input_sha.to_string(),
            "--deadline-ns".to_owned(),
            original_deadline.to_string(),
            "--output".to_owned(),
            self.root.join("child").display().to_string(),
        ];
        files::save_json(
            &self.root.join("DISPATCH_BEGIN.json"),
            &json!({
            "argv":argv,"input_sha256":input_sha.to_string(),"native_call_cap":1,
            "original_parent_deadline_ns":self.clock.deadline_ns,
            "original_child_deadline_ns":original_deadline,"automatic_retry":false}),
        )?;
        let stdout = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(self.root.join("stdout.log"))?;
        let stderr = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(self.root.join("stderr.log"))?;
        let stdout_sync = stdout.try_clone()?;
        let stderr_sync = stderr.try_clone()?;
        self.clock.check()?;
        if let Err(error) = super::science_guard(&self.config) {
            self.source_or_child_bound_unknown = true;
            return Err(error);
        }
        if files::monotonic_ns()? >= original_deadline {
            return Err("deadline after durable BEGIN".into());
        }
        let start = files::monotonic_ns()?;
        let mut child = Command::new(files::field(&self.config["python"], "path")?)
            .args(&argv)
            .current_dir(&self.root)
            .stdin(Stdio::null())
            .stdout(stdout)
            .stderr(stderr)
            .spawn()?;
        let observed = (|| -> Result<_> {
            loop {
                if let Some(status) = child.try_wait()? {
                    return Ok(status);
                }
                if files::monotonic_ns()? >= original_deadline || self.clock.check().is_err() {
                    return Err("original child deadline exhausted; no retry".into());
                }
                thread::sleep(Duration::from_millis(5));
            }
        })();
        let cleanup = if observed.is_err() {
            let killed = child.kill();
            let waited = child.wait();
            json!({"kill_error":killed.err().map(|e|e.to_string()),
                "wait_error":waited.err().map(|e|e.to_string()),"native_completion_not_inferred":true})
        } else {
            json!(null)
        };
        stdout_sync.sync_all()?;
        stderr_sync.sync_all()?;
        let end = files::monotonic_ns()?;
        files::save_json(
            &self.root.join("PROCESS_RESULT.json"),
            &json!({
            "exit_code":observed.as_ref().ok().and_then(std::process::ExitStatus::code),
            "error":observed.as_ref().err().map(std::string::ToString::to_string),"cleanup":cleanup,
            "started_ns":start,"returned_ns":end,"wall_ns":end.checked_sub(start),
            "original_child_deadline_ns":original_deadline,
            "descendant_quiescence_not_inferred":true,"automatic_retry":false}),
        )?;
        self.observe_child_bound();
        if !observed?.success() || end >= original_deadline {
            return Err("original child did not pass on time".into());
        }
        let result_raw = files::read_bounded(&self.root.join("child/RESULT.json"), 32768)?;
        let result: Value = serde_json::from_slice(&result_raw)?;
        let terminal: Value = serde_json::from_slice(&files::read_bounded(
            &self.root.join("child/OBSERVED.json"),
            8192,
        )?)?;
        if result["status"] != "PASS"
            || terminal["status"] != "PASS"
            || result["native_call_interval"] != json!([1, 1])
            || result["source_intact"] != true
            || self.source_or_child_bound_unknown
            || terminal["result_sha256"] != Digest32::of_bytes(&result_raw).to_string()
            || result["original_deadline_ns"] != original_deadline
            || terminal["original_deadline_ns"] != original_deadline
            || terminal["observed_monotonic_ns"]
                .as_u64()
                .ok_or("terminal clock")?
                >= original_deadline
        {
            return Err("single child original result/terminal".into());
        }
        let raw = self.original_return()?;
        let returned: Value = serde_json::from_slice(&files::read_bounded(
            &self
                .root
                .join("child/native/accepted-first-a-prefix/RETURN.json"),
            32768,
        )?)?;
        let before = returned["monotonic_ns_before_dispatch"]
            .as_u64()
            .ok_or("native BEGIN clock")?;
        let c0 = returned["call_started_monotonic_ns"]
            .as_u64()
            .ok_or("native start")?;
        let c1 = returned["call_returned_monotonic_ns"]
            .as_u64()
            .ok_or("native return")?;
        if !(start <= before && before <= c0 && c0 <= c1 && c1 <= end && end < original_deadline)
            || returned["original_child_deadline_monotonic_ns"] != original_deadline
            || returned["input_sha256"] != input_sha.to_string()
            || returned["wall_ns_around_f0"] != c1 - c0
        {
            return Err("actual one-call interval/input binding".into());
        }
        self.clock.check()?;
        Ok(raw)
    }
}
impl CellMemExactLossPortV1 for Port {
    fn library_digest(&self) -> Digest32 {
        self.library
    }
    fn invoke(
        &mut self,
        input: &[u8; 192],
    ) -> std::result::Result<CellMemExactLossNativeReturnV1, CellExecutionError> {
        self.invoke_once(input).map_err(|error| {
            let _ = files::save_json(
                &self.root.join("PORT_ERROR.json"),
                &json!({
                "error":error.to_string(),"automatic_retry":false,"attempted":self.attempted}),
            );
            CellExecutionError::OperationConflict
        })
    }
}
