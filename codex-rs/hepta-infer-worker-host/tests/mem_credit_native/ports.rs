//! Typed views over one actual, bounded child-call ledger.
use super::Result;
use super::files;
use super::transport::Bridge;
use codex_hepta_neuron::CellDirectQuarterNativeReturnV1;
use codex_hepta_neuron::CellDirectQuarterPortV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemNativePortV1;
use codex_hepta_neuron::CellMemNativeReturnV1;
use codex_hepta_neuron::CellVersionTraceNativeReturnV1;
use codex_hepta_neuron::CellVersionTracePortV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use std::cell::RefCell;
use std::rc::Rc;

pub type SharedBridge = Rc<RefCell<Bridge>>;
pub struct Quarter {
    shared: SharedBridge,
    library: Digest32,
}
pub struct Trace {
    shared: SharedBridge,
    library: Digest32,
}
pub struct Memory {
    shared: SharedBridge,
    library: Digest32,
}
pub struct Ports {
    pub quarter: Quarter,
    pub trace: Trace,
    pub memory: Memory,
    pub shared: SharedBridge,
}
impl Ports {
    pub fn new(bridge: Bridge) -> Result<Self> {
        let library = |kind: &str| -> Result<Digest32> {
            Ok(files::field(&bridge.config.value["libraries"][kind], "sha256")?.parse()?)
        };
        let quarter = library("quarter")?;
        let trace = library("trace")?;
        let memory = library("memory")?;
        let shared = Rc::new(RefCell::new(bridge));
        Ok(Self {
            quarter: Quarter {
                shared: Rc::clone(&shared),
                library: quarter,
            },
            trace: Trace {
                shared: Rc::clone(&shared),
                library: trace,
            },
            memory: Memory {
                shared: Rc::clone(&shared),
                library: memory,
            },
            shared,
        })
    }
}
fn invoke(
    shared: &SharedBridge,
    kind: &str,
    input: &[u8],
    command: Option<&[u8]>,
) -> std::result::Result<Value, CellExecutionError> {
    let mut bridge = shared
        .try_borrow_mut()
        .map_err(|_| CellExecutionError::StateTransitionRejected)?;
    bridge
        .call(kind, input, command)
        .map_err(|_| CellExecutionError::StateTransitionRejected)
}
fn bytes(value: &Value, key: &str, len: usize) -> Result<Vec<u8>> {
    let bytes: Vec<u8> = serde_json::from_value(value[key].clone())?;
    if bytes.len() != len {
        return Err("complete raw buffer width".into());
    }
    Ok(bytes)
}
fn status(value: &Value) -> Result<u32> {
    Ok(u32::try_from(
        value["status"].as_u64().ok_or("raw uint32 status")?,
    )?)
}
fn reject(shared: &SharedBridge, kind: &str, reason: &str) -> CellExecutionError {
    if let Ok(mut bridge) = shared.try_borrow_mut() {
        // Complete raw bytes are already retained; annotation cannot authorize retry.
        let _ = bridge.reject_return(kind, reason);
    }
    CellExecutionError::StateTransitionRejected
}
impl CellDirectQuarterPortV1 for Quarter {
    fn library_digest(&self) -> Digest32 {
        self.library
    }
    fn invoke(
        &mut self,
        input: &[u8; 128],
    ) -> std::result::Result<CellDirectQuarterNativeReturnV1, CellExecutionError> {
        let value = invoke(&self.shared, "quarter", input, None)?;
        let result = (|| -> Result<_> {
            Ok(CellDirectQuarterNativeReturnV1 {
                status: status(&value)?,
                input_before: bytes(&value, "input_before", 160)?,
                input_after: bytes(&value, "input_after", 160)?,
                output_before: bytes(&value, "output_before", 160)?,
                output_after: bytes(&value, "output_after", 160)?,
                workspace_before: bytes(&value, "workspace_before", 32)?,
                workspace_after: bytes(&value, "workspace_after", 32)?,
            })
        })();
        result.map_err(|error| reject(&self.shared, "quarter", &error.to_string()))
    }
}
impl CellVersionTracePortV1 for Trace {
    fn library_digest(&self) -> Digest32 {
        self.library
    }
    fn invoke(
        &mut self,
        input: &[u8; 832],
    ) -> std::result::Result<CellVersionTraceNativeReturnV1, CellExecutionError> {
        let value = invoke(&self.shared, "trace", input, None)?;
        let result = (|| -> Result<_> {
            Ok(CellVersionTraceNativeReturnV1 {
                status: status(&value)?,
                input_before: bytes(&value, "input_before", 864)?,
                input_after: bytes(&value, "input_after", 864)?,
                output_before: bytes(&value, "output_before", 864)?,
                output_after: bytes(&value, "output_after", 864)?,
                workspace_before: bytes(&value, "workspace_before", 32)?,
                workspace_after: bytes(&value, "workspace_after", 32)?,
            })
        })();
        result.map_err(|error| reject(&self.shared, "trace", &error.to_string()))
    }
}
impl CellMemNativePortV1 for Memory {
    fn library_digest(&self) -> Digest32 {
        self.library
    }
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> std::result::Result<CellMemNativeReturnV1, CellExecutionError> {
        let value = invoke(&self.shared, "memory", source, Some(command))?;
        let result = (|| -> Result<_> {
            let input_before = bytes(&value, "input_before", 100)?;
            let input_after = bytes(&value, "input_after", 100)?;
            let output_before = bytes(&value, "output_before", 120)?;
            let output_after = bytes(&value, "output_after", 120)?;
            let command_before = bytes(&value, "workspace_before", 100)?;
            let command_after = bytes(&value, "workspace_after", 100)?;
            let mut wanted_source = vec![0xD3; 100];
            wanted_source[16..84].copy_from_slice(source);
            let mut wanted_command = vec![0xC7; 100];
            wanted_command[16..84].copy_from_slice(command);
            if input_before != wanted_source
                || input_after != input_before
                || command_before != wanted_command
                || command_after != command_before
                || output_before != vec![0xA5; 120]
                || output_after[..16] != [0xA5; 16]
                || output_after[104..] != [0xA5; 16]
            {
                return Err(
                    "original MEM port guard/input contract failed; full raw quarantined".into(),
                );
            }
            // Legacy MEM only represents status plus88 output. Numerical error
            // remains an actual return. Guard/input error leaves BEGIN pending.
            Ok(CellMemNativeReturnV1 {
                status: status(&value)?,
                output: output_after[16..104].to_vec(),
            })
        })();
        result.map_err(|error| reject(&self.shared, "memory", &error.to_string()))
    }
}
