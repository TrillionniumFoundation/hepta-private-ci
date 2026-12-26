"""Extract the unchanged validated V2 selection and comparators from frozen Rust."""

import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/context_selection"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def declaration(source, marker):
    begin = source.index(marker)
    body = source.index("{", begin)
    depth, end = 1, body + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[begin:end]


HARNESS = r"""
use std::collections::{BTreeMap, BTreeSet};
use std::cmp::Ordering;
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct FixedQ32(i64);
impl FixedQ32 { fn raw(&self) -> i64 { self.0 } }
#[derive(Clone)]
struct TokenizationReceiptV2(u64);
impl TokenizationReceiptV2 { fn token_count(&self) -> u64 { self.0 } }
#[derive(Clone)]
struct ContextCandidateV2 {
    item_id: u64,
    role: ContextRoleV2,
    tokenization: TokenizationReceiptV2,
    expected_value: FixedQ32,
}
struct Request { token_budget: u64 }
#[derive(Debug)]
enum ContextCompilerV2Error {
    UnknownMandatoryItem(String), Arithmetic,
    InsufficientMandatoryBudget { required_tokens: u64, token_budget: u64 },
}
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
__ROLE__
__PLACEMENT__
__VALUE_ORDER__
fn select(
    request: Request,
    by_id: BTreeMap<u64, ContextCandidateV2>,
    mandatory_ids: BTreeSet<u64>,
) -> Result<(u64, u64, Vec<ContextCandidateV2>, Vec<u64>), ContextCompilerV2Error> {
__ORIGINAL_SELECTION__
    Ok((mandatory_tokens, used_tokens, selected, omitted))
}
fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index * 8..index * 8 + 8].try_into().unwrap())
}
fn append(output: &mut Vec<u8>, value: u64) {
    output.extend_from_slice(&value.to_le_bytes());
}
fn evaluate(raw: &[u8]) -> Vec<u8> {
    let n = word(raw, 1);
    let mut by_id = BTreeMap::new();
    let mut mandatory_ids = BTreeSet::new();
    for item_id in 0..n {
        let at = 3 + item_id as usize * 4;
        let role = match word(raw, at) {
            0 => ContextRoleV2::TrustedInstruction,
            1 => ContextRoleV2::Schema,
            2 => ContextRoleV2::UntrustedEvidence,
            _ => panic!("oracle receives validated input"),
        };
        by_id.insert(item_id, ContextCandidateV2 {
            item_id, role,
            tokenization: TokenizationReceiptV2(word(raw, at + 1)),
            expected_value: FixedQ32(word(raw, at + 2).try_into().unwrap()),
        });
        if word(raw, at + 3) == 1 { mandatory_ids.insert(item_id); }
    }
    let result = select(Request { token_budget: word(raw, 2) }, by_id, mandatory_ids);
    let mut output = Vec::new();
    match result {
        Ok((required, used, selected, omitted)) => {
            for value in [1, 0, required, used, selected.len() as u64, omitted.len() as u64] {
                append(&mut output, value);
            }
            for row in selected { append(&mut output, row.item_id); }
            for row in omitted { append(&mut output, row); }
        },
        Err(ContextCompilerV2Error::InsufficientMandatoryBudget { required_tokens, .. }) => {
            for value in [1, 1, required_tokens, 0, 0, 0] { append(&mut output, value); }
        },
        Err(error) => panic!("unexpected original error: {error:?}"),
    }
    output
}
fn main() {
    use std::io::{Read, Write};
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut at = 0;
    let mut output = Vec::new();
    while at < input.len() {
        let size = u64::from_le_bytes(input[at..at+8].try_into().unwrap()) as usize;
        at += 8;
        let result = evaluate(&input[at..at+size]);
        at += size;
        append(&mut output, result.len() as u64);
        output.extend_from_slice(&result);
    }
    std::io::stdout().write_all(&output).unwrap();
}
"""


def build_original(work, report):
    manifest_path = FIXTURES / "original.json"
    manifest = json.loads(manifest_path.read_bytes())
    row = manifest["files"][0]
    source_path = FIXTURES / row["fixture"]
    raw = source_path.read_bytes()
    identity = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(len(raw) == row["bytes"] and identity == row["git_blob"]
            and sha(source_path) == row["sha256"], "frozen original context source changed")
    source = raw.decode()
    begin = source.index("    let mandatory_tokens = mandatory_ids.iter().try_fold(")
    end = source.index("    omitted.sort();", begin) + len("    omitted.sort();")
    selection = source[begin:end]
    code = HARNESS.replace("__ROLE__", declaration(source, "pub enum ContextRoleV2 {"))
    code = code.replace("__PLACEMENT__", declaration(source, "fn context_placement_order("))
    code = code.replace("__VALUE_ORDER__", declaration(source, "fn value_per_token_order("))
    code = code.replace("__ORIGINAL_SELECTION__", selection)
    work.mkdir(parents=True, exist_ok=False)
    path, binary = work / "original.rs", work / "original"
    path.write_text(code)
    rustc = os.environ.get("RUSTC", "rustc")
    command = [rustc, "--edition=2024", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original selection compilation failed")
    inputs = {str(p): sha(p) for p in (source_path, manifest_path)}
    report["original"] = {
        "source_authority": manifest, "fixture_inputs": inputs,
        "selection_sha256": hashlib.sha256(selection.encode()).hexdigest(),
        "harness_sha256": sha(path), "binary_sha256": sha(binary),
        "compiler": subprocess.check_output([rustc, "--version"]).decode().strip(),
        "command": command, "exit_code": result.returncode,
        "harness_boundary": "Validated rows use ordered ordinal IDs and representation-only type wrappers; selection and both comparators are verbatim extracted Rust. Full consumer tests separately cover admission and receipts.",
    }
    return binary, inputs
