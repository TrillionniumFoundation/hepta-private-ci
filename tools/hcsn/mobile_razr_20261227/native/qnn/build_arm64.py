#!/usr/bin/env python3
"""Rebuild the pinned dual-mode ARM64 JNI library without loading it."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pin(path, expected):
    path = Path(path).resolve(strict=True)
    require(hashlib.sha256(path.read_bytes()).hexdigest() == expected,
            "SHA256 differs: " + str(path))
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--crt-dir", type=Path, required=True)
    parser.add_argument("--qnn-include", type=Path, required=True)
    parser.add_argument("--readelf", default="readelf")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    mobile = here.parents[1]
    config = json.loads((mobile / "NATIVE_INPUTS_018.json").read_text())
    sources = json.loads((mobile / "PUBLIC_SOURCE_MANIFEST.json").read_text())
    for row in sources["source_records"]:
        if row["path"].startswith("native/qnn/source/"):
            pin(mobile / row["path"], row["sha256"])
    toolchain = args.toolchain.resolve(strict=True)
    original_tools = config["external_arm64_tool_pins"]
    clang = pin(toolchain / "bin/clang", original_tools["clang"]["sha256"])
    pin(toolchain / "bin/lld", original_tools["lld"]["sha256"])
    crt = args.crt_dir.resolve(strict=True)
    for name in ("crtbegin_so.o", "crtend_so.o"):
        pin(crt / name, original_tools[name]["sha256"])
    qnn = args.qnn_include.resolve(strict=True)
    for row in config["qnn_headers"]:
        pin(qnn / row["path"], row["sha256"])
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = str(toolchain / "lib") + ":" + str(toolchain / "lib64")
    compiler_tmp = out / "compiler-tmp"
    compiler_tmp.mkdir()
    env["TMPDIR"] = str(compiler_tmp)
    commands = []

    def run(label, argv):
        argv = list(map(str, argv))
        proc = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=120, check=False)
        (out / (label + ".stdout")).write_text(proc.stdout)
        (out / (label + ".stderr")).write_text(proc.stderr)
        commands.append({"label": label, "argv": argv, "returncode": proc.returncode})
        require(proc.returncode == 0, label + ": " + proc.stderr[-4000:])
        return proc

    library = out / "libhepta_qnn_app.so"
    argv = [clang, "--target=aarch64-linux-android31",
            "--sysroot=" + str(toolchain / "sysroot"), "-B" + str(crt) + "/",
            "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
            "-fvisibility=hidden", "-fno-short-enums", "-ffp-contract=off",
            "-Wl,-soname,libhepta_qnn_app.so", "-Wl,-z,max-page-size=16384",
            "-Wl,-z,relro,-z,now", "-Wl,--no-undefined",
            "-I" + str(qnn), "-I" + str(here / "source"),
            here / "source/hcsn_qnn_jni.c", "-ldl", "-lm", "-o", library]
    trace = run("link-trace", [*argv, "-###"])
    run("arm64-compile", argv)
    raw = library.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == config["dual_mode_library_sha256"], "final library differs")
    require(len(raw) == 85352, "final library size differs")
    require(raw[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<HH", raw, 16) == (3, 183),
            "not an ARM64 shared ELF")
    offset = struct.unpack_from("<Q", raw, 32)[0]
    size, count = struct.unpack_from("<HH", raw, 54)
    segments = [struct.unpack_from("<IIQQQQQQ", raw, offset + i * size)
                for i in range(count)]
    alignments = [row[7] for row in segments if row[0] == 1]
    require(alignments and min(alignments) >= 16384, "LOAD alignment")
    require(not any(row[0] == 3 for row in segments), "unexpected interpreter")
    require(all(str(crt / name) in trace.stderr for name in ("crtbegin_so.o", "crtend_so.o")),
            "original shared CRT not selected")

    run("elf-dynamic", [args.readelf, "-d", "-W", library])
    symbols = run("elf-symbols", [args.readelf, "--dyn-syms", "-W", library]).stdout
    expected = {"JNI_OnLoad"} | {
        "Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_" + name
        for name in ("nativeAllocate", "nativeAllocateRetireAndDrain", "nativeOpen",
                     "nativeStep", "nativeCancel", "nativeClose", "nativeSnapshot")}
    actual = set()
    for line in symbols.splitlines():
        match = re.match(r"\s*\d+:\s+\S+\s+\d+\s+FUNC\s+GLOBAL\s+DEFAULT\s+(\S+)\s+(\S+)", line)
        if match and match.group(1) != "UND":
            actual.add(match.group(2))
    require(actual == expected, "unexpected JNI export inventory")
    report = {"schema": "hepta018.public-arm64-native-build.v1", "passed": True,
              "library_sha256": digest, "library_bytes": len(raw),
              "load_alignment": alignments, "exports": sorted(actual), "commands": commands,
              "strict_entry_and_explicit_retire_entry_in_one_library": True,
              "library_loaded": False, "phone_calls": 0, "QNN_runtime_calls": 0,
              "SDK_files_distributed": False, "business_success_claimed": False}
    (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "commands"}))


if __name__ == "__main__":
    main()
