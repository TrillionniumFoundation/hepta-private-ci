"""Exact retained Rust owner and bounded UTC corpus for the timestamp ABI gate."""
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = {
    "revision": "f901d80a5741f2ba57502c57da1a0a7e614256e1",
    "path": "codex-rs/hepta-objective/src/objective_admission.rs",
    "blob": "427e6c01db0629c2b1609509bfca972ec6470f4c",
    "bytes": 61106,
    "sha256": "cd7ada361f66eac7e3340984cca50b2af82ca3de75bfa4e7fd1d3aa2dadeefad",
    "fixture": "hia/tests/fixtures/objective_timestamp_admission_original.rs.txt",
    "fixture_bytes": 61106,
    "fixture_sha256": "cd7ada361f66eac7e3340984cca50b2af82ca3de75bfa4e7fd1d3aa2dadeefad",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def original():
    raw = (ROOT / AUTHORITY["fixture"]).read_bytes()
    require(len(raw) == AUTHORITY["fixture_bytes"] == AUTHORITY["bytes"]
            and sha(raw) == AUTHORITY["fixture_sha256"] == AUTHORITY["sha256"]
            and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            == AUTHORITY["blob"], "original full Rust owner changed")
    return raw


def corpus():
    rows = []
    def add(name, raw):
        rows.append((name, raw.encode() if isinstance(raw, str) else raw))
    for year in range(1970, 10000):
        for date in ("02-28", "02-29", "03-01", "12-31"):
            add(f"year-{year}-{date}", f"{year:04}-{date}T23:59:59.999999Z")
    for year in (0, 1969, 1970, 1972, 1999, 2000, 2100, 2400, 9999):
        for month in range(14):
            for day in (0, 1, 28, 29, 30, 31, 32):
                add(f"calendar-{year}-{month}-{day}",
                    f"{year:04}-{month:02}-{day:02}T00:00:00Z")
    for hour in (0, 23, 24, 99):
        for minute in (0, 59, 60, 99):
            for second in (0, 59, 60, 99):
                add(f"clock-{hour}-{minute}-{second}",
                    f"2026-09-08T{hour:02}:{minute:02}:{second:02}Z")
    for digits in range(8):
        for digit in ("0", "1", "9"):
            add(f"fraction-{digits}-{digit}", "1970-01-01T00:00:00." + digit * digits + "Z")
    base = b"2000-02-29T12:34:56.123456Z"
    for index in range(len(base)):
        for octet in range(256):
            raw = bytearray(base)
            raw[index] = octet
            add(f"mutation-{index}-{octet}", bytes(raw))
    for length in range(len(base) + 1):
        add(f"prefix-{length}", base[:length])
    for index, raw in enumerate((
        b"1970-01-01T00:00:00Z", b"9999-12-31T23:59:59.999999Z",
        b"10000-01-01T00:00:00Z", b"2026-01-01T00:00:00+00:00",
        b" 2026-01-01T00:00:00Z", b"2026-01-01T00:00:00Z ",
        "２０２６-01-01T00:00:00Z".encode(), b"x" * 64, b"x" * 1024,
    )):
        add(f"shape-{index}", raw)
    require(len(rows) == len({name for name, _ in rows}) == 40039,
            "complete named timestamp corpus differs")
    return rows


def frame(raw):
    return struct.pack("<2Q", 1, len(raw)) + raw[:27]


def execute_original(rows, work, report):
    work.mkdir(parents=True, exist_ok=False)
    source = original().decode()
    start = source.index("fn parse_utc_micros(value: &str)")
    end = source.index("\nfn predicate_comparator_tag(", start)
    parser = source[start:end]
    require(parser.count("\nfn ") == 4, "original five-function parser extent differs")
    constant = "const MICROS_PER_SECOND: u64 = 1_000_000;"
    require(source.count(constant) == 1, "original microsecond scale differs")
    harness = r"""
fn main() {
    use std::io::{Read, Write};
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let count = u32::from_le_bytes(input[..4].try_into().unwrap()) as usize;
    assert!(count <= 100_000);
    let mut at = 4;
    let mut output = Vec::new();
    for _ in 0..count {
        let length = u32::from_le_bytes(input[at..at + 4].try_into().unwrap()) as usize;
        at += 4;
        assert!(length <= 1024);
        let raw = &input[at..at + length];
        at += length;
        let parsed = std::str::from_utf8(raw).ok().and_then(parse_utc_micros);
        for word in [1, u64::from(parsed.is_none()), length as u64, parsed.unwrap_or(0)] {
            output.extend_from_slice(&word.to_le_bytes());
        }
    }
    assert_eq!(at, input.len());
    std::io::stdout().write_all(&output).unwrap();
}
"""
    oracle_source = work / "original.rs"
    save(oracle_source, (constant + "\n" + parser + "\n" + harness).encode())
    selected = os.environ.get("RUSTC") or shutil.which("rustc")
    require(selected, "RUSTC or rustc is required for the original Rust oracle")
    rustc = Path(selected).resolve(strict=True)
    binary = work / "original"
    argv = [str(rustc), "--edition=2024", "-O", str(oracle_source), "-o", str(binary)]
    built = subprocess.run(argv, capture_output=True, timeout=120)
    save(work / "build.stdout", built.stdout)
    save(work / "build.stderr", built.stderr)
    require(built.returncode == 0, "original Rust oracle compilation failed")
    raw = bytearray(struct.pack("<I", len(rows)))
    for _, value in rows:
        raw.extend(struct.pack("<I", len(value)))
        raw.extend(value)
    save(work / "input.bin", raw)
    result = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=120)
    save(work / "output.bin", result.stdout)
    save(work / "stderr", result.stderr)
    require(result.returncode == 0 and len(result.stdout) == 32 * len(rows),
            "original Rust oracle failed or returned an incomplete inventory")
    report["original"] = {"authority": AUTHORITY, "argv": argv,
                          "input_sha256": sha(raw), "output_sha256": sha(result.stdout),
                          "cases": len(rows), "exit_code": result.returncode}
    inputs = {str(path): sha(path.read_bytes()) for path in
              (rustc, binary, oracle_source, ROOT / AUTHORITY["fixture"], Path(__file__))}
    return result.stdout, inputs
