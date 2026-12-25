"""Extract unchanged Rust numeric evaluation; wrap only the bounded frame ABI."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUBJECT_SHA = "1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7"
subject = (ROOT / "rust_subject.rs").read_bytes()
assert hashlib.sha256(subject).hexdigest() == SUBJECT_SHA
source = subject.decode()
start = source.index("        let row_count = self.action_width + 2;")
end = source.index("        let action_digest = canonical_cell_head_action_digest_v1(", start)
excerpt = source[start:end]
header = '''// Generated from pinned rust_subject.rs plus independent frame adapter.
// NUMERIC evaluation only: owner, digest and generation are excluded.
use std::sync::Arc;
const CELL_HEAD_Q24_SCALE: i128 = 1 << 24;
const MAX_CELL_HEAD_Q24_V1: i64 = 8 << 24;
#[derive(Debug)]
enum CellHeadError { ArithmeticOverflow, OutputRangeViolation }
struct NumericHead {
    input_width: usize,
    action_width: usize,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}
struct NumericOutput {
    action_logits_q24: Arc<[i64]>,
    value_q24: i64,
    uncertainty_q24: i64,
    abstain: bool,
}
impl NumericHead {
    fn evaluate_numeric(&self, features: &[i64]) -> Result<NumericOutput, CellHeadError> {
'''
footer = '''        Ok(NumericOutput { action_logits_q24, value_q24, uncertainty_q24, abstain })
    }
}
'''

if __name__ == "__main__":
    adapter = (ROOT / "reference_adapter.rs.txt").read_text()
    (ROOT / "reference.rs").write_text(header + excerpt + footer + adapter)
    (ROOT / "RUST_SOURCE_PIN.json").write_text(json.dumps({
        "source_commit": "e76b324a27d8fdb4a3aeddbf2794123c860c48d5",
        "source_path": "codex-rs/hepta-neuron/src/cell_head.rs",
        "source_sha256": SUBJECT_SHA,
        "numeric_excerpt_sha256": hashlib.sha256(excerpt.encode()).hexdigest(),
        "extraction_start": "let row_count = self.action_width + 2;",
        "extraction_end_exclusive": "let action_digest = canonical_cell_head_action_digest_v1(",
        "scope": "unchanged numeric excerpt only; no identity/digest/generation validation",
    }, indent=2) + "\n")
