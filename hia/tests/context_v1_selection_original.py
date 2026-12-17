"""Compile the exact old V1 mandatory sum and ordered optional selection."""

import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/context_v1_selection"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen_sources():
    manifest_path = FIXTURES / "original.json"
    manifest = json.loads(manifest_path.read_bytes())
    inputs = {str(path): sha(path) for path in (manifest_path, Path(__file__).resolve())}
    sources = {}
    for row in manifest["files"]:
        path = FIXTURES / row["fixture"]
        raw = path.read_bytes()
        identity = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == row["bytes"] and identity == row["git_blob"]
                and sha(path) == row["sha256"], "frozen V1 context source changed")
        sources[row["fixture"]] = raw.decode()
        inputs[str(path)] = sha(path)
    return manifest, sources, inputs


RAW_HARNESS = r'''
use std::collections::BTreeSet;
use std::io::{Read, Write};
#[derive(Clone, Copy)]
enum ContextRole { TrustedInstruction, UntrustedEvidence }
#[derive(Clone)]
struct ContextItem { item_id: u64, role: ContextRole, token_count: u64 }
struct Request { token_budget: u64, items: Vec<ContextItem> }
#[derive(Debug)]
enum Error {
    Arithmetic,
    InsufficientContext { required_tokens: u128, token_budget: u64 },
}
fn select(request: Request, mandatory_ids: BTreeSet<u64>)
    -> Result<(u128, u64, Vec<ContextItem>), Error>
{
__ORIGINAL_SELECTION__
    Ok((required_tokens, used_tokens, included))
}
fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index*8..index*8+8].try_into().unwrap())
}
fn append(raw: &mut Vec<u8>, value: u64) { raw.extend_from_slice(&value.to_le_bytes()); }
fn evaluate(raw: &[u8]) -> Vec<u8> {
    let count = word(raw, 1);
    let items = (0..count).map(|index| ContextItem {
        item_id: index, role: ContextRole::UntrustedEvidence,
        token_count: word(raw, 3 + index as usize * 2),
    }).collect();
    let mandatory = (0..count)
        .filter(|index| word(raw, 4 + *index as usize * 2) == 1).collect();
    let mut output = Vec::new();
    match select(Request { token_budget: word(raw, 2), items }, mandatory) {
        Ok((required, used, included)) => {
            for value in [1, 0, required as u64, (required >> 64) as u64, used, count] {
                append(&mut output, value);
            }
            let selected: BTreeSet<_> = included.iter().map(|item| item.item_id).collect();
            for index in 0..count { append(&mut output, u64::from(selected.contains(&index))); }
        }
        Err(Error::InsufficientContext { required_tokens, .. }) => {
            for value in [1, 1, required_tokens as u64, (required_tokens >> 64) as u64, 0, 0] {
                append(&mut output, value);
            }
        }
        Err(error) => panic!("unexpected original V1 selection error: {error:?}"),
    }
    output
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut at = 0;
    let mut output = Vec::new();
    while at < input.len() {
        let size = u64::from_le_bytes(input[at..at+8].try_into().unwrap()) as usize;
        at += 8;
        let reply = evaluate(&input[at..at+size]);
        at += size;
        append(&mut output, reply.len() as u64);
        output.extend_from_slice(&reply);
    }
    std::io::stdout().write_all(&output).unwrap();
}
'''


def build_original(work, report):
    manifest, sources, inputs = frozen_sources()
    source = sources["context_lib.rs.txt"]
    begin = source.index("    let required_tokens = request\n")
    end = source.index("\n    let mut bytes = Vec::new();", begin)
    selection = source[begin:end]
    require("sum::<u128>()" in selection and
            "item.token_count > optional_budget" in selection,
            "original V1 selection boundary changed")
    work.mkdir(parents=True, exist_ok=False)
    path, binary = work / "original.rs", work / "original"
    path.write_text(RAW_HARNESS.replace("__ORIGINAL_SELECTION__", selection))
    rustc = os.environ.get("RUSTC", "rustc")
    command = [rustc, "--edition=2024", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original V1 selection did not compile")
    inputs.update({str(path): sha(path), str(binary): sha(binary)})
    report["original"] = {
        "source_authority": manifest, "inputs": dict(inputs),
        "selection_sha256": hashlib.sha256(selection.encode()).hexdigest(),
        "harness_sha256": sha(path), "binary_sha256": sha(binary),
        "compiler": subprocess.check_output([rustc, "--version"]).decode().strip(),
        "command": command,
        "scope": "Verbatim original selection over already ordered rows with ordinal identity wrappers. Full V1 compilation, requirement errors and receipt digests are compared by the separate original/current consumer harness in this same gate.",
    }
    return binary, inputs
