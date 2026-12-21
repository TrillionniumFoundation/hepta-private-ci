"""Frozen original resource budget prefix; no digest or full-validator substitute."""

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
    "revision": "9139986e187d767b541c1bd58835a32dd6950afe",
    "path": "codex-rs/hepta-memory-retrieval/src/engram.rs",
    "bytes": 61521,
    "sha256": "34fb4490447fbb30cbcc9ae8e2a3b56a8ff70991aed40deec36928e11f1c24a8",
    "git_blob": "f180119a0e67861cab4498d3584da7362120ad44",
    "fixture": "hia/tests/fixtures/memory_engram_resource_budget/engram.rs.txt",
    "prefix": {
        "bytes": 1337,
        "sha256": "93d1ffc24634a713649aeff914de61c7ba2a8bfa5663e2cbc09815c523750d2e",
        "impl_start": "impl EngramResourceReceiptV1 {",
        "start": "        if self.settling_steps == 0",
        "end": "        if self.receipt_digest != self.compute_digest() {"
    },
    "typed_fields": {
        "start": "pub struct EngramResourceReceiptV1 {",
        "end": "    pub receipt_digest:",
        "bytes": 186,
        "sha256": "05f2c5dc748ab5e7a4c008af53405b8879701b89d4eda103584ed218c23ea9fc"
    },
    "constants": [
        {
            "name": "MAX_ENGRAM_NODES",
            "bytes": 42,
            "sha256": "59771d591f0b2560553cf830063aedf6a9e86f1dc147cb6ca1116a7896f17332"
        },
        {
            "name": "MAX_ENGRAM_SYNAPSES",
            "bytes": 47,
            "sha256": "6e7e1cd1a68ba1576ebf19edafe7304efc7b0741dc40ef13d5310ee150155ceb"
        },
        {
            "name": "MAX_ENGRAM_SETTLING_STEPS",
            "bytes": 45,
            "sha256": "5426e7e264ebd3b2f59ab40b958a03fe63d789cc2ca62af5f6a59909fae5b3c6"
        },
        {
            "name": "MAX_ACTIVE_PER_POPULATION",
            "bytes": 49,
            "sha256": "6a1b5f4aa3096e237073ecb225b83e5cf9391fef2e6632253aae5e48005a0495"
        },
        {
            "name": "MAX_ACTIVE_NODES",
            "bytes": 67,
            "sha256": "3f83fbbc593ebfb2881fc2662ab9fc8102d0fbff751e1ddc6908a35e55bcae2c"
        }
    ],
    "generation_bound": {
        "revision": "9139986e187d767b541c1bd58835a32dd6950afe",
        "path": "codex-rs/hepta-memory-retrieval/src/generation_bound.rs",
        "bytes": 47860,
        "sha256": "a30bccf78b6cbddc5bfc5fcf402e106152f936332e5aeeb4e734a78393346408",
        "git_blob": "043c0f9f51c11d004bad0da3c0d84e3ef0f40aa3",
        "fixture": "hia/tests/fixtures/memory_engram_resource_budget/generation_bound.rs.txt",
        "constant": "MAX_GENERATION_BOUND_CANDIDATES",
        "constant_bytes": 56,
        "constant_sha256": "89436b12cac22b38d8f1f89e306616f4c5c0d6b9e56ba975291ebf900a8da312"
    },
    "error_variants": [
        "Arithmetic",
        "SettlingStepLimitExceeded",
        "PolicyBoundExceeded",
        "NodeLimitExceeded",
        "ActiveNodeLimitExceeded",
        "SynapseLimitExceeded"
    ]
}

HARNESS = r'''
use std::io::{Read, Write};

ORIGINAL_CONSTANTS

// This enum names only the possible original budget-prefix outcomes.
// It is not a replacement for the complete production error type.
#[derive(Debug)]
enum EngramErrorV1 {
    Arithmetic,
    SettlingStepLimitExceeded,
    PolicyBoundExceeded,
    NodeLimitExceeded,
    ActiveNodeLimitExceeded,
    SynapseLimitExceeded,
}

ORIGINAL_FIELDS

impl BudgetValues {
    fn original_prefix(&self) -> Result<(), EngramErrorV1> {
ORIGINAL_PREFIX        Ok(())
    }
}

fn main() {
    let mut data = Vec::new();
    std::io::stdin().read_to_end(&mut data).unwrap();
    let mut offset = 0;
    let mut output = std::io::stdout().lock();
    while offset < data.len() {
        assert!(offset + 8 <= data.len());
        let length = u64::from_le_bytes(data[offset..offset + 8].try_into().unwrap());
        offset += 8;
        assert_eq!(length, 48);
        assert!(offset + 48 <= data.len());
        let source = &data[offset..offset + 48];
        offset += 48;
        let word = |at: usize| u64::from_le_bytes(source[at..at + 8].try_into().unwrap());
        assert_eq!(word(0), 1);
        let value = BudgetValues {
            candidate_records: u32::try_from(word(8)).unwrap(),
            expanded_nodes: u32::try_from(word(16)).unwrap(),
            traversed_synapses: u32::try_from(word(24)).unwrap(),
            active_nodes: u32::try_from(word(32)).unwrap(),
            settling_steps: u8::try_from(word(40)).unwrap(),
        };
        let tag = match value.original_prefix() {
            Ok(()) => 0_u64,
            Err(EngramErrorV1::SettlingStepLimitExceeded) => 1,
            Err(EngramErrorV1::PolicyBoundExceeded) => 2,
            Err(EngramErrorV1::NodeLimitExceeded) => 3,
            Err(EngramErrorV1::ActiveNodeLimitExceeded) => 4,
            Err(EngramErrorV1::SynapseLimitExceeded) => 5,
            // This original error is unreachable on the admitted native target.
            // An unexpected original result is preserved, not coerced to success.
            Err(EngramErrorV1::Arithmetic) => 6,
        };
        for word in [16_u64, 1, tag] {
            output.write_all(&word.to_le_bytes()).unwrap();
        }
    }
    assert_eq!(offset, data.len());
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
    descriptor = AUTHORITY["prefix"]
    implementation = descriptor["impl_start"].encode()
    require(raw.count(implementation) == 1, "original resource implementation is ambiguous")
    start = raw.index(descriptor["start"].encode(), raw.index(implementation))
    stop = raw.index(descriptor["end"].encode(), start)
    prefix = raw[start:stop]
    require(len(prefix) == descriptor["bytes"]
            and hashlib.sha256(prefix).hexdigest() == descriptor["sha256"],
            "original budget prefix changed")
    descriptor = AUTHORITY["typed_fields"]
    start = raw.index(descriptor["start"].encode())
    stop = raw.index(descriptor["end"].encode(), start)
    fields = raw[start:stop]
    require(raw.count(descriptor["start"].encode()) == 1
            and len(fields) == descriptor["bytes"]
            and hashlib.sha256(fields).hexdigest() == descriptor["sha256"],
            "original primitive resource fields changed")
    constants = []
    for item in AUTHORITY["constants"]:
        marker = b"pub const " + item["name"].encode() + b":"
        lines = [line for line in raw.splitlines(keepends=True) if line.startswith(marker)]
        require(len(lines) == 1, "original budget constant is ambiguous")
        line = lines[0]
        require(len(line) == item["bytes"]
                and hashlib.sha256(line).hexdigest() == item["sha256"],
                "original budget constant changed: " + item["name"])
        constants.append(line.decode("utf-8"))
    start = raw.index(b"pub enum EngramErrorV1 {")
    stop = raw.index(b"\n}\n", start) + 3
    errors = raw[start:stop]
    for name in AUTHORITY["error_variants"]:
        require(errors.count(("    " + name + ",\n").encode()) == 1,
                "original prefix error variant changed: " + name)
    generation_authority = AUTHORITY["generation_bound"]
    generation_fixture, generation = checked_fixture(generation_authority)
    marker = b"pub const " + generation_authority["constant"].encode() + b":"
    lines = [line for line in generation.splitlines(keepends=True) if line.startswith(marker)]
    require(len(lines) == 1, "original candidate constant is ambiguous")
    line = lines[0]
    require(len(line) == generation_authority["constant_bytes"]
            and hashlib.sha256(line).hexdigest()
            == generation_authority["constant_sha256"],
            "original candidate constant changed")
    constants.append(line.decode("utf-8"))
    fields = fields.decode("utf-8").replace(
        "pub struct EngramResourceReceiptV1 {", "struct BudgetValues {", 1) + "}\n"
    source_text = HARNESS.replace("ORIGINAL_CONSTANTS", "".join(constants))
    source_text = source_text.replace("ORIGINAL_FIELDS", fields)
    source_text = source_text.replace("ORIGINAL_PREFIX", prefix.decode("utf-8"))
    require(prefix.decode("utf-8") in source_text and "Digest32" not in source_text,
            "oracle must execute the exact prefix without a substitute digest")
    source = work / "original-budget-prefix.rs"
    with source.open("x") as output:
        output.write(source_text)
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
    binary = work / "original-budget-prefix"
    command = [str(compiler), "--edition=2024", "-C", "opt-level=2",
               str(source), "-o", str(binary)]
    report["original"] = {
        "source_authority": AUTHORITY,
        "scope": "Exact frozen budget prefix and six original constants, using the five original primitive fields in an explicitly limited transport scaffold.",
        "complete_resource_validator_executed": False,
        "digest_type_or_function_mocked": False,
        "compiler": str(compiler), "compiler_sha256": sha(compiler),
        "compiler_version": version, "harness_sha256": sha(source),
        "original_prefix_bytes": len(prefix),
        "original_prefix_sha256": hashlib.sha256(prefix).hexdigest(),
        "compiled_original_execution": False,
    }
    retained_command(command, work, "original-build", report)
    report["original"]["binary_sha256"] = sha(binary)
    paths = (fixture, generation_fixture, Path(__file__).resolve(), source,
             binary, compiler, toolchain_path)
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
        require(length == 16 and offset + length <= len(raw),
                "original oracle reply has the wrong extent")
        replies.append(raw[offset:offset + length])
        offset += length
    require(offset == len(raw), "original oracle emitted extra bytes")
    report["original"]["compiled_original_execution"] = True
    report["original"]["cases"] = len(corpus)
    report["original"]["input_sha256"] = sha(input_path)
    report["original"]["output_sha256"] = hashlib.sha256(raw).hexdigest()
    return replies
