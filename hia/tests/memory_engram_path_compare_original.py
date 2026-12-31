"""Frozen original full-i64 path ordering with its original identity and fixed types."""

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
    "revision": "80b17805a24e8eee6c2fe39bb5f0124d28ed4d31",
    "path": "codex-rs/hepta-memory-retrieval/src/engram.rs",
    "bytes": 61521,
    "sha256": "34fb4490447fbb30cbcc9ae8e2a3b56a8ff70991aed40deec36928e11f1c24a8",
    "git_blob": "f180119a0e67861cab4498d3584da7362120ad44",
    "fixture": "hia/tests/fixtures/memory_engram_path_compare/engram.rs.txt",
    "parts": [
        {
            "name": "relation",
            "prefix": "#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]\npub enum SynapseRelationV1 {",
            "bytes": 215,
            "sha256": "3f196b152d00873e4cd52e6c0636eb8fc0e5c0e8fa914b06d54b71a935dd8c4e"
        },
        {
            "name": "path",
            "prefix": "#[derive(Clone, Debug, Eq, PartialEq)]\npub struct EngramActivationPathV1 {",
            "bytes": 214,
            "sha256": "3d0d43d3e0dbf92a9564154f2a3e5f8bf4072c43fc98b553054e154915347aea"
        },
        {
            "name": "absolute",
            "prefix": "fn abs_raw(",
            "bytes": 59,
            "sha256": "70d219ccf3019a27bfd6696acdd4abd130def1c9c19d1b7c286a426078751222"
        },
        {
            "name": "before",
            "prefix": "fn activation_path_before(",
            "bytes": 633,
            "sha256": "9ebeededd6c75dca438e2b5be83b839066c7cc96faa45f984d746e7654b14440"
        }
    ],
    "dependencies": [
        {
            "path": "codex-rs/hepta-types/src/fixed.rs",
            "bytes": 5451,
            "sha256": "f779edacd5aea64356628e9bb23d51ae13b0f163f0e1b211044b3a37a20cb3bc",
            "git_blob": "b5cf0de5e013e4f6d4416609de0f293d7865203e",
            "fixture": "hia/tests/fixtures/memory_engram_path_compare/fixed.rs.txt",
            "name": "fixed.rs"
        },
        {
            "path": "codex-rs/hepta-types/src/identity.rs",
            "bytes": 14230,
            "sha256": "54ff6e702ba06745586ca54b04cf7464e03e6b1b3fe59335daae8d00f9b9a559",
            "git_blob": "1062733e9bcc294f6c04b8224eb604168ea729af",
            "fixture": "hia/tests/fixtures/memory_engram_path_compare/identity.rs.txt",
            "name": "identity.rs"
        },
        {
            "path": "codex-rs/hepta-types/src/bounded.rs",
            "bytes": 3413,
            "sha256": "5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9",
            "git_blob": "5b8afd7be362d5383283d03b785b57b6128fa28d",
            "fixture": "hia/tests/fixtures/memory_engram_path_compare/bounded.rs.txt",
            "name": "bounded.rs"
        }
    ]
}

HARNESS = r'''
#[path = "fixed.rs"]
mod original_fixed;
#[path = "bounded.rs"]
mod original_bounded;
#[path = "identity.rs"]
mod original_identity;
pub use original_bounded::{BoundedText, BoundedValueError};
use original_fixed::FixedQ32;
use original_identity::StableId;
use std::io::{Read, Write};

ORIGINAL_PARTS

fn relation(value: u64) -> SynapseRelationV1 {
    match value {
        0 => SynapseRelationV1::Associative,
        1 => SynapseRelationV1::Temporal,
        2 => SynapseRelationV1::Causal,
        3 => SynapseRelationV1::Procedural,
        4 => SynapseRelationV1::Predictive,
        5 => SynapseRelationV1::Supports,
        6 => SynapseRelationV1::Inhibitory,
        7 => SynapseRelationV1::Contradicts,
        _ => panic!("invalid oracle relation"),
    }
}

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
        assert!(source.len() >= 72);
        let word = |at: usize| u64::from_le_bytes(source[at..at + 8].try_into().unwrap());
        assert_eq!(word(0), 1);
        let lengths = [word(40), word(48), word(56), word(64)];
        assert!(lengths.iter().all(|value| (1..=128).contains(value)));
        let mut position = 72;
        let mut ids = Vec::new();
        for length in lengths {
            let length = usize::try_from(length).unwrap();
            let end = position + length;
            assert!(end <= source.len());
            let text = std::str::from_utf8(&source[position..end]).unwrap();
            ids.push(StableId::new(text).expect("original StableId admission"));
            position = end;
        }
        assert_eq!(position, source.len());
        let left = EngramActivationPathV1 {
            source_node_id: ids[0].clone(),
            target_node_id: ids[1].clone(),
            relation: relation(word(24)),
            contribution: FixedQ32::from_raw(i64::from_le_bytes(source[8..16].try_into().unwrap())),
        };
        let right = EngramActivationPathV1 {
            source_node_id: ids[2].clone(),
            target_node_id: ids[3].clone(),
            relation: relation(word(32)),
            contribution: FixedQ32::from_raw(i64::from_le_bytes(source[16..24].try_into().unwrap())),
        };
        let result = activation_path_before(&left, &right);
        for value in [16_u64, 1, u64::from(result)] {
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
    parts = []
    for item in AUTHORITY["parts"]:
        prefix = item["prefix"].encode()
        require(raw.count(prefix) == 1, "original declaration is ambiguous")
        start = raw.index(prefix)
        stop = raw.index(b"\n}\n", start) + 3
        part = raw[start:stop]
        require(len(part) == item["bytes"]
                and hashlib.sha256(part).hexdigest() == item["sha256"],
                "original declaration changed: " + item["name"])
        parts.append(part.decode("utf-8"))
    source = work / "original.rs"
    with source.open("x") as output:
        output.write(HARNESS.replace("ORIGINAL_PARTS", "\n".join(parts)))
    dependencies = []
    for authority in AUTHORITY["dependencies"]:
        original, content = checked_fixture(authority)
        target = work / authority["name"]
        with target.open("xb") as output:
            output.write(content)
        dependencies.extend((original, target))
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
        "scope": "Exact frozen path comparator, unsigned magnitude, relation enum and path struct; original FixedQ32, StableId and BoundedText implementations admit and compare the complete identities.",
        "compiler": str(compiler), "compiler_sha256": sha(compiler),
        "compiler_version": version, "harness_sha256": sha(source),
        "compiled_original_execution": False,
    }
    retained_command(command, work, "original-build", report)
    report["original"]["binary_sha256"] = sha(binary)
    paths = (fixture, *dependencies, Path(__file__).resolve(), source,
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
