"""Execute complete frozen V1, V2 and stream owners with their primitive source closure."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = "6c1b1596dc18b1fb00cf83340175d91fdbf20eb8"
SOURCES = (
    ("envelope_v2.rs", "wire_frame_original.rs.gz", "codex-rs/hepta-wire/src/envelope_v2.rs",
     "e46dd7deff3367506e9e6ff8c1ec021fbc3eb12a2cc5a97748abc4283011cabb"),
    ("envelope.rs", "wire_frame_v1_original.rs.gz", "codex-rs/hepta-wire/src/envelope.rs",
     "3242f512996a04c453c2574b660f865049f05f07a0a183a7d6db50266f5743b5"),
    ("identity.rs", "wire_frame_identity_original.rs.gz", "codex-rs/hepta-types/src/identity.rs",
     "b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d"),
    ("digest.rs", "wire_frame_digest_original.rs.gz", "codex-rs/hepta-types/src/digest.rs",
     "76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1"),
    ("bounded.rs", "wire_frame_bounded_original.rs.gz", "codex-rs/hepta-types/src/bounded.rs",
     "5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9"),
)
STREAM_REVISION = "a2ac71983989b513103cbc077178ae31f969a179"
STREAM_SOURCES = (
    ("stream.rs", "wire_stream_original.rs.gz", "codex-rs/hepta-wire/src/stream.rs",
     "d02c4ffec3e9d6e2be1322c5f8f5726d3305275130f2deb93bc947391c1b5984"),
    ("frame.rs", "wire_stream_frame_original.rs.gz", "codex-rs/hepta-wire/src/frame.rs",
     "52c0bc229f1c275c877e47843717a66a8da9f9e65a701586a3de9ce25a598695"),
    ("version.rs", "wire_stream_version_original.rs.gz", "codex-rs/hepta-wire/src/version.rs",
     "23ea53610e9343c1ed9914cff83f38bb68f0740fc62357bf8e23a6c0d94670c4"),
)
STREAM_OBSERVER = r"""
pub fn observe_header(prefix: Vec<u8>, _declared: u64) -> [u64; 10] {
    let (tag, value, frame_length) = match inspect_header(&prefix) {
        Ok(header) => (0, 0, header.frame_length as u64),
        Err(StreamDecodeError::TruncatedHeader) => (1, 0, 0),
        Err(StreamDecodeError::Magic) => (2, 0, 0),
        Err(StreamDecodeError::Version(version)) => (3, u64::from(version), 0),
        Err(StreamDecodeError::IdentityLength) => (4, 0, 0),
        Err(StreamDecodeError::Generation) => (5, 0, 0),
        Err(StreamDecodeError::PayloadLength) => (6, 0, 0),
        Err(StreamDecodeError::LengthOverflow) => (7, 0, 0),
        Err(error @ (StreamDecodeError::InvalidBufferFrameLimit(_)
            | StreamDecodeError::BufferLimit { .. }
            | StreamDecodeError::Frame(_))) => panic!("unexpected original header outcome: {error}"),
    };
    let mut words = [1, tag, value, 0, 0, 0, 0, 0, tag, 0];
    if tag == 0 {
        words[2] = WIRE_HEADER_BYTES as u64 + u64::from(read_u16(&prefix, 6).unwrap());
        words[3] = words[2] + u64::from(read_u16(&prefix, 8).unwrap());
        words[4] = frame_length;
        words[5] = read_u64(&prefix, 10).unwrap();
    }
    words
}
"""

TYPES = """mod bounded;
mod identity;
mod digest;
pub use bounded::{BoundedText, BoundedValueError};
pub use identity::{Generation, StableId};
pub use digest::Digest32;
"""
OBSERVER = r"""
pub fn observe(prefix: Vec<u8>, declared: u64) -> [u64; 10] {
    // Larger lengths have the same original error order and can never pass.
    let projection_limit = HEADER_FIXED_BYTES + 2 * MAX_ID_BYTES + MAX_WIRE_PAYLOAD_BYTES + 1;
    let length = declared.min(projection_limit as u64) as usize;
    let mut encoded = prefix;
    encoded.resize(length, b'x');
    let (tag, value, full_outcome) = match WireEnvelopeV2::decode(&encoded) {
        Ok(_) => (0, 0, 0),
        Err(WireV2Error::Truncated) => (1, 0, 1),
        Err(WireV2Error::Magic) => (2, 0, 2),
        Err(WireV2Error::Version(value)) => (3, u64::from(value), 3),
        Err(WireV2Error::IdentityLength) => (4, 0, 4),
        Err(WireV2Error::Generation) => (5, 0, 5),
        Err(WireV2Error::PayloadLength) => (6, 0, 6),
        Err(WireV2Error::LengthMismatch) => (7, 0, 7),
        Err(WireV2Error::IdentityEncoding) => (0, 0, 8),
        Err(WireV2Error::DigestMismatch { .. }) => (0, 0, 9),
    };
    let mut words = [1, tag, value, 0, 0, 0, 0, 0, full_outcome,
                     u64::from(declared > projection_limit as u64)];
    if tag == 0 {
        words[2] = HEADER_FIXED_BYTES as u64 + u64::from(read_u16(&encoded, 6).unwrap());
        words[3] = words[2] + u64::from(read_u16(&encoded, 8).unwrap());
        words[4] = words[3] + u64::from(read_u32(&encoded, 50).unwrap());
        words[5] = read_u64(&encoded, 10).unwrap();
    }
    words
}
"""
DRIVER = r"""
mod envelope;
mod envelope_v2;
mod frame;
mod stream;
mod version;
pub use envelope::{MAX_WIRE_PAYLOAD_BYTES, WireEnvelope, WireError};
pub use envelope_v2::{WireEnvelopeV2, WireV2Error};
pub use frame::{decode_frame, DecodeFrameError, DecodedEnvelope};
pub use version::WireVersion;
use std::io::BufRead;
use std::io::Write;

fn main() {
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for line in std::io::stdin().lock().lines() {
        let line = line.expect("input line");
        let (length, hex) = line.split_once(' ').expect("length and prefix");
        let (profile, length) = length.split_once(':').map_or((1, length), |(profile, length)| {
            (profile.parse::<u64>().expect("request profile"), length)
        });
        let declared = length.parse::<u64>().expect("encoded length");
        assert_eq!(hex.len() % 2, 0);
        let prefix = hex.as_bytes().chunks_exact(2)
            .map(|word| u8::from_str_radix(std::str::from_utf8(word).unwrap(), 16).unwrap())
            .collect();
        let words = match profile {
            1 => envelope_v2::observe(prefix, declared),
            2 => envelope::observe(prefix, declared),
            3 => stream::observe_header(prefix, declared),
            _ => panic!("unsupported request profile"),
        };
        for (index, word) in words.iter().enumerate() {
            if index != 0 { write!(output, " ").unwrap(); }
            write!(output, "{word}").unwrap();
        }
        writeln!(output).unwrap();
    }
}
"""


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frozen_sources(contract):
    authority = [contract["source_authority"], *contract["original_dependencies"]]
    require(len(authority) == len(SOURCES), "original source closure differs")
    result, inputs = {}, {}
    for row, (name, fixture, owner, expected) in zip(authority, SOURCES):
        path = ROOT / "hia/tests/fixtures" / fixture
        raw = gzip.decompress(path.read_bytes())
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(digest(raw) == expected, f"frozen original changed: {owner}")
        require(row == dict(revision=REVISION, path=owner, blob=blob, sha256=expected,
                            bytes=len(raw), fixture=str(path.relative_to(ROOT))),
                f"original authority changed: {owner}")
        result[name] = raw
        inputs[str(path)] = digest(path.read_bytes())
    extra = contract["stream_source_authorities"]
    require(len(extra) == len(STREAM_SOURCES), "complete frozen stream closure differs")
    for row, (name, fixture, owner, expected) in zip(extra, STREAM_SOURCES):
        path = ROOT / "hia/tests/fixtures" / fixture
        raw = gzip.decompress(path.read_bytes())
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(digest(raw) == expected, f"frozen stream original changed: {owner}")
        require(row == dict(revision=STREAM_REVISION, path=owner, blob=blob, sha256=expected,
                            bytes=len(raw), fixture=str(path.relative_to(ROOT))),
                f"stream source authority changed: {owner}")
        result[name] = raw
        inputs[str(path)] = digest(path.read_bytes())
    return result, inputs


def build_original(sources, work, report):
    for name, raw in sources.items():
        (work / name).write_bytes(raw)
    with (work / "envelope_v2.rs").open("ab") as stream:
        stream.write(OBSERVER.encode())
    with (work / "envelope.rs").open("ab") as stream:
        stream.write(OBSERVER.replace("WireEnvelopeV2", "WireEnvelope")
                     .replace("WireV2Error", "WireError").encode())
    with (work / "stream.rs").open("ab") as stream:
        stream.write(STREAM_OBSERVER.encode())
    (work / "types.rs").write_text(TYPES)
    (work / "main.rs").write_text(DRIVER)
    rustc = os.environ.get("RUSTC") or shutil.which("rustc")
    cargo = shutil.which("cargo")
    require(rustc and cargo, "rustc and cargo are required for the frozen original")
    command = [cargo, "build", "--locked", "-p", "sha2@0.10.9", "--message-format=json",
               "--target-dir", str(work / "dependencies")]
    result = subprocess.run(command, cwd=ROOT / "codex-rs", capture_output=True, timeout=600)
    (work / "cargo.stdout").write_bytes(result.stdout)
    (work / "cargo.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "locked SHA-256 dependency build failed")
    artifacts = []
    for line in result.stdout.splitlines():
        row = json.loads(line)
        if row.get("reason") == "compiler-artifact" and row["target"]["name"] == "sha2":
            artifacts.extend(Path(path) for path in row["filenames"] if path.endswith(".rlib"))
    require(len(artifacts) == 1, "expected exactly one locked SHA-256 library")
    sha2 = artifacts[0]
    dependency_dir = sha2.parent if sha2.parent.name == "deps" else sha2.parent / "deps"
    require(dependency_dir.is_dir(), "locked SHA-256 dependency directory missing")
    types = work / "libcodex_hepta_types.rlib"
    binary = work / "original"
    commands = [
        [rustc, "--edition=2021", "-Awarnings", "--crate-name", "codex_hepta_types",
         "--crate-type=rlib", str(work / "types.rs"), "--extern", f"sha2={sha2}",
         "-L", f"dependency={dependency_dir}", "-o", str(types)],
        [rustc, "--edition=2021", "-Awarnings", str(work / "main.rs"),
         "--extern", f"codex_hepta_types={types}", "-L", f"dependency={dependency_dir}",
         "-o", str(binary)],
    ]
    for index, command in enumerate(commands):
        result = subprocess.run(command, cwd=ROOT / "codex-rs", capture_output=True, timeout=180)
        (work / f"rustc-{index}.stdout").write_bytes(result.stdout)
        (work / f"rustc-{index}.stderr").write_bytes(result.stderr)
        require(result.returncode == 0, f"frozen Rust build failed: {result.stderr.decode()}")
    report["oracle_compilation"] = dict(
        sources={name: digest(raw) for name, raw in sources.items()},
        workspace_lock_sha256=digest((ROOT / "codex-rs/Cargo.lock").read_bytes()),
        sha2_library_sha256=digest(sha2.read_bytes()),
        compiled_types_sha256=digest(types.read_bytes()),
        binary_sha256=digest(binary.read_bytes()), commands=commands)
    return binary


def evaluate(binary, requests, work, report):
    unique = dict.fromkeys(requests)
    require(unique, "no canonical requests in the differential corpus")
    lines = [f"{struct.unpack('<Q', raw[:8])[0]}:{struct.unpack('<Q', raw[8:16])[0]} "
             f"{raw[16:].hex()}" for raw in unique]
    result = subprocess.run([str(binary)], input=("\n".join(lines) + "\n").encode(),
                            capture_output=True, timeout=180)
    (work / "oracle.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "complete frozen V1, V2 and stream execution failed")
    replies = result.stdout.splitlines()
    require(len(replies) == len(unique), "frozen oracle returned incomplete results")
    outputs, outcomes, projected = {}, {}, 0
    for raw, line in zip(unique, replies):
        words = tuple(map(int, line.split()))
        require(len(words) == 10 and words[0] == 1, "invalid frozen oracle reply")
        outputs[raw] = struct.pack("<8Q", *words[:8])
        key = str(words[8])
        outcomes[key] = outcomes.get(key, 0) + 1
        projected += words[9]
    report["original_execution"] = dict(
        cases=len(outputs), complete_decode_outcomes=outcomes, projected_lengths=projected,
        projection="Only lengths larger than every possible admitted frame are reduced to "
                   "maximum-frame-plus-one; the original error order is unchanged.",
        later_checks="IdentityEncoding (8) and DigestMismatch (9) prove header admission "
                     "succeeded; they remain separate Rust checks in the consumer.")
    return outputs
