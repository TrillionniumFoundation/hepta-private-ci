"""Compile the exact retained world-model projection function as the Rust oracle."""
import hashlib
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "hia/tests/fixtures/world_model_probabilities/world_model.rs.txt"
FIXTURE_SHA256 = "187d835b25e81fe9b14137d3320f624e2627074aa18a90606aa36d261976bcac"
FIXTURE_GIT_BLOB = "556313af114ccfcc3e1215f4da8cd20529f9ae24"


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_original(work, rustc, report):
    work.mkdir(parents=True, exist_ok=False)
    raw = FIXTURE.read_bytes()
    require(len(raw) == 17221 and sha(FIXTURE) == FIXTURE_SHA256, "original world-model fixture changed")
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(blob == FIXTURE_GIT_BLOB, "original world-model Git blob differs")
    functions = re.findall(r"^fn exact_probabilities\(.*?^}\n", raw.decode(), re.M | re.S)
    require(len(functions) == 1, "original probability function extraction is ambiguous")
    harness = r'''
use std::collections::BTreeMap;
use std::io::{Read, Write};

type StableId = String;
const Q32_SCALE: u64 = 1_u64 << 32;
#[derive(Debug)]
enum WorldModelError { Arithmetic }
struct ProbabilityQ32(u64);
impl ProbabilityQ32 {
    fn from_raw(value: u64) -> Result<Self, ()> {
        if value <= Q32_SCALE { Ok(Self(value)) } else { Err(()) }
    }
}
struct TransitionBranchV1 {
    next_state_id: StableId,
    count: u32,
    probability: ProbabilityQ32,
}
ORIGINAL_FUNCTION

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut position = 0_usize;
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    while position < input.len() {
        assert!(position + 4 <= input.len());
        let length = u32::from_le_bytes(input[position..position + 4].try_into().unwrap()) as usize;
        position += 4;
        assert!(position + length <= input.len());
        let raw = &input[position..position + length];
        position += length;
        assert!(length >= 32);
        let word = |at: usize| u64::from_le_bytes(raw[at..at + 8].try_into().unwrap());
        assert_eq!(word(0), 1);
        assert_eq!(word(24), 0);
        let total = u32::try_from(word(8)).unwrap();
        let n = usize::try_from(word(16)).unwrap();
        assert!((1..=65536).contains(&total) && (1..=1024).contains(&n));
        assert_eq!(length, 32 + n * 8);
        let mut counts = BTreeMap::new();
        let mut sum = 0_u64;
        for index in 0..n {
            let count = u32::try_from(word(32 + index * 8)).unwrap();
            assert!((1..=total).contains(&count));
            sum += u64::from(count);
            counts.insert(format!("state-{index:04}"), count);
        }
        assert_eq!(sum, u64::from(total));
        let branches = exact_probabilities(total, counts).unwrap();
        assert_eq!(branches.len(), n);
        let extent = u32::try_from(32 + n * 16).unwrap();
        output.write_all(&extent.to_le_bytes()).unwrap();
        for value in [1, u64::from(total), n as u64, 0] {
            output.write_all(&value.to_le_bytes()).unwrap();
        }
        for (index, branch) in branches.iter().enumerate() {
            assert_eq!(branch.next_state_id, format!("state-{index:04}"));
            output.write_all(&u64::from(branch.count).to_le_bytes()).unwrap();
            output.write_all(&branch.probability.0.to_le_bytes()).unwrap();
        }
    }
    output.flush().unwrap();
}
'''.replace("ORIGINAL_FUNCTION", functions[0])
    source = work / "original.rs"
    binary = work / "original"
    source.write_text(harness)
    selected = Path(rustc).resolve(strict=True)
    sysroot = subprocess.run([str(selected), "--print", "sysroot"], capture_output=True, timeout=30)
    (work / "rustc-sysroot.stdout").write_bytes(sysroot.stdout)
    (work / "rustc-sysroot.stderr").write_bytes(sysroot.stderr)
    require(sysroot.returncode == 0, "original Rust sysroot unavailable")
    compiler = (Path(sysroot.stdout.decode().strip()) / "bin/rustc").resolve(strict=True)
    version = subprocess.run([str(compiler), "--version"], capture_output=True, timeout=30)
    (work / "rustc-version.stdout").write_bytes(version.stdout)
    (work / "rustc-version.stderr").write_bytes(version.stderr)
    require(version.returncode == 0 and version.stdout.startswith(b"rustc 1.96.0 "),
            "original pinned Rust version differs")
    command = [str(compiler), "--edition=2024", "-C", "opt-level=2", str(source), "-o", str(binary)]
    try:
        result = subprocess.run(command, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired as error:
        (work / "original-build.stdout").write_bytes(error.stdout or b"")
        (work / "original-build.stderr").write_bytes(error.stderr or b"")
        report["original_compile_failure"] = {
            "command": command, "timeout_seconds": 120, "timed_out": True,
            "returncode": None, "compiler_sha256": sha(compiler),
            "harness_sha256": sha(source), "fixture_sha256": sha(FIXTURE),
        }
        raise
    (work / "original-build.stdout").write_bytes(result.stdout)
    (work / "original-build.stderr").write_bytes(result.stderr)
    report["original"] = {
        "source_commit": "28f09d8d1c0233f14adfb330b95ef279543b9491",
        "source_path": "codex-rs/hepta-bellman-operator/src/world_model.rs",
        "fixture_sha256": FIXTURE_SHA256,
        "fixture_git_blob": FIXTURE_GIT_BLOB,
        "retained_function": functions[0],
        "retained_function_sha256": hashlib.sha256(functions[0].encode()).hexdigest(),
        "harness_sha256": sha(source),
        "compiler": str(compiler),
        "compiler_sha256": sha(compiler),
        "command": command,
        "compile_returncode": result.returncode,
        "transparent_fixture_types": {
            "StableId": "String on distinct state-0000..state-1023 values; original lexical order equals canonical input index.",
            "ProbabilityQ32": "u64 wrapper with original inclusive 0..2^32 admission.",
            "numeric_function": "Exact original function bytes, including u128 quotient/remainder, stable sort, allocation and final checksum.",
            "owner_tests": "Separately compare against the original function in the real Bellman crate and real StableId/ProbabilityQ32 types.",
        },
    }
    require(result.returncode == 0, "original probability oracle did not compile")
    report["original"]["binary_sha256"] = sha(binary)
    return binary, {str(path): sha(path) for path in (FIXTURE, Path(__file__).resolve(), source, binary, compiler)}
