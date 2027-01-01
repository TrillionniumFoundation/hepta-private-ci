use codex_extension_api::ToolTerminalMaterial;
use serde_json::Value;
use sha2::Digest;
use sha2::Sha256;

const MAX_BYTES: usize = ToolTerminalMaterial::MAX_CANONICAL_BYTES;
const MAX_NODES: usize = 4096;
const MAX_DEPTH: usize = 16;
const DOMAIN: &[u8] = b"hepta.tool-terminal.handler-response-json.v1\0";

pub(super) fn capture(value: &Value) -> ToolTerminalMaterial {
    // Conservative escaped-size bound before cloning or serializing plaintext.
    // This profile deliberately declines deeply nested or large values.
    let mut nodes = MAX_NODES;
    if encoded_bound(value, /*depth*/ 0, &mut nodes).is_none() {
        return ToolTerminalMaterial::Oversize;
    }
    let mut canonical = value.clone();
    sort_objects(&mut canonical);
    let mut output = ProjectionWriter {
        hash: Sha256::new(),
        bytes: 0,
    };
    output.hash.update(DOMAIN);
    if serde_json::to_writer(&mut output, &canonical).is_err() {
        return ToolTerminalMaterial::Unsupported;
    }
    ToolTerminalMaterial::Observed {
        sha256: output.hash.finalize().into(),
        canonical_bytes: output.bytes,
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

struct ProjectionWriter {
    hash: Sha256,
    bytes: usize,
}

impl std::io::Write for ProjectionWriter {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.bytes = extend_count(self.bytes, bytes)?;
        self.hash.update(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

fn extend_count(count: usize, bytes: &[u8]) -> std::io::Result<usize> {
    count
        .checked_add(bytes.len())
        .filter(|size| *size <= MAX_BYTES)
        .ok_or_else(|| std::io::Error::other("terminal projection byte bound"))
}

struct BoundedCount(usize);

impl std::io::Write for BoundedCount {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.0 = extend_count(self.0, bytes)?;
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

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn commits_canonical_handler_json_without_returning_plaintext() {
        let forward = serde_json::from_str(r#"{"outer":{"a":true,"z":false},"items":[1,2]}"#)
            .expect("structured fixture");
        let reversed = serde_json::from_str(r#"{"items":[1,2],"outer":{"z":false,"a":true}}"#)
            .expect("same fixture with reordered keys");
        let canonical = br#"{"items":[1,2],"outer":{"a":true,"z":false}}"#;
        let mut hash = Sha256::new();
        hash.update(DOMAIN);
        hash.update(canonical);
        let expected = ToolTerminalMaterial::Observed {
            sha256: hash.finalize().into(),
            canonical_bytes: canonical.len(),
        };
        assert_eq!(capture(&forward), expected);
        assert_eq!(capture(&reversed), expected);
        assert_ne!(
            capture(&json!({"items": [2, 1], "outer": {"a": true, "z": false}})),
            expected
        );
    }

    #[test]
    fn declines_overlarge_or_deep_handler_json() {
        let large = Value::String("x".repeat(MAX_BYTES + 1));
        let many = Value::Array(vec![Value::Null; MAX_NODES]);
        let deep = (0..=MAX_DEPTH).fold(Value::Null, |inner, _| json!([inner]));
        for value in [large, many, deep] {
            assert_eq!(capture(&value), ToolTerminalMaterial::Oversize);
        }
    }
}
