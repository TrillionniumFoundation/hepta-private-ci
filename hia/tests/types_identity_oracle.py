"""Execute the complete immutable identity and bounded-text Rust modules."""
from collections import Counter
import gzip
import hashlib
import itertools
from pathlib import Path
import random
import struct
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[2]
AUTHORITIES = {"identity":{"revision":"610b531379edd499c81a93ba0e5365e55a668bb2","path":"codex-rs/hepta-types/src/identity.rs","blob":"5dd1c69efc956909c17662932ce08daf973c178c","sha256":"b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d","bytes":13353,"fixture":"hia/tests/fixtures/types_identity_identity_original.rs.gz","fixture_sha256":"b56b5a821a8ea134985fab210b6501482471799dba010755a5a6d3454ac2df0b"},"bounded":{"revision":"610b531379edd499c81a93ba0e5365e55a668bb2","path":"codex-rs/hepta-types/src/bounded.rs","blob":"5b8afd7be362d5383283d03b785b57b6128fa28d","sha256":"5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9","bytes":3413,"fixture":"hia/tests/fixtures/types_identity_bounded_original.rs.gz","fixture_sha256":"2d26ca3fc73ec20253fee06077429cc19852c41737eb97189dd2782f0ef69d0c"}}
DRIVER = r'''
#[path = "bounded.rs"]
mod bounded;
pub use bounded::{BoundedText, BoundedValueError};
#[path = "identity.rs"]
mod identity;
use identity::{IdProfileV1, IdentityError};
use std::io::{Read, Write};

fn main() {
    let profiles = [IdProfileV1::Stable, IdProfileV1::Module, IdProfileV1::Namespaced,
        IdProfileV1::Execution, IdProfileV1::Schema, IdProfileV1::Normalization,
        IdProfileV1::Receipt, IdProfileV1::Artifact];
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).expect("oracle input");
    let mut output = Vec::new();
    let mut remaining = input.as_slice();
    while !remaining.is_empty() {
        assert!(remaining.len() >= 16);
        let profile = u64::from_le_bytes(remaining[..8].try_into().unwrap());
        let length = u64::from_le_bytes(remaining[8..16].try_into().unwrap()) as usize;
        let raw = std::str::from_utf8(&remaining[16..16 + length]).expect("original str input");
        let status: u64 = match identity::validate_id_profile_raw(raw, profiles[profile as usize]) {
            Ok(()) => 0,
            Err(IdentityError::Bounded(BoundedValueError::Empty)) => 1,
            Err(IdentityError::Bounded(BoundedValueError::TooLarge { actual, maximum })) => {
                assert_eq!(actual, raw.len());
                assert_eq!(maximum, 128);
                2
            }
            Err(IdentityError::Bounded(BoundedValueError::Nul)) => 3,
            Err(IdentityError::InvalidCharacter) => 4,
            Err(IdentityError::NonCanonical) => 5,
            Err(error) => panic!("unexpected original decision: {error}"),
        };
        for word in [1_u64, profile, status, length as u64] {
            output.extend_from_slice(&word.to_le_bytes());
        }
        remaining = &remaining[16 + length..];
    }
    std::io::stdout().write_all(&output).expect("oracle output");
}
'''


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def originals():
    result = {}
    for name, authority in AUTHORITIES.items():
        packed = (ROOT / authority["fixture"]).read_bytes()
        require(sha(packed) == authority["fixture_sha256"], "frozen packed original differs: " + name)
        raw = gzip.decompress(packed)
        blob = sha_git_blob(raw)
        require((len(raw), sha(raw), blob) ==
                (authority["bytes"], authority["sha256"], authority["blob"]),
                "complete immutable original differs: " + name)
        result[name] = raw
    return result


def sha_git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def native_frame(profile, raw):
    return struct.pack("<3Q", 1, profile, len(raw)) + raw[:128]


def corpus():
    rows, seen = [], set()
    prefixes = ("", "", "module:", "execution:", "schema:",
                "normalization:", "receipt:", "artifact:")

    def add(category, profile, value):
        raw = value.encode("utf-8")
        key = profile, raw
        if key not in seen:
            seen.add(key)
            rows.append((category, profile, raw))

    edges = ("", "a", "A", "0", ".", "..", "-", "_", "a..b", ".a", "a.",
             "a_", "_a", "a-b", "a_b", "A:x", "A::x", "a:A", "a:b:c",
             ":a", "a:", ".A:x", "a..b:c", "a:b..c", "schema:a..b",
             "schema:A", "SCHEMA:a", "schema:a:b", "a\0", "\0A:", "é", "中", "🙂")
    for profile, prefix in enumerate(prefixes):
        for value in edges:
            add("priority-and-grammar", profile, value)
            add("profile-local", profile, prefix + value)
        for octet in range(128):
            letter = chr(octet)
            for value in (letter + "a", "a" + letter + "b", "a" + letter):
                add("ascii-position", profile, prefix + value)
        alphabet = ("a", "0", "A", ".", "_", "-", ":", "\0", "é", " ")
        for size in (1, 2, 3):
            for letters in itertools.product(alphabet, repeat=size):
                add("local-combinations", profile, prefix + "".join(letters))
        for length in (0, 1, 2, 63, 64, 65, 126, 127, 128, 129, 130, 255, 256, 65536):
            for value in ("a" * length, prefix + "a" * length, "é" * length):
                add("length-and-utf8", profile, value)
            if length:
                add("bound-before-nul", profile, "a" * (length - 1) + "\0")
                add("bound-before-nul", profile, "\0" + "a" * (length - 1))
        for namespace in ("a", "a.b", "A", ".a", "a.", "a..b", "a_", "_a", "é"):
            for local in ("x", "x:y", "X", "x..y", "", "\0"):
                add("namespace-order", profile, namespace + ":" + local)
    rng = random.Random(0x4944454E54495459)
    alphabet = "ab09AZ.-_: \0é中"
    for profile, prefix in enumerate(prefixes):
        for index in range(2048):
            size = rng.randrange(0, 140)
            if index % 3:
                local = "".join(rng.choice(alphabet) for _ in range(size))
            else:
                local = "a" + "".join(rng.choice("abc012.-_") for _ in range(size)) + "z"
            add("deterministic-random", profile, prefix + local)
    return rows


def execute_original(rows, work, report):
    work.mkdir(exist_ok=False)
    raw_sources = originals()
    for name, raw in raw_sources.items():
        (work / (name + ".rs")).write_bytes(raw)
    driver = work / "oracle.rs"
    driver.write_text(DRIVER)
    rustc = Path(subprocess.check_output(["rustup", "which", "rustc"],
                 cwd=ROOT / "codex-rs", text=True).strip()).resolve(strict=True)
    version = subprocess.check_output([str(rustc), "-Vv"], text=True)
    channel = tomllib.loads((ROOT / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"]
    require("release: " + channel + "\n" in version, "oracle rustc differs from workspace")
    binary = work / "oracle"
    command = [str(rustc), "--edition=2024", "--crate-name", "original_identity_oracle",
               str(driver), "-o", str(binary)]
    compiled = subprocess.run(command, capture_output=True)
    (work / "compile.stdout").write_bytes(compiled.stdout)
    (work / "compile.stderr").write_bytes(compiled.stderr)
    require(compiled.returncode == 0, "frozen complete Rust owner failed to compile")
    request = b"".join(struct.pack("<2Q", profile, len(raw)) + raw for _, profile, raw in rows)
    executed = subprocess.run([str(binary)], input=request, capture_output=True)
    (work / "execution.stderr").write_bytes(executed.stderr)
    require(executed.returncode == 0, "frozen original executable failed")
    wanted = executed.stdout
    require(len(rows) > 0 and len(wanted) == len(rows) * 32, "oracle omitted decision records")
    counts = Counter()
    for index, (_, profile, raw) in enumerate(rows):
        words = struct.unpack_from("<4Q", wanted, index * 32)
        require(words[0] == 1 and words[1] == profile and words[3] == len(raw),
                "original oracle response lost input binding")
        counts[f"{profile}:{words[2]}"] += 1
    for profile in range(8):
        for status in (0, 1, 2, 3):
            require(counts[f"{profile}:{status}"] > 0, "missing common profile decision coverage")
    report["oracle"] = {"source_authorities": AUTHORITIES, "compiled_original_execution": True,
                        "rustc": str(rustc), "rustc_sha256": sha(rustc.read_bytes()),
                        "version": version, "driver_sha256": sha(DRIVER.encode()),
                        "binary_sha256": sha(binary.read_bytes()), "cases": len(rows),
                        "input_sha256": sha(request), "output_sha256": sha(wanted),
                        "profile_status_counts": dict(sorted(counts.items()))}
    return wanted
