use codex_extension_api::ToolTerminalMaterial;
use codex_hepta_contracts::Sha256Digest;
use serde_json::Value;

use super::ToolTerminalProjectionV1;

const MAX_BYTES: usize = 64 * 1024;
const MAX_NODES: usize = 4096;
const MAX_DEPTH: usize = 16;
const DOMAIN: &[u8] = b"hepta.tool-terminal.handler-response-json.v1\0";

pub(super) fn capture(material: ToolTerminalMaterial<'_>) -> ToolTerminalProjectionV1 {
    let value = match material {
        ToolTerminalMaterial::NoMaterial => return ToolTerminalProjectionV1::NoMaterial,
        ToolTerminalMaterial::Unsupported => return ToolTerminalProjectionV1::Unsupported,
        ToolTerminalMaterial::HandlerResponse(value) => value,
    };
    // Conservative escaped-size bound before cloning or serializing plaintext.
    // This profile deliberately declines deeply nested or large values.
    let mut nodes = MAX_NODES;
    let Some(bound) = encoded_bound(value, /*depth*/ 0, &mut nodes) else {
        return ToolTerminalProjectionV1::Oversize;
    };
    if bound > MAX_BYTES {
        return ToolTerminalProjectionV1::Oversize;
    }
    let mut canonical = value.clone();
    sort_objects(&mut canonical);
    let mut bytes = Vec::with_capacity(DOMAIN.len() + bound);
    bytes.extend_from_slice(DOMAIN);
    if serde_json::to_writer(&mut bytes, &canonical).is_err() {
        return ToolTerminalProjectionV1::Unsupported;
    }
    let canonical_bytes = bytes.len() - DOMAIN.len();
    if canonical_bytes > MAX_BYTES {
        return ToolTerminalProjectionV1::Oversize;
    }
    ToolTerminalProjectionV1::Observed {
        sha256: Sha256Digest::for_bytes(&bytes),
        canonical_bytes,
    }
}

fn encoded_bound(value: &Value, depth: usize, nodes: &mut usize) -> Option<usize> {
    if depth > MAX_DEPTH || *nodes == 0 {
        return None;
    }
    *nodes -= 1;
    let bounded = match value {
        Value::Null => 4,
        Value::Bool(_) => 5,
        Value::Number(value) => {
            let mut counter = BoundedCount(0);
            serde_json::to_writer(&mut counter, value).ok()?;
            counter.0
        }
        Value::String(value) => value.len().checked_mul(6)?.checked_add(2)?,
        Value::Array(values) => {
            if values.len() > *nodes {
                return None;
            }
            let mut sum = 2_usize;
            for value in values {
                sum = sum
                    .checked_add(encoded_bound(value, depth + 1, nodes)?)?
                    .checked_add(1)?;
                if sum > MAX_BYTES {
                    return None;
                }
            }
            sum
        }
        Value::Object(values) => {
            if values.len() > *nodes {
                return None;
            }
            let mut sum = 2_usize;
            for (key, value) in values {
                sum = sum
                    .checked_add(key.len().checked_mul(6)?.checked_add(4)?)?
                    .checked_add(encoded_bound(value, depth + 1, nodes)?)?;
                if sum > MAX_BYTES {
                    return None;
                }
            }
            sum
        }
    };
    (bounded <= MAX_BYTES).then_some(bounded)
}

struct BoundedCount(usize);

impl std::io::Write for BoundedCount {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        let size = self
            .0
            .checked_add(bytes.len())
            .filter(|size| *size <= MAX_BYTES)
            .ok_or_else(|| std::io::Error::other("terminal projection byte bound"))?;
        self.0 = size;
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

fn sort_objects(value: &mut Value) {
    match value {
        Value::Object(values) => {
            let mut entries = std::mem::take(values).into_iter().collect::<Vec<_>>();
            entries.sort_by(|(left, _), (right, _)| left.cmp(right));
            for (_, value) in &mut entries {
                sort_objects(value);
            }
            values.extend(entries);
        }
        Value::Array(values) => values.iter_mut().for_each(sort_objects),
        Value::Null | Value::Bool(_) | Value::Number(_) | Value::String(_) => {}
    }
}
