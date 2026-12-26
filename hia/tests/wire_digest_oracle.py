"""Execute the frozen V2 owner and its original locked SHA-256 dependency."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[2]
AUTHORITIES = {"bounded.rs":{"blob":"5b8afd7be362d5383283d03b785b57b6128fa28d","bytes":3413,"fixture":"hia/tests/fixtures/wire_frame_bounded_original.rs.gz","fixture_sha256":"2d26ca3fc73ec20253fee06077429cc19852c41737eb97189dd2782f0ef69d0c","path":"codex-rs/hepta-types/src/bounded.rs","revision":"610b531379edd499c81a93ba0e5365e55a668bb2","sha256":"5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9"},"digest.rs":{"blob":"c85e530f710878c4e0bcaaf58b3e0908a19e5b06","bytes":4681,"fixture":"hia/tests/fixtures/wire_frame_digest_original.rs.gz","fixture_sha256":"182d7ab6a4634d53bb21acc578db77817bb63eb02438e22906b6777a80134130","path":"codex-rs/hepta-types/src/digest.rs","revision":"610b531379edd499c81a93ba0e5365e55a668bb2","sha256":"76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1"},"envelope.rs":{"blob":"00e767ccc12e1703296f8f73ef1f53da6996922a","bytes":7725,"fixture":"hia/tests/fixtures/wire_frame_v1_original.rs.gz","fixture_sha256":"7889333f2f7d11259f141f08caca116e51c1e99d76b538f5542b7cccc49fa390","path":"codex-rs/hepta-wire/src/envelope.rs","revision":"610b531379edd499c81a93ba0e5365e55a668bb2","sha256":"3242f512996a04c453c2574b660f865049f05f07a0a183a7d6db50266f5743b5"},"envelope_v2.rs":{"blob":"5a48c431a566cb29d8024e5cfedcddec958a833b","bytes":9775,"fixture":"hia/tests/fixtures/wire_digest_original.rs.gz","fixture_sha256":"a2fdd0f706a3da6e3180498a3bf8db23110c7d70bbc3d3c3166e4dafc60d79a5","path":"codex-rs/hepta-wire/src/envelope_v2.rs","revision":"610b531379edd499c81a93ba0e5365e55a668bb2","sha256":"ee9c59a585e7b4d35646af7a2279b145101f3d1860c0499e10331bb9375daef8"},"identity.rs":{"blob":"5dd1c69efc956909c17662932ce08daf973c178c","bytes":13353,"fixture":"hia/tests/fixtures/wire_frame_identity_original.rs.gz","fixture_sha256":"b56b5a821a8ea134985fab210b6501482471799dba010755a5a6d3454ac2df0b","path":"codex-rs/hepta-types/src/identity.rs","revision":"610b531379edd499c81a93ba0e5365e55a668bb2","sha256":"b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d"}}
SHA2_PACKAGE = {"checksum":"a7507d819769d01a365ab707794a4084392c824f54a7a6a7862f8c3d0892b283","name":"sha2","source":"registry+https://github.com/rust-lang/crates.io-index","version":"0.10.9"}
TYPES = """mod bounded;
mod identity;
mod digest;
pub use bounded::{BoundedText, BoundedValueError};
pub use identity::{Generation, StableId};
pub use digest::Digest32;
"""
DRIVER = r'''
mod envelope;
mod envelope_v2;
pub use envelope::MAX_WIRE_PAYLOAD_BYTES;
use codex_hepta_types::{Generation, StableId};
use envelope_v2::WireEnvelopeV2;
use std::io::{Read, Write};

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).expect("oracle input");
    let mut remaining = input.as_slice();
    let mut output = Vec::new();
    while !remaining.is_empty() {
        assert!(remaining.len() >= 32);
        let word = |index: usize| u64::from_le_bytes(
            remaining[index * 8..index * 8 + 8].try_into().unwrap());
        let ns = word(0) as usize;
        let np = word(1) as usize;
        let generation = word(2);
        let size = word(3) as usize;
        let schema_end = 32 + ns;
        let producer_end = schema_end + np;
        let end = producer_end + size;
        let schema = StableId::new(std::str::from_utf8(&remaining[32..schema_end]).unwrap()).unwrap();
        let producer = StableId::new(std::str::from_utf8(
            &remaining[schema_end..producer_end]).unwrap()).unwrap();
        let frame = WireEnvelopeV2::new(schema, producer, Generation::new(generation).unwrap(),
                                       remaining[producer_end..end].to_vec()).unwrap();
        for value in [1_u64, size as u64, ns as u64, np as u64, generation] {
            output.extend_from_slice(&value.to_le_bytes());
        }
        output.extend_from_slice(frame.frame_digest().as_array());
        remaining = &remaining[end..];
    }
    std::io::stdout().write_all(&output).expect("oracle output");
}
'''


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def frozen_sources():
    result = {}
    for name, authority in AUTHORITIES.items():
        packed = (ROOT / authority["fixture"]).read_bytes()
        require(sha(packed) == authority["fixture_sha256"], "original packed fixture differs: " + name)
        raw = gzip.decompress(packed)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require((len(raw), sha(raw), blob) ==
                (authority["bytes"], authority["sha256"], authority["blob"]),
                "complete immutable original differs: " + name)
        result[name] = raw
    return result


def run_logged(command, work, label, *, env=None, data=None):
    result = subprocess.run(command, cwd=ROOT / "codex-rs", env=env,
                            input=data, capture_output=True, timeout=600)
    (work / (label + ".stdout")).write_bytes(result.stdout)
    (work / (label + ".stderr")).write_bytes(result.stderr)
    require(result.returncode == 0, "original Rust command failed: " + label)
    return result.stdout


def build_original(work, report):
    work.mkdir(exist_ok=False)
    sources = frozen_sources()
    for name, raw in sources.items():
        (work / name).write_bytes(raw)
    (work / "types.rs").write_text(TYPES)
    (work / "main.rs").write_text(DRIVER)
    lock_path = ROOT / "codex-rs/Cargo.lock"
    packages = [row for row in tomllib.loads(lock_path.read_text())["package"]
                if row["name"] == "sha2" and row["version"] == "0.10.9"]
    require(len(packages) == 1 and
            {key: packages[0].get(key) for key in SHA2_PACKAGE} == SHA2_PACKAGE,
            "original locked SHA-256 package differs")
    rustc = Path(subprocess.check_output(["rustup", "which", "rustc"],
                 cwd=ROOT / "codex-rs", text=True).strip()).resolve(strict=True)
    version = subprocess.check_output([str(rustc), "-Vv"], text=True)
    channel = tomllib.loads((ROOT / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"]
    require("release: " + channel + "\n" in version, "oracle rustc differs from workspace")
    env = dict(os.environ)
    env["RUSTC"] = str(rustc)
    for key in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS",
                "CARGO_ENCODED_RUSTFLAGS", "LD_PRELOAD", "CODEX_HIA_NATIVE_LIB_DIR"):
        env.pop(key, None)
    command = ["cargo", "build", "--locked", "-p", "sha2@0.10.9", "--message-format=json",
               "--target-dir", str(work / "dependencies")]
    output = run_logged(command, work, "cargo", env=env)
    artifacts = []
    for line in output.splitlines():
        row = json.loads(line)
        if row.get("reason") == "compiler-artifact" and row["target"]["name"] == "sha2":
            artifacts.extend(Path(path) for path in row["filenames"] if path.endswith(".rlib"))
    require(len(artifacts) == 1, "expected one locked SHA-256 library")
    sha2 = artifacts[0]
    dependencies = sha2.parent if sha2.parent.name == "deps" else sha2.parent / "deps"
    require(dependencies.is_dir(), "locked SHA-256 dependency directory missing")
    types = work / "libcodex_hepta_types.rlib"
    binary = work / "original"
    commands = [
        [str(rustc), "--edition=2024", "-Awarnings", "--crate-name", "codex_hepta_types",
         "--crate-type=rlib", str(work / "types.rs"), "--extern", f"sha2={sha2}",
         "-L", f"dependency={dependencies}", "-o", str(types)],
        [str(rustc), "--edition=2024", "-Awarnings", str(work / "main.rs"),
         "--extern", f"codex_hepta_types={types}", "-L", f"dependency={dependencies}",
         "-o", str(binary)],
    ]
    for index, command in enumerate(commands):
        run_logged(command, work, f"rustc-{index}", env=env)
    report["oracle_compilation"] = {
        "source_authorities": AUTHORITIES, "sha2_package": SHA2_PACKAGE,
        "workspace_lock_sha256": sha(lock_path.read_bytes()),
        "sha2_library_sha256": sha(sha2.read_bytes()),
        "compiled_types_sha256": sha(types.read_bytes()), "binary_sha256": sha(binary.read_bytes()),
        "rustc": str(rustc), "rustc_sha256": sha(rustc.read_bytes()), "version": version,
        "driver_sha256": sha(DRIVER.encode()), "commands": commands,
    }
    return binary


def evaluate(binary, rows, work, report):
    request = b"".join(struct.pack("<4Q", len(schema), len(producer), generation, len(payload))
                       + schema + producer + payload for schema, producer, generation, payload in rows)
    output = run_logged([str(binary)], work, "execution", data=request)
    require(len(rows) > 0 and len(output) == len(rows) * 72,
            "complete original V2 executable omitted outputs")
    for index, (schema, producer, generation, payload) in enumerate(rows):
        require(struct.unpack_from("<5Q", output, index * 72)
                == (1, len(payload), len(schema), len(producer), generation),
                "original V2 response lost its input binding")
    report["original_execution"] = {
        "cases": len(rows), "input_sha256": sha(request), "output_sha256": sha(output),
        "public_entry": "WireEnvelopeV2::new(...).frame_digest()",
        "sha256_implementation": "original Digest32::of_parts using locked sha2@0.10.9",
    }
    return output
