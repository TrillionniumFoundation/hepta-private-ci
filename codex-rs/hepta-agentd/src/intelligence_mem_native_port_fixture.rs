//! Explicit qualification transport; not an installed production native owner.
use super::*;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

type NativeResult<T> = Result<T, Box<dyn std::error::Error>>;

pub(super) struct NativeMemPort {
    bridge: PathBuf,
    library: PathBuf,
    digest: Digest32,
    trace: File,
    transport: File,
    pub attempts: usize,
    pub known_not_started: usize,
    pub calls: usize,
    pub native_ns: u64,
}

impl NativeMemPort {
    pub(super) fn new(bridge: &Path, library: &Path, trace: &Path) -> NativeResult<Self> {
        for (path, expected) in [(bridge, BRIDGE_SHA), (library, LIBRARY_SHA)] {
            if !path.is_absolute() || !path.metadata()?.is_file() || path.metadata()?.len() > 65_536
            {
                return Err("frozen artifact path or size".into());
            }
            if Digest32::of_bytes(&std::fs::read(path)?).to_string() != expected {
                return Err("frozen artifact identity".into());
            }
        }
        Ok(Self {
            bridge: bridge.to_owned(),
            library: library.to_owned(),
            digest: LIBRARY_SHA.parse()?,
            trace: OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(trace)?,
            transport: OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(trace.with_file_name("TRANSPORT.jsonl"))?,
            attempts: 0,
            known_not_started: 0,
            calls: 0,
            native_ns: 0,
        })
    }

    fn record_attempt(&mut self, value: &Value) -> NativeResult<()> {
        self.transport.write_all(&serde_json::to_vec(value)?)?;
        self.transport.write_all(b"\n")?;
        self.transport.sync_data()?;
        Ok(())
    }

    fn invoke(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> NativeResult<CellMemNativeReturnV1> {
        let request = json!({"source": source.as_slice(), "command": command.as_slice()});
        let request_bytes = serde_json::to_vec(&request)?;
        self.attempts += 1;
        let attempt = self.attempts;
        if let Err(error) = self.record_attempt(&json!({"phase":"begin", "attempt":attempt,
            "source":source.as_slice(), "command":command.as_slice(), "library_sha256":LIBRARY_SHA, "bridge_sha256":BRIDGE_SHA}))
        {
            self.known_not_started += 1;
            return Err(error);
        }
        let mut child = match Command::new("python3")
            .arg(&self.bridge)
            .arg(&self.library)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()
        {
            Ok(child) => child,
            Err(error) => {
                self.known_not_started += 1;
                self.record_attempt(
                    &json!({"phase":"spawn_failed", "attempt":attempt, "error":error.to_string()}),
                )?;
                return Err(error.into());
            }
        };
        let pid = child.id();
        let mut io_errors = Vec::new();
        match child.stdin.take() {
            Some(mut stdin) => {
                if let Err(error) = stdin.write_all(&request_bytes) {
                    io_errors.push(format!("stdin: {error}"));
                }
            }
            None => io_errors.push("missing bridge stdin".to_owned()),
        }
        let mut bytes = Vec::new();
        match child.stdout.take() {
            Some(stdout) => {
                if let Err(error) = stdout.take(8193).read_to_end(&mut bytes) {
                    io_errors.push(format!("stdout: {error}"));
                }
            }
            None => io_errors.push("missing bridge stdout".to_owned()),
        }
        let status = child.wait();
        // Save the uninterpreted bounded transport result before checking exit,
        // decoding JSON or deciding whether this attempt confirms a native call.
        self.record_attempt(&json!({"phase":"reply", "attempt":attempt, "pid":pid,
            "exit_success":status.as_ref().is_ok_and(std::process::ExitStatus::success),
            "exit_code":status.as_ref().ok().and_then(std::process::ExitStatus::code),
            "wait_error":status.as_ref().err().map(ToString::to_string), "io_errors":io_errors,
            "stdout":bytes, "stdout_exceeded_bound":bytes.len() > 8192}))?;
        if !io_errors.is_empty()
            || !status.as_ref().is_ok_and(std::process::ExitStatus::success)
            || bytes.len() > 8192
        {
            return Err("bounded native transport failed; f0 outcome unconfirmed".into());
        }
        let record: Value = serde_json::from_slice(&bytes)?;
        if record["library_sha256"] != LIBRARY_SHA
            || record["bridge_sha256"] != BRIDGE_SHA
            || record["buffers_preserved"] != true
            || record["source"] != request["source"]
            || record["command"] != request["command"]
        {
            return Err("original native result binding".into());
        }
        let status: u32 = serde_json::from_value(record["status"].clone())?;
        let output: Vec<u8> = serde_json::from_value(record["output"].clone())?;
        let nanos: u64 = serde_json::from_value(record["native_ns"].clone())?;
        self.trace.write_all(&serde_json::to_vec(&record)?)?;
        self.trace.write_all(b"\n")?;
        self.trace.sync_data()?;
        self.calls += 1;
        self.native_ns = self
            .native_ns
            .checked_add(nanos)
            .ok_or("native time overflow")?;
        self.record_attempt(&json!({"phase":"f0_confirmed", "attempt":attempt,
            "confirmed_f0_calls":self.calls, "status":status, "native_ns":nanos}))?;
        if output.len() != 88 || status != 88 {
            return Err("native exact success frame".into());
        }
        Ok(CellMemNativeReturnV1 { status, output })
    }
}

impl Drop for NativeMemPort {
    fn drop(&mut self) {
        let summary = json!({"phase":"port_closed", "attempts":self.attempts,
            "confirmed_f0_calls":self.calls, "known_not_started":self.known_not_started,
            "unknown_f0_attempts":self.attempts - self.calls - self.known_not_started});
        if let Err(error) = self.record_attempt(&summary) {
            eprintln!("native transport close record: {error}");
        }
        eprintln!("native transport summary: {summary}");
    }
}

impl CellMemNativePortV1 for NativeMemPort {
    fn library_digest(&self) -> Digest32 {
        self.digest
    }
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, CellExecutionError> {
        self.invoke(source, command).map_err(|error| {
            eprintln!("explicit MEM native qualification: {error}");
            CellExecutionError::OwnerUnavailable
        })
    }
}
