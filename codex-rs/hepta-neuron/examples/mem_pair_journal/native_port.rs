//! Qualification transport only. Process startup is included in host wall time.

use super::LIBRARY_SHA;
use super::Result;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemNativePortV1;
use codex_hepta_neuron::CellMemNativeReturnV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

pub struct NativePort {
    script: PathBuf,
    library: PathBuf,
    digest: Digest32,
    trace: File,
    pub calls: usize,
    pub native_ns: u64,
    fault: bool,
}

impl NativePort {
    pub fn new(
        script: &Path,
        library: &Path,
        trace: &Path,
        digest: Digest32,
        fault: bool,
    ) -> Result<Self> {
        Ok(Self {
            script: script.to_owned(),
            library: library.to_owned(),
            digest,
            trace: OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(trace)?,
            calls: 0,
            native_ns: 0,
            fault,
        })
    }

    fn invoke(&mut self, source: &[u8; 68], command: &[u8; 68]) -> Result<CellMemNativeReturnV1> {
        let request = json!({"source": source.as_slice(), "command": command.as_slice()});
        let mut child = Command::new("python3")
            .arg(&self.script)
            .arg(&self.library)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()?;
        let mut stdin = child.stdin.take().ok_or("missing bridge stdin")?;
        stdin.write_all(&serde_json::to_vec(&request)?)?;
        drop(stdin);
        let mut bytes = Vec::new();
        child
            .stdout
            .take()
            .ok_or("missing bridge stdout")?
            .take(8193)
            .read_to_end(&mut bytes)?;
        let status = child.wait()?;
        if !status.success() || bytes.len() > 8192 {
            return Err("bounded native bridge failed".into());
        }
        let mut record: Value = serde_json::from_slice(&bytes)?;
        if record["library_sha256"] != LIBRARY_SHA
            || record["buffers_preserved"] != true
            || record["source"] != request["source"]
            || record["command"] != request["command"]
        {
            return Err("native bridge binding mismatch".into());
        }
        let status: u32 = serde_json::from_value(record["status"].clone())?;
        let mut output: Vec<u8> = serde_json::from_value(record["output"].clone())?;
        if output.len() != 88 {
            return Err("native output length mismatch".into());
        }
        let nanos: u64 = serde_json::from_value(record["native_ns"].clone())?;
        self.calls += 1;
        self.native_ns = self
            .native_ns
            .checked_add(nanos)
            .ok_or("native time overflow")?;
        record["host_fault_after_recording"] = json!(self.fault);
        self.trace.write_all(&serde_json::to_vec(&record)?)?;
        self.trace.write_all(b"\n")?;
        self.trace.sync_data()?;
        // Raw HIA output is retained unchanged; this is an explicit host fault.
        if self.fault {
            output[0] ^= 1;
        }
        Ok(CellMemNativeReturnV1 { status, output })
    }
}

impl CellMemNativePortV1 for NativePort {
    fn library_digest(&self) -> Digest32 {
        self.digest
    }

    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> std::result::Result<CellMemNativeReturnV1, CellExecutionError> {
        self.invoke(source, command).map_err(|error| {
            eprintln!("native qualification bridge: {error}");
            CellExecutionError::OwnerUnavailable
        })
    }
}
