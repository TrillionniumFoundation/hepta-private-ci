//! Single dispatch per owner admission. There is no fallback numerical implementation.
use std::cell::Cell;
use std::io::Write;
use std::path::Path;
use std::process::Command;
use std::process::Stdio;

use codex_hepta_neuron::CellDirectQuarterNativeReturnV1;
use codex_hepta_neuron::CellDirectQuarterPortV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemNativePortV1;
use codex_hepta_neuron::CellMemNativeReturnV1;
use codex_hepta_neuron::CellVersionTraceNativeReturnV1;
use codex_hepta_neuron::CellVersionTracePortV1;
use codex_hepta_types::Digest32;

pub(super) const MEMORY: &str = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8";
pub(super) const QUARTER: &str = "aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571";
pub(super) const TRACE: &str = "160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668";

#[derive(Clone, Copy)]
pub(super) struct Port<'a> {
    pub bridge: &'a Path,
    pub libraries: &'a Path,
    pub calls: &'a Path,
    pub index: &'a Cell<usize>,
}

type Frames = (u32, [Vec<u8>; 6]);
impl Port<'_> {
    fn dispatch(
        &self,
        kernel: &str,
        input: &[u8],
        lengths: [usize; 3],
    ) -> Result<Frames, CellExecutionError> {
        let index = self.index.get() + 1;
        self.index.set(index);
        let mut child = Command::new("python3")
            .arg("-B")
            .arg(self.bridge)
            .arg(kernel)
            .arg(self.calls)
            .arg(self.libraries)
            .arg(index.to_string())
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let sent = child
            .stdin
            .take()
            .ok_or(CellExecutionError::OwnerUnavailable)?
            .write_all(input);
        let reply = child
            .wait_with_output()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if sent.is_err()
            || !reply.status.success()
            || reply.stdout.len() != 4 + 2 * (lengths.iter().sum::<usize>() + 96)
        {
            return Err(CellExecutionError::OwnerUnavailable);
        }
        let status = u32::from_le_bytes(reply.stdout[..4].try_into().expect("status width"));
        let mut offset = 4;
        let buffers = std::array::from_fn(|i| {
            let start = offset;
            offset += lengths[i / 2] + 32;
            reply.stdout[start..offset].to_vec()
        });
        Ok((status, buffers))
    }
}

impl CellMemNativePortV1 for Port<'_> {
    fn library_digest(&self) -> Digest32 {
        MEMORY.parse().expect("MEM pin")
    }
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, CellExecutionError> {
        let (status, [before, after, initial, result, op, op_after]) = self.dispatch(
            "memory",
            &[source.as_slice(), command].concat(),
            [68, 88, 68],
        )?;
        if before != after
            || op != op_after
            || &before[16..84] != source
            || &op[16..84] != command
            || initial[..16] != result[..16]
            || initial[104..] != result[104..]
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellMemNativeReturnV1 {
            status,
            output: result[16..104].to_vec(),
        })
    }
}

impl CellDirectQuarterPortV1 for Port<'_> {
    fn library_digest(&self) -> Digest32 {
        QUARTER.parse().expect("quarter pin")
    }
    fn invoke(
        &mut self,
        input: &[u8; 128],
    ) -> Result<CellDirectQuarterNativeReturnV1, CellExecutionError> {
        let (
            status,
            [
                input_before,
                input_after,
                output_before,
                output_after,
                workspace_before,
                workspace_after,
            ],
        ) = self.dispatch("quarter", input, [128, 128, 0])?;
        Ok(CellDirectQuarterNativeReturnV1 {
            status,
            input_before,
            input_after,
            output_before,
            output_after,
            workspace_before,
            workspace_after,
        })
    }
}

impl CellVersionTracePortV1 for Port<'_> {
    fn library_digest(&self) -> Digest32 {
        TRACE.parse().expect("trace pin")
    }
    fn invoke(
        &mut self,
        input: &[u8; 832],
    ) -> Result<CellVersionTraceNativeReturnV1, CellExecutionError> {
        let (
            status,
            [
                input_before,
                input_after,
                output_before,
                output_after,
                workspace_before,
                workspace_after,
            ],
        ) = self.dispatch("trace", input, [832, 832, 0])?;
        Ok(CellVersionTraceNativeReturnV1 {
            status,
            input_before,
            input_after,
            output_before,
            output_after,
            workspace_before,
            workspace_after,
        })
    }
}
