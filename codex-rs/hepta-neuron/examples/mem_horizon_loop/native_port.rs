//! Frozen MEM u32 ABI transport; separate from the H12 public u64 slot ABI.

use super::Fault;
use super::Result;
use super::owner::BRIDGE_SHA;
use super::owner::LIBRARY_SHA;
use super::transport::Bridge;
use super::transport::Deadline;
use super::transport::save_json;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemNativePortV1;
use codex_hepta_neuron::CellMemNativeReturnV1;
use codex_hepta_types::Digest32;
use serde_json::json;
use std::path::Path;

pub struct NativePort<'a> {
    pub bridge: &'a Bridge,
    pub deadline: &'a Deadline,
    pub root: &'a Path,
    pub fault: Fault,
    pub digest: Digest32,
    pub attempts: usize,
    pub confirmed: usize,
    pub native_ns: u64,
}

impl NativePort<'_> {
    fn invoke(&mut self, source: &[u8; 68], command: &[u8; 68]) -> Result<CellMemNativeReturnV1> {
        self.deadline.check()?;
        let request = json!({"source": source.as_slice(), "command": command.as_slice(),
            "deadline_ns": self.deadline.wire_ns, "epoch": self.deadline.epoch,
            "delay_after_native": self.fault == Fault::TimeoutMem});
        let root = self.root.join(format!("mem-{:02}", self.attempts));
        self.attempts += 1;
        let record = self.bridge.call("mem", &request, &root, self.deadline)?;
        if record["library_sha256"] != LIBRARY_SHA
            || record["bridge_sha256"] != BRIDGE_SHA
            || record["source"] != request["source"]
            || record["command"] != request["command"]
            || record["buffers_preserved"] != true
        {
            return Err("MEM bridge identity/input binding".into());
        }
        let status: u32 = serde_json::from_value(record["status"].clone())?;
        let mut output: Vec<u8> = serde_json::from_value(record["output"].clone())?;
        if output.len() != 88 {
            return Err("MEM output extent".into());
        }
        self.confirmed += 1;
        self.native_ns = self
            .native_ns
            .checked_add(record["native_ns"].as_u64().ok_or("native time")?)
            .ok_or("native time overflow")?;
        if self.fault == Fault::CorruptMem {
            save_json(
                &root.join("HOST_FAULT.json"),
                &json!({"fault": "flip output[0] after preserving original raw response"}),
            )?;
            output[0] ^= 1;
        }
        Ok(CellMemNativeReturnV1 { status, output })
    }
}

impl CellMemNativePortV1 for NativePort<'_> {
    fn library_digest(&self) -> Digest32 {
        self.digest
    }
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> std::result::Result<CellMemNativeReturnV1, CellExecutionError> {
        self.invoke(source, command).map_err(|error| {
            eprintln!("MEM IPC stopped without retry: {error}");
            CellExecutionError::OwnerUnavailable
        })
    }
}
