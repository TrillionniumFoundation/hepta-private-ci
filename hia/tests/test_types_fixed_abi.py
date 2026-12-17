"""Compare the current HIA fixed-point module with the immutable original Rust."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import threading
import tomllib

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = {'revision': '5d2675d280af50bc653fcd5dddec83af27f2c699', 'path': 'codex-rs/hepta-types/src/fixed.rs', 'sha256': '38de891c6a9dd6a2889c0d6a83fd0bcecf6ed17e2b7090739df8d2effe0b2cff', 'bytes': 3717, 'fixture': 'hia/tests/fixtures/types_fixed_original.rs.gz', 'fixture_sha256': '17ba87abc706ee195d4a4f5f3310d44ddc10a2eb5aa011a9da720704a15b8e98'}
ORACLE_SOURCE = '#[path = "original.rs"]\nmod original;\nuse original::{FixedQ32, FixedQ32Error, ProbabilityQ32};\nuse std::io::{Read, Write};\nfn main() {\n    let mut input = Vec::new();\n    std::io::stdin().read_to_end(&mut input).unwrap();\n    assert_eq!(input.len() % 48, 0);\n    let mut output = Vec::new();\n    for frame in input.chunks_exact(48) {\n        let word = |n: usize| u64::from_le_bytes(frame[n*8..n*8+8].try_into().unwrap());\n        let a = FixedQ32::from_raw(word(2) as i64);\n        let b = FixedQ32::from_raw(word(3) as i64);\n        let c = FixedQ32::from_raw(word(4) as i64);\n        let result = match word(1) {\n            0 => a.checked_add(b).map(|x| x.raw() as u64),\n            1 => a.checked_sub(b).map(|x| x.raw() as u64),\n            2 => a.checked_mul_toward_zero(b).map(|x| x.raw() as u64),\n            3 => a.checked_div_toward_zero(b).map(|x| x.raw() as u64),\n            4 => a.clamp(b, c).map(|x| x.raw() as u64),\n            5 => ProbabilityQ32::from_raw(word(2)).map(|x| x.raw()),\n            _ => panic!("unsupported fixture operation"),\n        };\n        let (tag, value) = match result {\n            Ok(value) => (0_u64, value),\n            Err(FixedQ32Error::Overflow) => (1, 0),\n            Err(FixedQ32Error::DivisionByZero) => (2, 0),\n            Err(FixedQ32Error::InvalidRange) => (3, 0),\n            Err(FixedQ32Error::ProbabilityOutOfRange(raw)) => (4, raw),\n        };\n        for value in [1_u64, tag, value] {\n            output.extend_from_slice(&value.to_le_bytes());\n        }\n    }\n    std::io::stdout().write_all(&output).unwrap();\n}\n'
MASK = (1 << 64) - 1
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(op, a, b=0, c=0):
    return struct.pack("<6Q", 1, op, a & MASK, b & MASK, c & MASK, 0)


class Probe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.entry = self.library.codex_hia_types_fixed
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.calls = 0
        self.lock = threading.Lock()

    def check(self, source, expected, returned=24, capacity=None):
        if capacity is None:
            capacity = max(24, len(expected))
        prefix = bytes(range(1, 34))
        suffix = bytes(range(60, 91))
        src = ctypes.create_string_buffer(prefix + source + suffix)
        dst = ctypes.create_string_buffer(prefix + b"\xd6" * capacity + suffix)
        scratch = ctypes.create_string_buffer(prefix + b"\xab" * 37 + suffix)
        source_before, output_before, work_before = src.raw, dst.raw, scratch.raw
        status = self.entry(ctypes.addressof(src) + len(prefix), len(source),
                            ctypes.addressof(dst) + len(prefix), capacity,
                            ctypes.addressof(scratch) + len(prefix), 37)
        require(status == returned, f"native return differs: {status} != {returned}")
        require(src.raw == source_before and scratch.raw == work_before,
                "native changed immutable source or unused workspace")
        wanted = output_before
        if returned == 24:
            wanted = wanted[:len(prefix)] + expected + wanted[len(prefix) + len(expected):]
        require(dst.raw == wanted, "native result or output guard differs: " + source.hex())
        with self.lock:
            self.calls += 1


def cases():
    edge = {0, 1, MASK, 1 << 63, (1 << 63) - 1, (1 << 63) + 1}
    for power in (0, 1, 15, 16, 31, 32, 33, 47, 48, 62, 63):
        for offset in (-1, 0, 1):
            value = (1 << power) + offset
            edge.update((value & MASK, (-value) & MASK))
    edge = sorted(edge)
    result = [frame(op, a, b) for op in range(4) for a, b in itertools.product(edge, repeat=2)]
    rng = random.Random(0x7132)
    for op in range(4):
        result.extend(frame(op, rng.getrandbits(64), rng.getrandbits(64)) for _ in range(4096))
    clamp = [0, 1, MASK, 1 << 32, (-1 << 32) & MASK, 1 << 63, (1 << 63) - 1]
    result.extend(frame(4, a, b, c) for a, b, c in itertools.product(clamp, repeat=3))
    result.extend(frame(4, rng.getrandbits(64), rng.getrandbits(64), rng.getrandbits(64))
                  for _ in range(2048))
    result.extend(frame(5, a) for a in edge)
    result.extend(frame(5, rng.getrandbits(64)) for _ in range(4096))
    return result


def original_owner():
    packed = (ROOT / AUTHORITY["fixture"]).read_bytes()
    require(sha(packed) == AUTHORITY["fixture_sha256"], "original fixture differs")
    original = gzip.decompress(packed)
    require(len(original) == AUTHORITY["bytes"] and sha(original) == AUTHORITY["sha256"],
            "complete original owner differs")
    return original


def exercise(library, report):
    original = original_owner()
    inputs = cases()
    with tempfile.TemporaryDirectory(prefix="hia-fixed-original-") as temporary:
        directory = Path(temporary)
        (directory / "original.rs").write_bytes(original)
        (directory / "oracle.rs").write_text(ORACLE_SOURCE)
        rustc = Path(subprocess.check_output(["rustup", "which", "rustc"],
                     cwd=ROOT / "codex-rs", text=True).strip()).resolve(strict=True)
        version = subprocess.check_output([str(rustc), "-Vv"], text=True)
        channel = tomllib.loads((ROOT / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"]
        require("release: " + channel + "\n" in version, "oracle compiler differs from workspace")
        binary = directory / "oracle"
        subprocess.run([str(rustc), "--edition=2024", "--crate-name", "original_fixed_oracle",
                        str(directory / "oracle.rs"), "-o", str(binary)],
                       check=True, capture_output=True)
        wanted = subprocess.run([str(binary)], input=b"".join(inputs), capture_output=True, check=True).stdout
        require(len(wanted) == len(inputs) * 24, "original oracle omitted output records")
        report["oracle"] = {**AUTHORITY, "compiled_original_execution": True,
                            "rustc": str(rustc), "rustc_sha256": sha(rustc.read_bytes()),
                            "version": version, "driver_sha256": sha(ORACLE_SOURCE.encode()),
                            "binary_sha256": sha(binary.read_bytes()), "cases": len(inputs)}
    probe = Probe(library)
    try:
        for i, raw in enumerate(inputs):
            probe.check(raw, wanted[i*24:i*24+24], capacity=24 + (i % 9))
        valid = frame(2, 1, 1)
        for length in (*range(48), *range(49, 80)):
            malformed = (valid + b"\0" * 80)[:length]
            probe.check(malformed, b"", INVALID)
        for position, values in ((0, (0, 2, MASK)), (8, (7, MASK)), (32, (1, MASK)), (40, (1, MASK))):
            for value in values:
                raw = bytearray(valid)
                struct.pack_into("<Q", raw, position, value)
                for capacity in (0, 1, 23, 24, 31):
                    probe.check(bytes(raw), b"", INVALID, capacity)
        probe.check(frame(5, 0, 1), b"", INVALID)
        for capacity in range(24):
            probe.check(valid, b"", SHORT, capacity)
            probe.check(frame(3, 1, 0), b"", SHORT, capacity)
        pairs = [(inputs[i], wanted[i*24:i*24+24]) for i in range(512)]
        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(lambda pair: probe.check(*pair), pairs))
    finally:
        report["native_calls"] = probe.calls
        report["oracle_cases"] = len(inputs)
    report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    require(not args.report.exists(), "preserve previous evidence; use a new report")
    report = {"schema": "codex.hia.types-fixed-abi.v1", "passed": False, "skipped": 0,
              "native_calls": 0, "production_admission": False,
              "whole_types_domain_qualified": False}
    try:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        library = directory / "libcodex_hia_types_fixed.so"
        require(str(library) in report["inputs"], "fixed native library was not admitted")
        contract_path = ROOT / "hia/types_fixed.buffer_contract.json"
        contract = json.loads(contract_path.read_bytes())
        source = ROOT / "hia/types_fixed.hepta"
        require(contract["schema"] == "codex.hia.types-fixed-buffer-contract.v1"
                and contract["source_sha256"] == sha(source.read_bytes())
                and contract["source_bytes"] == source.stat().st_size
                and contract["source_authority"] == AUTHORITY, "fixed source/contract differs")
        for path in (Path(__file__).resolve(), contract_path, ROOT / AUTHORITY["fixture"]):
            report["inputs"][str(path)] = sha(path.read_bytes())
        require(recheck_inputs(report), "native inputs changed before calls")
        report["production_admission"] = True
        exercise(library, report)
        from ndu_fixed_types6_original import exercise as exercise_ties_even
        exercise_ties_even(library, report,
                           args.report.parent / (args.report.stem + "-ties-even-original"))
        require(recheck_inputs(report), "native inputs changed during qualification")
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
                     ("passed", "native_calls", "oracle_cases", "skipped", "production_admission")}))


if __name__ == "__main__":
    main()

