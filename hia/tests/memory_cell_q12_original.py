"""Build the byte-exact original Memory Cell Q12 method as a Rust oracle."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/memory_cell_q12"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def save(path, raw):
    with Path(path).open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())


def frozen_method():
    manifest_path = FIXTURES / "original.json"
    manifest = json.loads(manifest_path.read_bytes())
    path = FIXTURES / manifest["fixture"]
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(len(raw) == manifest["bytes"] and blob == manifest["git_blob"]
            and sha(path) == manifest["sha256"], "frozen Memory Cell source changed")
    source = raw.decode()
    begin = source.index("    pub fn predict_q12(\n")
    end = source.index("\n    }\n}", begin) + 6
    method = source[begin:end]
    require(hashlib.sha256(method.encode()).hexdigest() == manifest["method_sha256"],
            "original Memory Cell method boundary changed")
    inputs = {str(item): sha(item) for item in (manifest_path, path, Path(__file__).resolve())}
    return manifest, method, inputs

HARNESS_PREFIX = "use std::io::{Read, Write};\nconst Q12: i64 = 4096;\n#[derive(Debug)]\nenum MemoryCellModelError { InvalidInput }\nstruct MemoryCellReadoutV1 { value: u32, logits_q24: Vec<i64> }\nstruct MemoryCellArtifactV1 {\n input_dimension: usize, hidden_width: usize, output_bits: usize, weights: Vec<i16>,\n}\nimpl MemoryCellArtifactV1 {\n"
HARNESS_SUFFIX = "\n}\nfn take_u32(input: &[u8], offset: &mut usize) -> usize {\n let end = offset.checked_add(4).expect(\"offset overflow\");\n let value=u32::from_le_bytes(input[*offset..end].try_into().expect(\"word\"));\n *offset=end; value as usize\n}\nfn take_weights(input: &[u8], offset: &mut usize, count: usize) -> Vec<i16> {\n let end=offset.checked_add(count.checked_mul(2).expect(\"length\")).expect(\"end\");\n let result=input[*offset..end].chunks_exact(2).map(|p|i16::from_le_bytes([p[0],p[1]])).collect();\n *offset=end; result\n}\nfn main() {\n let mut input=Vec::new();std::io::stdin().read_to_end(&mut input).expect(\"input\");\n let mut at=0;let cases=take_u32(&input,&mut at);assert!(cases<=10000);\n let mut output=Vec::new();\n for _ in 0..cases {\n  let n=take_u32(&input,&mut at);let h=take_u32(&input,&mut at);let b=take_u32(&input,&mut at);\n  assert!((1..=512).contains(&n)&&(1..=1024).contains(&h)&&(1..=32).contains(&b));\n  let feature_count=take_u32(&input,&mut at);let weight_count=take_u32(&input,&mut at);\n  assert!(feature_count<=513&&weight_count==(n+1)*h+(h+1)*b);\n  let features=take_weights(&input,&mut at,feature_count);let weights=take_weights(&input,&mut at,weight_count);\n  let artifact=MemoryCellArtifactV1{input_dimension:n,hidden_width:h,output_bits:b,weights};\n  match artifact.predict_q12(&features) {\n   Ok(r)=>{output.extend_from_slice(&0u32.to_le_bytes());output.extend_from_slice(&r.value.to_le_bytes());output.extend_from_slice(&(r.logits_q24.len() as u32).to_le_bytes());for v in r.logits_q24{output.extend_from_slice(&v.to_le_bytes());}},\n   Err(MemoryCellModelError::InvalidInput)=>{output.extend_from_slice(&1u32.to_le_bytes());output.extend_from_slice(&[0u8;8]);}\n  }\n }\n assert_eq!(at,input.len());\n std::io::stdout().write_all(&output).expect(\"output\");\n}\n"

def build_original(work, report):
    manifest, method, inputs = frozen_method()
    work.mkdir(parents=True, exist_ok=False)
    path, binary = work / "original.rs", work / "original"
    save(path, (HARNESS_PREFIX + method + HARNESS_SUFFIX).encode())
    rustc = os.environ.get("RUSTC", "rustc")
    command = [rustc, "--edition=2024", "-C", "opt-level=2",
               "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    save(work / "compile.stdout", result.stdout)
    save(work / "compile.stderr", result.stderr)
    require(result.returncode == 0, "original Memory Cell method did not compile")
    launcher = Path(shutil.which(rustc)).resolve()
    sysroot = Path(subprocess.check_output([rustc, "--print", "sysroot"]).decode().strip())
    compiler = sysroot / "bin/rustc"
    inputs.update({str(item): sha(item) for item in (path, binary, launcher, compiler)})
    report["original"] = {
        "source_authority": manifest, "inputs": dict(inputs),
        "method_sha256": hashlib.sha256(method.encode()).hexdigest(),
        "harness_sha256": sha(path), "binary_sha256": sha(binary),
        "compiler": subprocess.check_output([rustc, "--version"]).decode().strip(),
        "compiler_sha256": sha(compiler), "command": command,
        "scope": "Verbatim original predict_q12 method. Typed artifact, manifest, request, budgets and journal ownership require both complete consumer profiles.",
    }
    return binary, inputs
