//! One-shot per-invocation begin/terminal records. A3 owns the cross-call unit
//! budget. A2 never resets that remaining budget or silently retries a window.
use super::clock::Clock;
use super::clock::Sample;
use super::contract::Invocation;
use super::files;
use anyhow::Result;
use anyhow::anyhow;
use anyhow::ensure;
use serde_json::Value;
use serde_json::json;
use std::path::Path;
use std::path::PathBuf;

pub struct Ledger {
    root: PathBuf,
    unit_root: PathBuf,
    clock: Clock,
    started: Sample,
    cap: usize,
    begun: usize,
    confirmed: usize,
    open: Option<usize>,
    rows: Vec<Value>,
    head_decodes: u64,
    head_decode_attempts: u64,
    payload_bytes_read: u64,
}
impl Ledger {
    pub fn create(input: &Invocation, clock: Clock) -> Result<Self> {
        let started = clock.sample()?;
        ensure!(
            std::fs::symlink_metadata(&input.unit_output_directory)?.is_dir(),
            "original unit evidence root"
        );
        files::directory_bytes(&input.unit_output_directory)?;
        std::fs::create_dir(&input.output_directory)?;
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(
            &input.output_directory,
            std::fs::Permissions::from_mode(0o700),
        )?;
        files::json(
            &input.output_directory.join("INVOCATION.json"),
            input,
            1_048_576,
        )?;
        files::json(
            &input.output_directory.join("BEGIN.json"),
            &json!({
                "schema":"hepta.research.har.a2-begin.v1",
                "status":"STARTED_NOT_TERMINAL",
                "clock":started,
                "maximum_reader_attempts":input.windows.len(),
                "original_clock_contract":input.clock,
                "authority":"DENY_ALL",
                "currentness_scope":"research setup; no production RunStart or V3 authorization",
            }),
            16_384,
        )?;
        Ok(Self {
            root: input.output_directory.clone(),
            unit_root: input.unit_output_directory.clone(),
            clock,
            started,
            cap: input.windows.len(),
            begun: 0,
            confirmed: 0,
            open: None,
            rows: Vec::new(),
            head_decodes: 0,
            head_decode_attempts: 0,
            payload_bytes_read: 0,
        })
    }
    pub fn root(&self) -> &Path {
        &self.root
    }
    pub fn clock(&self) -> &Clock {
        &self.clock
    }
    pub fn begin_head_decode(&mut self) -> Result<()> {
        self.head_decode_attempts = self
            .head_decode_attempts
            .checked_add(1)
            .ok_or_else(|| anyhow!("decode attempt arithmetic"))?;
        Ok(())
    }
    pub fn account_read(&mut self, bytes: u64, decodes: u64) -> Result<()> {
        self.payload_bytes_read = self
            .payload_bytes_read
            .checked_add(bytes)
            .ok_or_else(|| anyhow!("read accounting overflow"))?;
        self.head_decodes = self
            .head_decodes
            .checked_add(decodes)
            .ok_or_else(|| anyhow!("decode accounting overflow"))?;
        Ok(())
    }
    /// Durable before entering a potentially effectful stage or Reader. The
    /// phase distinguishes a stage attempt from a confirmed numerical call.
    pub fn begin(&mut self, binding: Value) -> Result<usize> {
        ensure!(
            self.open.is_none() && self.begun < self.cap,
            "one pending call; fixed invocation cap"
        );
        let now = self.clock.sample()?;
        files::directory_bytes(&self.unit_root)?;
        let index = self.begun;
        files::json(
            &self.root.join(format!("CALL_{index:03}_BEGIN.json")),
            &json!({
                "index":index, "binding":binding, "clock":now,
                "status":"STARTED_READER_COUNT_NOT_YET_KNOWN",
            }),
            16_384,
        )?;
        self.begun += 1;
        self.open = Some(index);
        Ok(index)
    }
    pub fn complete(&mut self, index: usize, mut row: Value, reader_calls: u64) -> Result<()> {
        ensure!(
            self.open == Some(index) && reader_calls <= 1,
            "original outstanding attempt only"
        );
        if let Some(object) = row.as_object_mut() {
            object.insert(
                "actual_terminal_clock".into(),
                serde_json::to_value(self.clock.terminal_sample()?)?,
            );
        }
        let record = files::json(
            &self.root.join(format!("CALL_{index:03}_RESULT.json")),
            &row,
            32_768,
        )?;
        self.confirmed += usize::try_from(reader_calls)?;
        self.rows
            .push(json!({"index":index,"original_record":record}));
        self.open = None;
        self.clock.sample()?;
        Ok(())
    }
    pub fn finish(self, result: Result<Value>) -> Result<()> {
        let terminal = self.clock.terminal_sample();
        let output_bytes = files::directory_bytes(&self.unit_root);
        let (mut status, mut detail) = match result {
            Ok(value) if self.open.is_none() => ("SUCCEEDED", value),
            Ok(_) => (
                "FAILED",
                json!({"error":"outstanding attempt cannot be reported complete"}),
            ),
            Err(error) => ("FAILED", json!({"error":format!("{error:#}")})),
        };
        let late_or_resource = match &terminal {
            Ok(sample) => {
                sample.monotonic_ns >= self.clock.input().deadline_monotonic_ns
                    || sample.unix_ms >= self.clock.input().original_expires_unix_ms
                    || sample.resident_bytes > super::contract::MAX_RSS
                    || sample.process_peak_rss_bytes > super::contract::MAX_RSS
            }
            Err(_) => true,
        };
        if late_or_resource || output_bytes.is_err() {
            status = "FAILED";
            detail = json!({"original_result":detail,"failure":"terminal clock/resource/output accounting failed"});
        }
        let error = status != "SUCCEEDED";
        let timing = match terminal {
            Ok(sample) => {
                let elapsed_ns = sample.monotonic_ns.checked_sub(self.started.monotonic_ns);
                let caller_elapsed_ns = sample
                    .monotonic_ns
                    .checked_sub(self.clock.input().caller_monotonic_ns);
                json!({"start":self.started,"end":sample,"invocation_wall_ns":elapsed_ns,
                    "elapsed_since_caller_ns":caller_elapsed_ns,
                    "process_cpu_ns":sample.process_cpu_ns.checked_sub(self.started.process_cpu_ns),
                    "scope":"whole invocation, including setup, I/O and failure handling before final write"})
            }
            Err(e) => json!({"cost_known":false,"error":format!("{e:#}")}),
        };
        files::json(
            &self.root.join("RESULT.json"),
            &json!({
                "schema":"hepta.research.har.a2-result.v1", "status":status,
                "reader_attempt_cap":self.cap,"durable_stage_or_reader_begins":self.begun,
                "reader_confirmed_from_complete_receipts":self.confirmed,
                "reader_unknown_upper_bound":usize::from(self.open.is_some()),
                "reader_exact_count":if self.open.is_some() { None } else { Some(self.confirmed) },
                "unattempted":self.cap-self.begun,"outstanding_index":self.open,
                "successful_original_head_decodes":self.head_decodes,"original_head_load_or_bind_attempts":self.head_decode_attempts,
                "payload_bytes_in_complete_reads":self.payload_bytes_read,
                "partial_failed_read_bytes_known":!error,
                "partial_failed_read_bytes":if error {None} else {Some(0_u64)},
                "timing":timing,"bytes_in_unit_before_final_record":output_bytes.as_ref().ok(),
                "output_accounting_error":output_bytes.err().map(|e| format!("{e:#}")),
                "detail":detail,"completed_rows":self.rows,
                "native_calls":0,"default_product_deployment":false,
                "new_retry_or_replacement_invocations":0,
            }),
            128 * 1024,
        )?;
        if error {
            Err(anyhow!(
                "scientific invocation failed; original partial records retained"
            ))
        } else {
            Ok(())
        }
    }
}
