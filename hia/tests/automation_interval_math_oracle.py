"""Compile the fixed original interval expressions; retain every actual stream."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures" / "automation_interval_math_original.manifest.json"


def identity(path):
    raw = Path(path).read_bytes()
    return {"path": str(path), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.automation-interval-math-original.v1"
    assert manifest["revision"] == "550e68682aa35fc0a2d22e6f63c162310c4b6420"
    originals = {}
    for name, row in manifest["files"].items():
        path = ROOT / row["path"]
        actual = identity(path)
        assert all(actual[key] == row[key] for key in ("bytes", "sha256", "git_blob")), path
        originals[name] = path.read_bytes()
    blocks = {}
    for name, row in manifest["blocks"].items():
        raw = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert len(raw) == row["bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
        blocks[name] = raw.decode("utf-8")
    enum = blocks["AutomationError"]
    assert enum.count("thiserror::Error") == 1
    enum = enum.replace(", thiserror::Error", "")
    enum, count = re.subn(r"^    #\[error\([^\n]*\)\]\n", "", enum, flags=re.MULTILINE)
    assert count == 8 and "#[error" not in enum
    generated = (
        "use std::io::{self, Read, Write};\n" + enum + "\n"
        + blocks["first_after"] + "\n\n" + blocks["latest_not_after"] + "\n\n"
        + "fn baseline(scheduled_for_ms: u64, interval: u64) -> Result<u64, AutomationError> {\n"
        + blocks["baseline"] + "\n    Ok(baseline)\n}\n\n"
        + "fn initial_catch_up_remaining(baseline: u64, interval: u64, observed_at_ms: u64, max_occurrences: u16) -> Result<u16, AutomationError> {\n"
        + blocks["initial_catch_up_remaining"] + "\n    Ok(remaining)\n}\n"
        + MAIN
    )
    return generated, manifest


def command(argv, work, label, report, stdin_path=None):
    stdout = work / f"{label}.stdout"
    stderr = work / f"{label}.stderr"
    receipt = {"argv": list(map(str, argv)), "timeout_seconds": 60,
               "returncode": None, "timed_out": False, "stdin": None}
    report.setdefault("original_commands", []).append(receipt)
    started = time.monotonic()
    inp = stdin_path.open("rb") if stdin_path is not None else None
    if stdin_path is not None:
        receipt["stdin"] = identity(stdin_path)
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            process = subprocess.Popen(list(map(str, argv)), stdin=inp, stdout=out, stderr=err,
                                       start_new_session=True)
            receipt["pid"] = process.pid
            try:
                receipt["returncode"] = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                receipt["returncode_after_kill"] = process.wait()
                raise
    finally:
        if inp is not None:
            inp.close()
        receipt["elapsed_seconds"] = time.monotonic() - started
        for key, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                receipt[key] = identity(path)
    assert receipt["returncode"] == 0, receipt
    return stdout


def compile_original(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    text, manifest = source()
    generated = work / "original_oracle.rs"
    generated.write_text(text, encoding="utf-8")
    report["original_source"] = identity(generated)
    report["original_source_authority"] = manifest
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    tools = {str(rustc.resolve(strict=True)), str((sysroot / "bin" / "rustc").resolve(strict=True))}
    tools.update(str(p.resolve(strict=True)) for p in (sysroot / "lib").glob("*rustc_driver*"))
    tools.update(str(p.resolve(strict=True)) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in p for p in tools), "actual compiler driver missing"
    report["original_tool_inputs"] = {p: identity(Path(p)) for p in sorted(tools)}
    report["inputs"].update({p: row["sha256"] for p, row in report["original_tool_inputs"].items()})
    binary = work / "original_oracle"
    command([rustc, "--edition=2024", "--crate-name", "automation_interval_math_original",
             "-C", "opt-level=0", "-C", "debuginfo=2", generated, "-o", binary],
            work, "original-compile", report)
    report["original_binary"] = identity(binary)
    report["inputs"][str(binary)] = report["original_binary"]["sha256"]
    return binary


MAIN = r'''
fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 64, 0);
    let mut out = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(64) {
        let mut v = [0_u64; 8];
        for (word, bytes) in v.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(v[0], 1);
        assert_eq!(v[6], 0);
        assert_eq!(v[7], 0);
        match v[1] {
            1 => assert_eq!([v[4], v[5]], [0, 0]),
            2 | 3 => assert_eq!(v[5], 0),
            4 => assert!(v[5] <= u64::from(u16::MAX)),
            _ => panic!("noncanonical original input"),
        }
        let result = std::panic::catch_unwind(|| match v[1] {
            1 => baseline(v[2], v[3]),
            2 => first_after(v[2], v[3], v[4]),
            3 => latest_not_after(v[2], v[3], v[4]),
            4 => initial_catch_up_remaining(v[2], v[3], v[4], v[5].try_into().unwrap()).map(u64::from),
            _ => unreachable!(),
        });
        let (status, value) = match result {
            Ok(Ok(value)) => (0, value),
            Ok(Err(AutomationError::Invalid)) => (1, 0),
            Ok(Err(error)) => panic!("unexpected original error: {error:?}"),
            Err(payload) if matches!(v[1], 2 | 3) && v[3] == 0 && v[2] <= v[4] => {
                drop(payload);
                (2, 0)
            }
            Err(payload) => std::panic::resume_unwind(payload),
        };
        for word in [1, v[1], status, value, v[2], v[3], v[4], v[5], v[6], 0] {
            out.write_all(&word.to_le_bytes()).unwrap();
        }
    }
    out.flush().unwrap();
}
'''
