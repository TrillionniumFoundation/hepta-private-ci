//! Allocation and exclusion for the private HIA-owned framed-digest memo.
//!
//! Rust retains no keys, digests, lookup index or cache admission decisions.
//! A contended or poisoned carrier uses the same complete stateless HIA
//! calculation. A failed native reply is always returned to the caller.

use std::sync::Mutex;
use std::sync::OnceLock;

use super::boundary;
use super::decode;
use super::encode;
use crate::CognitiveStoreError;

const GRAPH_MAGIC: u64 = u64::from_le_bytes(*b"HKGCAC01");
const CONTROL_MAGIC: u64 = u64::from_le_bytes(*b"HKGMAN01");
const BASE: usize = 16 * 1024 * 1024;
const MAX_ENTRIES: usize = 128 * 1024;
const RETAINED_BYTES: usize = 48 * 1024 * 1024;
const DESCRIPTOR_START: usize = 128 + 16 * 1024 + 65536 * 8;
const ENTRY_BYTES: usize = 56;

static MEMO: OnceLock<Mutex<Option<Memo>>> = OnceLock::new();

struct Memo {
    workspace: Vec<u8>,
    base: usize,
}

fn put(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn native(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, CognitiveStoreError> {
    codex_utils_hia_native::memory_projection_canonicalize(source, output, workspace)
        .map_err(|error| boundary(format!("canonical projection native ABI: {error}")))
}

impl Memo {
    fn allocate(
        base: usize,
        max_entries: usize,
        retained_bytes: usize,
    ) -> Result<Option<Self>, CognitiveStoreError> {
        let extent = max_entries
            .checked_mul(ENTRY_BYTES)
            .and_then(|bytes| bytes.checked_add(retained_bytes))
            .and_then(|bytes| bytes.checked_add(DESCRIPTOR_START))
            .and_then(|bytes| bytes.checked_add(base))
            .ok_or_else(|| boundary("canonical memo allocation extent overflow"))?;
        let mut workspace = Vec::new();
        if workspace.try_reserve_exact(extent).is_err() {
            // Allocation is optional. No native computation has started.
            return Ok(None);
        }
        workspace.resize(extent, /*value*/ 0);
        let mut source = [0; 64];
        put(&mut source, /*offset*/ 0, CONTROL_MAGIC);
        put(&mut source, /*offset*/ 8, /*value*/ 1);
        put(&mut source, /*offset*/ 16, base as u64);
        put(&mut source, /*offset*/ 24, max_entries as u64);
        put(&mut source, /*offset*/ 32, retained_bytes as u64);
        let mut output = [0; 64];
        let written = native(&source, &mut output, &mut workspace)?;
        let mut expected = [0; 64];
        put(&mut expected, /*offset*/ 0, /*value*/ 1);
        put(&mut expected, /*offset*/ 8, /*value*/ 1);
        put(&mut expected, /*offset*/ 16, base as u64);
        if written != 64 || output != expected {
            return Err(boundary("canonical memo initialization reply differs"));
        }
        Ok(Some(Self { workspace, base }))
    }

    fn invoke(&mut self, packet: &mut encode::Packet) -> Result<u32, CognitiveStoreError> {
        if packet.workspace.len() > self.base || self.workspace.is_empty() {
            return Err(boundary("canonical memo carrier extent is invalid"));
        }
        put(&mut packet.source, /*offset*/ 0, GRAPH_MAGIC);
        put(&mut packet.source, /*offset*/ 56, self.base as u64);
        let result = native(&packet.source, &mut packet.output, &mut self.workspace);
        // Restore the transport's original frame even when the ABI rejects.
        // No successful computation is substituted for that rejection.
        put(&mut packet.source, /*offset*/ 0, /*value*/ 1);
        put(&mut packet.source, /*offset*/ 56, /*value*/ 0);
        let written = result?;
        let extent = packet.workspace.len();
        packet.workspace.copy_from_slice(&self.workspace[..extent]);
        Ok(written)
    }

    fn control(&mut self, action: u64) -> Result<[u8; 64], CognitiveStoreError> {
        let mut source = [0; 64];
        put(&mut source, /*offset*/ 0, CONTROL_MAGIC);
        put(&mut source, /*offset*/ 8, action);
        put(&mut source, /*offset*/ 16, self.base as u64);
        let mut output = [0; 64];
        let written = native(&source, &mut output, &mut self.workspace)?;
        if written != 64
            || decode::word(&output, /*offset*/ 0)? != 1
            || decode::word(&output, /*offset*/ 8)? != action
            || decode::word(&output, /*offset*/ 16)? != self.base as u64
        {
            return Err(boundary("canonical memo lifecycle reply differs"));
        }
        Ok(output)
    }

    fn close(&mut self) -> Result<(), CognitiveStoreError> {
        if self.workspace.is_empty() {
            return Ok(());
        }
        self.control(/*action*/ 2)?;
        self.workspace.clear();
        Ok(())
    }
}

impl Drop for Memo {
    fn drop(&mut self) {
        // Explicit close returns its native error. Drop has no result channel;
        // it still calls HIA once and never publishes a graph or retries.
        drop(self.close());
    }
}

fn invoke_with(
    carrier: &Mutex<Option<Memo>>,
    packet: &mut encode::Packet,
) -> Result<u32, CognitiveStoreError> {
    if packet.workspace.len() <= BASE
        && let Ok(mut guard) = carrier.try_lock()
    {
        if guard.is_none() {
            *guard = Memo::allocate(BASE, MAX_ENTRIES, RETAINED_BYTES)?;
        }
        if let Some(memo) = guard.as_mut() {
            return memo.invoke(packet);
        }
    }
    native(&packet.source, &mut packet.output, &mut packet.workspace)
}

pub(super) fn invoke(packet: &mut encode::Packet) -> Result<u32, CognitiveStoreError> {
    invoke_with(MEMO.get_or_init(Mutex::default), packet)
}

#[cfg(test)]
#[path = "cognitive_kg_canonical_memo_tests.rs"]
mod tests;
