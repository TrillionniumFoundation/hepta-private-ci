"""Compile the verbatim original numeric conversion loop and bind its inputs."""

import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures/numeric_rescale"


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
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == row["bytes"] and blob == row["git_blob"]
                and sha(path) == row["sha256"], "frozen numeric source changed")
        sources[row["fixture"]] = raw.decode()
        inputs[str(path)] = sha(path)
    return manifest, sources, inputs


RAW_HARNESS = r'''
use std::io::{Read, Write};
#[derive(Clone, Copy)]
enum NumericRoundingV1 { TowardZero, NearestTiesEven }
#[derive(Clone, Copy)]
struct RawProfile { rounding: NumericRoundingV1 }
impl RawProfile { fn rounding(self) -> NumericRoundingV1 { self.rounding } }
struct RawSource { values: Vec<i64> }
struct RawTarget { profile: RawProfile, minimum_raw: i64, maximum_raw: i64 }
#[derive(Clone, Copy, Debug)]
enum NumericConversionError { Overflow, OutOfRange }
fn calculate(input: &[i64], source_scale: u64, target_scale: u64,
             minimum_raw: i64, maximum_raw: i64, even: bool)
    -> Result<(Vec<i64>, u128), NumericConversionError>
{
    let source = RawSource { values: input.to_vec() };
    let target = RawTarget { minimum_raw, maximum_raw,
        profile: RawProfile { rounding: if even { NumericRoundingV1::NearestTiesEven }
                                       else { NumericRoundingV1::TowardZero } } };
    let count = source.values.len();
    let source_scale = i128::from(source_scale);
    let target_scale = i128::from(target_scale);
__ORIGINAL_LOOP__
    Ok((values, maximum_error))
}
fn word(raw: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(raw[index*8..index*8+8].try_into().unwrap())
}
fn append(raw: &mut Vec<u8>, value: u64) { raw.extend_from_slice(&value.to_le_bytes()); }
fn evaluate(raw: &[u8]) -> Vec<u8> {
    let count = word(raw, 1) as usize;
    let scales = [1_000_000, 1 << 24, 1 << 32];
    let source_scale = scales[word(raw, 2) as usize];
    let target_scale = scales[word(raw, 3) as usize];
    let even = word(raw, 3) != 0;
    let minimum = word(raw, 4) as i64;
    let maximum = word(raw, 5) as i64;
    let values = (0..count).map(|index| word(raw, 6+index) as i64).collect::<Vec<_>>();
    let mut output = Vec::new();
    match calculate(&values, source_scale, target_scale, minimum, maximum, even) {
        Ok((converted, error)) => {
            for value in [1, 0, count as u64, count as u64, u64::try_from(error).unwrap()] {
                append(&mut output, value);
            }
            for value in converted { append(&mut output, value as u64); }
        }
        Err(error) => {
            // The public error has no index. Locate its first failing prefix by
            // executing the unchanged original loop, without a second formula.
            let mut lower = 1;
            let mut upper = count;
            while lower < upper {
                let middle = lower + (upper-lower)/2;
                if calculate(&values[..middle], source_scale, target_scale, minimum, maximum, even).is_err() {
                    upper = middle;
                } else { lower = middle + 1; }
            }
            let status = match error {
                NumericConversionError::Overflow => 1,
                NumericConversionError::OutOfRange => 2,
            };
            for value in [1, status, (lower-1) as u64, 0, 0] { append(&mut output, value); }
        }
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
    source = sources["numeric_conversion.rs.txt"]
    begin = source.index("    let mut values = Vec::with_capacity(count);")
    end = source.index("    let output = NumericSignalV1 {", begin)
    selection = source[begin:end]
    require("wide.unsigned_abs()" in selection and "maximum_error.max(error)" in selection,
            "original numeric loop boundary changed")
    work.mkdir(parents=True, exist_ok=False)
    path, binary = work / "original.rs", work / "original"
    path.write_text(RAW_HARNESS.replace("__ORIGINAL_LOOP__", selection))
    rustc = os.environ.get("RUSTC", "rustc")
    command = [rustc, "--edition=2024", "-C", "overflow-checks=yes", str(path), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original numeric loop did not compile")
    inputs.update({str(path): sha(path), str(binary): sha(binary)})
    report["original"] = {
        "source_authority": manifest, "inputs": dict(inputs),
        "loop_sha256": hashlib.sha256(selection.encode()).hexdigest(),
        "harness_sha256": sha(path), "binary_sha256": sha(binary),
        "compiler": subprocess.check_output([rustc, "--version"]).decode().strip(),
        "command": command,
        "scope": "Verbatim original vector loop with raw-row and profile wrappers. First failure index is located by calling the same original loop on prefixes. Complete typed schema/registry validation and receipt digests are checked against frozen real modules by the separate consumer comparison in this gate.",
    }
    return binary, inputs
