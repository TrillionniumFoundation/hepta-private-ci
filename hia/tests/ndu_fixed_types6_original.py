"""Execute the complete frozen Rust NDU Q32 multiplier against HIA opcode 6."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import random
import struct
import subprocess
import tomllib

from ndu_pareto_original import frozen_sources, require, sha
from test_types_fixed_abi import Probe

ROOT = Path(__file__).resolve().parents[2]
MASK = (1 << 64) - 1
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
DRIVER = r'''
extern crate self as codex_hepta_types;
mod types_fixed;
pub use types_fixed::FixedQ32;
mod error;
pub use error::NduError;
mod fixed;
use std::io::{Read, Write};
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 48, 0);
    let mut output = Vec::new();
    for frame in input.chunks_exact(48) {
        let word = |i: usize| u64::from_le_bytes(frame[i*8..i*8+8].try_into().unwrap());
        assert_eq!([word(0), word(1), word(4), word(5)], [1, 6, 0, 0]);
        let result = fixed::mul_q32_ties_even(
            FixedQ32::from_raw(word(2) as i64),
            FixedQ32::from_raw(word(3) as i64),
        );
        let (tag, value) = match result {
            Ok(value) => (0, value.raw() as u64),
            Err(NduError::Arithmetic) => (1, 0),
            Err(error) => panic!("unexpected original error: {error:?}"),
        };
        for value in [1_u64, tag, value] {
            output.extend_from_slice(&value.to_le_bytes());
        }
    }
    std::io::stdout().write_all(&output).unwrap();
}
'''


def frame(left, right):
    return struct.pack("<6Q", 1, 6, left & MASK, right & MASK, 0, 0)


def cases():
    edges = {0, 1, -1, 3, -3, -(1 << 63), -(1 << 63) + 1,
             (1 << 63) - 1, (1 << 63) - 2}
    for power in (1, 15, 16, 30, 31, 32, 33, 47, 48, 62):
        for offset in (-1, 0, 1):
            value = (1 << power) + offset
            edges.update((value, -value))
    inputs = [frame(left, right) for left in sorted(edges) for right in sorted(edges)]
    for left in range(-127, 128, 2):
        for right in ((1 << 31) - 1, 1 << 31, (1 << 31) + 1):
            for sign in (-1, 1):
                inputs.append(frame(left, sign * right))
                inputs.append(frame(sign * right, left))
    rng = random.Random(0x6E64754669786564)
    inputs.extend(frame(rng.getrandbits(64), rng.getrandbits(64)) for _ in range(8192))
    inputs.extend(frame(rng.randint(-(1 << 33), 1 << 33),
                        rng.randint(-(1 << 33), 1 << 33)) for _ in range(8192))
    for left in [1, 3, (1 << 31) - 1, 1 << 31, (1 << 31) + 1,
                 (1 << 32) - 1, 1 << 32, (1 << 32) + 1,
                 (1 << 48) - 1, (1 << 63) - 1, 1 << 63]:
        for limit in ((1 << 63) - 1, 1 << 63):
            for rounding in (-(1 << 31), -1, 0, 1, (1 << 31) - 1, 1 << 31):
                near = ((limit << 32) + rounding) // left
                for right in (near - 1, near, near + 1):
                    for a in (left, -left):
                        for b in (right, -right):
                            if -(1 << 63) <= a < (1 << 63) and -(1 << 63) <= b < (1 << 63):
                                inputs.append(frame(a, b))
    return inputs


def exercise(library, report, work):
    manifest, sources, inputs = frozen_sources()
    authority = next(row for row in manifest["files"] if row["fixture"] == "fixed.rs.txt")
    require(authority["git_blob"] == "eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a"
            and authority["sha256"] == "f400db811f757422339f5800de2451a7250bc582726c70c617138461ea52ead2",
            "complete original Q32 multiplier differs")
    work.mkdir(parents=True, exist_ok=False)
    for name, source in (("fixed", "fixed.rs.txt"), ("types_fixed", "types_fixed.rs.txt"),
                         ("error", "error.rs.txt")):
        (work / (name + ".rs")).write_text(sources[source])
    driver = work / "main.rs"
    driver.write_text(DRIVER)
    rustc = Path(subprocess.check_output(["rustup", "which", "rustc"],
                 cwd=ROOT / "codex-rs", text=True).strip()).resolve(strict=True)
    version = subprocess.check_output([str(rustc), "-Vv"], text=True)
    channel = tomllib.loads((ROOT / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"]
    require("release: " + channel + "\n" in version, "oracle compiler differs from workspace")
    binary = work / "original"
    command = [str(rustc), "--edition=2024", "-C", "overflow-checks=yes",
               str(driver), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, timeout=120)
    (work / "compile.stdout").write_bytes(result.stdout)
    (work / "compile.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "complete original Q32 multiplier compilation failed")
    frames = cases()
    source = b"".join(frames)
    run = subprocess.run([str(binary)], input=source, capture_output=True, timeout=120)
    (work / "original.stdout").write_bytes(run.stdout)
    (work / "original.stderr").write_bytes(run.stderr)
    require(run.returncode == 0 and len(run.stdout) == 24 * len(frames),
            "original Q32 multiplier output inventory differs")
    inputs.update({str(path): sha(path) for path in
                   (Path(__file__).resolve(), driver, binary, rustc,
                    work / "fixed.rs", work / "types_fixed.rs", work / "error.rs")})
    report["inputs"].update(inputs)
    report["ties_even_original"] = {
        "authority": authority, "manifest": manifest, "command": command,
        "rustc_version": version, "binary_sha256": sha(binary),
        "driver_sha256": sha(driver), "inputs": dict(inputs),
        "input_sha256": hashlib.sha256(source).hexdigest(),
        "output_sha256": hashlib.sha256(run.stdout).hexdigest(),
        "complete_original_modules": ["fixed.rs", "types_fixed.rs", "error.rs"],
    }
    probe = Probe(library)
    for index, raw in enumerate(frames):
        probe.check(raw, run.stdout[index*24:index*24+24], capacity=24 + index % 11)
    valid = frame(-3, 1 << 31)
    for length in (*range(48), *range(49, 80)):
        probe.check((valid + bytes(80))[:length], b"", INVALID)
    for position, values in ((0, (0, 2, MASK)), (8, (7, MASK)),
                             (32, (1, MASK)), (40, (1, MASK))):
        for value in values:
            malformed = bytearray(valid)
            struct.pack_into("<Q", malformed, position, value)
            for capacity in (0, 1, 23, 24, 29):
                probe.check(bytes(malformed), b"", INVALID, capacity)
    for capacity in range(24):
        probe.check(valid, b"", SHORT, capacity)
    pairs = [(frames[i], run.stdout[i*24:i*24+24]) for i in range(2048)]
    with ThreadPoolExecutor(max_workers=32) as executor:
        list(executor.map(lambda pair: probe.check(*pair), pairs))
    require(all(sha(path) == digest for path, digest in inputs.items()),
            "original Q32 fixture, compiler or actual oracle changed during execution")
    report["ties_even_oracle_cases"] = len(frames)
    report["ties_even_native_calls"] = probe.calls
    report["ties_even_parallel_workers"] = 32
    report["ties_even_passed"] = True
    report["native_calls"] += probe.calls

