"""Build the verbatim old Agentd delivery decision and real JSON serialization."""

import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/cognitive_context_delivery"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def declaration(source, marker):
    start = source.rfind("#[derive", 0, source.index(marker))
    body = source.index("{", source.index(marker))
    end, depth = body + 1, 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


HARNESS = r'''
use serde::{Serialize, Deserialize};
use std::io::{Read, Write};
__PROTOCOL_TYPES__
__PROTOCOL_LIMIT__
#[allow(non_snake_case)]
fn legacy_step(encoded_bytes: usize, count: usize, limit: u16, MAX_CONTEXT_JSON_BYTES: usize) -> u64 {
    struct Response { items: Vec<u8> }
    let mut response = Response { items: vec![0; count] };
    let mut fell_through = false;
    for _ in 0..1 {
__ORIGINAL_BRANCHES__
        fell_through = true;
    }
    // Encode the observed control-flow outcome, without replacing its branches.
    if response.items.len() != count { 0 } else if fell_through { 1 } else { 2 }
}
fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index*8..index*8+8].try_into().unwrap())
}
#[derive(Deserialize)]
struct Scenario { name: String, limit: u16, contents: Vec<String> }
#[allow(non_snake_case)]
fn json_scenario(case: Scenario) -> serde_json::Value {
    let MAX_CONTEXT_JSON_BYTES = MAX_COGNITIVE_CONTEXT_BYTES;
    let limit = case.limit;
    let mut response = CognitiveContextSnapshot {
        snapshot_digest: "a".repeat(64), read_digest: "b".repeat(64),
        omitted_records: 0, items: Vec::new(), plan: None,
    };
    let mut steps = Vec::new();
    for (index, content) in case.contents.into_iter().enumerate() {
        let item = CognitiveContextItem {
            memory_id: format!("memory-{index}"), revision: index as u64 + 1,
            content, content_sha256: "c".repeat(64),
        };
        response.items.push(item);
        let encoded_bytes = serde_json::to_vec(&response).unwrap().len();
        let action = legacy_step(encoded_bytes, response.items.len(), limit, MAX_CONTEXT_JSON_BYTES);
        steps.push(serde_json::json!({"index": index, "request": [1, encoded_bytes,
            response.items.len(), usize::from(limit), MAX_CONTEXT_JSON_BYTES], "action": action}));
__ORIGINAL_BRANCHES__
    }
    serde_json::json!({"name": case.name, "steps": steps,
        "selected_ids": response.items.iter().map(|item| &item.memory_id).collect::<Vec<_>>(),
        "encoded_response": serde_json::to_string(&response).unwrap()})
}
fn main() {
    let mut raw = Vec::new();
    std::io::stdin().read_to_end(&mut raw).unwrap();
    if std::env::args().nth(1).as_deref() == Some("json-scenarios") {
        let cases: Vec<Scenario> = serde_json::from_slice(&raw).unwrap();
        let result: Vec<_> = cases.into_iter().map(json_scenario).collect();
        std::io::stdout().write_all(&serde_json::to_vec(&result).unwrap()).unwrap();
    } else {
        assert_eq!(raw.len() % 40, 0);
        let mut output = Vec::new();
        for frame in raw.chunks_exact(40) {
            let action = legacy_step(word(frame,1) as usize, word(frame,2) as usize,
                                     word(frame,3) as u16, word(frame,4) as usize);
            output.extend_from_slice(&1_u64.to_le_bytes());
            output.extend_from_slice(&action.to_le_bytes());
        }
        std::io::stdout().write_all(&output).unwrap();
    }
}
'''


def build_original(work, report):
    manifest_path = FIXTURES / "original.json"
    manifest = json.loads(manifest_path.read_bytes())
    sources, inputs = {}, {str(manifest_path): sha(manifest_path),
                          str(Path(__file__).resolve()): sha(Path(__file__))}
    for row in manifest["files"]:
        path = FIXTURES / row["fixture"]
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == row["git_blob"] and len(raw) == row["bytes"] and sha(path) == row["sha256"],
                "frozen delivery source changed")
        sources[row["fixture"]] = raw.decode()
        inputs[str(path)] = sha(path)
    core, protocol = sources["cognitive_context_core.rs.txt"], sources["agent_protocol.rs.txt"]
    begin = core.index("        if encoded_bytes > MAX_CONTEXT_JSON_BYTES - 1024 {")
    end = core.index("\n    }\n\n    let selected_read", begin)
    branches = core[begin:end]
    require(branches.count("if ") == 2 and "response.items.pop();" in branches
            and "usize::from(limit)" in branches, "original delivery selection boundary changed")
    types = "\n".join(declaration(protocol, "pub struct " + name + " {") for name in
                       ("CognitiveContextSnapshot", "CognitiveContextPlan", "CognitiveContextItem"))
    limit = next(line for line in protocol.splitlines()
                 if line.startswith("pub const MAX_COGNITIVE_CONTEXT_BYTES:"))
    code = HARNESS.replace("__PROTOCOL_TYPES__", types).replace("__PROTOCOL_LIMIT__", limit)
    code = code.replace("__ORIGINAL_BRANCHES__", branches)
    work.mkdir(parents=True, exist_ok=False)
    (work / "src").mkdir()
    path = work / "src/main.rs"
    path.write_text(code)
    for source, target in (("oracle.Cargo.toml", "Cargo.toml"), ("oracle.Cargo.lock", "Cargo.lock")):
        original = FIXTURES / source
        (work / target).write_bytes(original.read_bytes())
        inputs[str(original)] = sha(original)
    target = work / "target"
    command = [os.environ.get("CARGO", "cargo"), "build", "--locked", "--manifest-path",
               str(work / "Cargo.toml"), "--target-dir", str(target)]
    result = subprocess.run(command, capture_output=True, timeout=240)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "frozen delivery Rust/serde oracle did not compile")
    binary = target / "debug/hia-context-delivery-original"
    report["original"] = {
        "source_authority": manifest, "fixture_inputs": inputs,
        "selection_sha256": hashlib.sha256(branches.encode()).hexdigest(),
        "protocol_types_sha256": hashlib.sha256(types.encode()).hexdigest(),
        "harness_sha256": sha(path), "binary_sha256": sha(binary), "command": command,
        "compiler": subprocess.check_output([os.environ.get("RUSTC", "rustc"), "--version"]).decode().strip(),
        "boundary": "The original two branches and serialized protocol types are verbatim. JSON observations use pinned real serde_json; host authorization and state owners are outside this component gate.",
    }
    return binary, inputs
