"""Build the frozen active-confidence arithmetic with its original fixed types."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import tomllib

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = {
    "revision": "93f49478b7056c33f1dd11ef837af70db24594f6",
    "path": "codex-rs/hepta-memory-retrieval/src/engram.rs",
    "bytes": 60379,
    "sha256": "6fea156882a195a48f8fb8aa3d64985481151a504f16a5f2a72e4a2b59489daf",
    "git_blob": "5c9688622073f71fec68d733d0d11ca33734ebbf",
    "fixture": "hia/tests/fixtures/memory_engram_active_confidence/engram.rs.txt",
    "function": "active_confidence",
    "function_bytes": 1110,
    "function_sha256": "0e1b30b4336e9dd171d6abce1141830ae16604302ea0963a089bc271d36da2dd",
    "fixed_types": {
        "path": "codex-rs/hepta-types/src/fixed.rs",
        "bytes": 5451,
        "sha256": "f779edacd5aea64356628e9bb23d51ae13b0f163f0e1b211044b3a37a20cb3bc",
        "git_blob": "b5cf0de5e013e4f6d4416609de0f293d7865203e",
        "fixture": "hia/tests/fixtures/memory_engram_active_confidence/fixed.rs.txt",
    },
}

HARNESS = r'''
#[path = "fixed.rs"]
mod original_fixed;
use original_fixed::{FixedQ32, ProbabilityQ32};
use std::io::{Read, Write};

#[derive(Debug)]
enum EngramErrorV1 { Arithmetic }

struct ActiveEngramNodeV1 {
    activation: FixedQ32,
    confidence: ProbabilityQ32,
}

ORIGINAL_FUNCTION

fn main() {
    let mut data = Vec::new();
    std::io::stdin().read_to_end(&mut data).unwrap();
    let mut cursor = 0;
    let mut output = std::io::stdout().lock();
    while cursor < data.len() {
        assert!(cursor + 8 <= data.len());
        let length = u64::from_le_bytes(data[cursor..cursor + 8].try_into().unwrap());
        let length = usize::try_from(length).unwrap();
        cursor += 8;
        assert!(length <= data.len() - cursor);
        let source = &data[cursor..cursor + length];
        cursor += length;
        assert!(source.len() >= 16);
        let word = |at: usize| u64::from_le_bytes(source[at..at + 8].try_into().unwrap());
        assert_eq!(word(0), 1);
        let count = usize::try_from(word(8)).unwrap();
        assert!(count <= 448);
        assert_eq!(source.len(), 16 + count * 16);
        let mut nodes = Vec::with_capacity(count);
        for index in 0..count {
            let activation = word(16 + index * 16);
            let confidence = word(24 + index * 16);
            assert!((1..=(1_u64 << 32)).contains(&activation));
            let activation = FixedQ32::from_raw(i64::try_from(activation).unwrap());
            let confidence = ProbabilityQ32::from_raw(confidence).unwrap();
            nodes.push(ActiveEngramNodeV1 { activation, confidence });
        }
        let result = active_confidence(&nodes).expect("valid original arithmetic");
        for value in [24_u64, 1, 0, result.raw()] {
            output.write_all(&value.to_le_bytes()).unwrap();
        }
    }
    assert_eq!(cursor, data.len());
}
'''


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked_fixture(authority):
    path = ROOT / authority["fixture"]
    require(path.is_file() and not path.is_symlink(), "original fixture must be regular")
    raw = path.read_bytes()
    require(len(raw) == authority["bytes"]
            and hashlib.sha256(raw).hexdigest() == authority["sha256"]
            and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            == authority["git_blob"], "frozen original bytes changed")
    return path, raw


def retained_command(command, work, label, report, *, cwd=None, input_data=None, timeout=120):
    """Keep every original command output, including a timed-out oracle command."""
    started = time.monotonic()
    observation = {"argv": command, "cwd": str(cwd) if cwd else None,
                   "timeout_seconds": timeout, "automatic_retries": 0}
    stdout = stderr = b""
    try:
        result = subprocess.run(command, cwd=cwd, input=input_data,
                                capture_output=True, timeout=timeout)
        stdout, stderr = result.stdout, result.stderr
        observation["returncode"] = result.returncode
        require(result.returncode == 0, label + " failed")
        return stdout
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        observation["timed_out"] = True
        observation["error"] = f"{type(error).__name__}: {error}"
        raise
    except BaseException as error:
        observation["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        for stream, raw in (("stdout", stdout), ("stderr", stderr)):
            path = work / (label + "." + stream)
            with path.open("xb") as output:
                output.write(raw)
            observation[stream] = {"path": str(path), "bytes": len(raw),
                                   "sha256": hashlib.sha256(raw).hexdigest()}
        observation["wall_seconds"] = time.monotonic() - started
        report.setdefault("oracle_commands", []).append(observation)


def build_original(work, report):
    work.mkdir(parents=True, exist_ok=False)
    fixture, raw = checked_fixture(AUTHORITY)
    types_fixture, types_raw = checked_fixture(AUTHORITY["fixed_types"])
    prefix = b"fn active_confidence("
    require(raw.count(prefix) == 1, "original arithmetic function is ambiguous")
    start = raw.index(prefix)
    stop = raw.index(b"\n}\n", start) + 3
    function = raw[start:stop]
    require(len(function) == AUTHORITY["function_bytes"]
            and hashlib.sha256(function).hexdigest() == AUTHORITY["function_sha256"],
            "original arithmetic function changed")
    source = work / "original.rs"
    with source.open("x") as output:
        output.write(HARNESS.replace("ORIGINAL_FUNCTION", function.decode("utf-8")))
    types_path = work / "fixed.rs"
    with types_path.open("xb") as output:
        output.write(types_raw)
    requested = os.environ.get("HIA_ORACLE_RUSTC", "rustc")
    selected = Path(shutil.which(requested) or requested).absolute()
    sysroot = retained_command([str(selected), "--print", "sysroot"], work,
                               "rustc-sysroot", report, cwd=ROOT / "codex-rs", timeout=30)
    compiler = (Path(sysroot.decode().strip()) / "bin/rustc").resolve(strict=True)
    version = retained_command([str(compiler), "-Vv"], work,
                               "rustc-version", report, timeout=30).decode()
    toolchain_path = ROOT / "codex-rs/rust-toolchain.toml"
    channel = tomllib.loads(toolchain_path.read_text())["toolchain"]["channel"]
    require("release: " + channel + "\n" in version,
            "original oracle compiler differs from the repository pin")
    binary = work / "original"
    command = [str(compiler), "--edition=2024", "-C", "opt-level=2",
               str(source), "-o", str(binary)]
    report["original"] = {
        "source_authority": AUTHORITY,
        "scope": "Exact frozen arithmetic function and original fixed types; the driver projects only the two fields read by that function.",
        "compiler": str(compiler), "compiler_sha256": sha(compiler),
        "compiler_version": version, "harness_sha256": sha(source),
        "compiled_original_execution": False,
    }
    retained_command(command, work, "original-build", report)
    report["original"]["binary_sha256"] = sha(binary)
    paths = (fixture, types_fixture, Path(__file__).resolve(), source,
             types_path, binary, compiler, toolchain_path)
    return binary, {str(path): sha(path) for path in paths}


def original_replies(binary, corpus, work, report):
    payload = b"".join(len(raw).to_bytes(8, "little") + raw for _, raw in corpus)
    input_path = work / "original-input.bin"
    with input_path.open("xb") as output:
        output.write(payload)
    raw = retained_command([str(binary)], work, "original-run", report, input_data=payload)
    replies, offset = [], 0
    for _ in corpus:
        require(offset + 8 <= len(raw), "original oracle omitted a reply length")
        length = int.from_bytes(raw[offset:offset + 8], "little")
        offset += 8
        require(length == 24 and offset + length <= len(raw),
                "original oracle reply has the wrong extent")
        replies.append(raw[offset:offset + length])
        offset += length
    require(offset == len(raw), "original oracle emitted extra bytes")
    report["original"]["compiled_original_execution"] = True
    report["original"]["cases"] = len(corpus)
    report["original"]["input_sha256"] = sha(input_path)
    report["original"]["output_sha256"] = hashlib.sha256(raw).hexdigest()
    return replies
