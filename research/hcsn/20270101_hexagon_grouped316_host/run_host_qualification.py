#!/usr/bin/env python3
"""Compile/execute the independent six-group candidate on HOST only.

No ADB, device discovery, network, runtime library loading, or product mutation.
QNN headers supply type checking; QNN API callbacks in the second executable are
explicit fakes. Full fixed trajectory checks use the unchanged original model.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ORIGINALS = {
    "lsq_model.c": (6660, "a17a5510e4d108b4374376cb2e1a68244c7feb9392f2ef5b6d5bece79993327d"),
    "lsq_model.h": (2637, "a56223ef85d618f8a2f7def11547a2de14aad739370ce7bde4b95126c8c8cda7"),
    "lsq_precision.c": (714, "38885a774bb0c9592f7285ba22943662367a99f1a37e551f5979fdaad2ca063c"),
    "probe_reference.c": (4130, "9979a9ed57064ef268d4678759cc87c8f835e64335ad46e908acd765685ff2d9"),
    "probe_reference.h": (1020, "536447e7098ddce0ff25fe823ee57d6fc4adf8a72346e9cc15efbaeafb62cee8"),
    "probe_integrity.c": (4725, "02499e787404e2f84092947165e7905d81961650a8b21855401d8fe77276ed16"),
    "probe_integrity.h": (753, "0e934742796578824a21638c04babfcb770d5eb27e6037eca06bed293a622eaf"),
}
PINNED = {
    "parameters": (910429, "992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c"),
    "fixture": (4854762, "2bba29ef17c67a2fba447ca0aed60e1fcb83743cafc0d4771af1b375cb49c3ac"),
    "phone_reference": (301200, "e0bd1c5a0c24baf881408a2e6ae26f3bc1c6cf02a894f7cf7002492eac439a5e"),
}


def identity(path):
    raw = path.read_bytes()
    return {"path": str(path.resolve()), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify(path, expected):
    got = identity(path)
    if (got["bytes"], got["sha256"]) != expected:
        raise ValueError("input identity mismatch: " + str(path))
    return got


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "original", "parameters", "fixture", "phone-reference", "qnn-headers", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--cc", default="/usr/bin/gcc")
    a = p.parse_args()
    if a.out.exists():
        raise ValueError("new output directory required")
    a.out.mkdir(parents=True)
    inputs = [verify(a.original / name, expected) for name, expected in ORIGINALS.items()]
    inputs += [verify(getattr(a, name), expected) for name, expected in PINNED.items()]
    inputs += [identity(a.original / "lsq_half.h")]
    inputs += [identity(path) for path in sorted(a.source.iterdir()) if path.suffix in (".c", ".h")]
    inputs += [verify(a.qnn_headers / "QnnOpDef.h", (33299, "71769d84c090b92713342fcb4edaa2b4175739b9b46bd9b7e32568ad1df00fd1")),
               verify(a.qnn_headers / "HTP/QnnHtpGraph.h", (16672, "a07d96c9c1283a9c016041d4e7468153e562d16ab1fc59f485fabd44931e90ae"))]
    commands = []

    def run(name, argv):
        start = time.monotonic()
        result = subprocess.run([str(v) for v in argv], capture_output=True, timeout=55)
        row = {"name": name, "argv": [str(v) for v in argv], "exit_code": result.returncode,
               "wall_seconds_for_execution_record_only": time.monotonic() - start}
        for stream in ("stdout", "stderr"):
            target = a.out / (name + "." + stream)
            target.write_bytes(getattr(result, stream))
            row[stream] = identity(target)
        commands.append(row)
        if result.returncode:
            raise RuntimeError(name + " failed with exit " + str(result.returncode))
        return result.stdout.decode()

    flags = ["-std=c11", "-O2", "-fno-fast-math", "-ffp-contract=off", "-fno-tree-vectorize",
             "-fno-tree-slp-vectorize", "-fexcess-precision=standard", "-Wall", "-Wextra",
             "-I", a.original, "-I", a.source]
    result = {"schema": "hepta.grouped316.host-qualification.v1", "passed": False,
              "phone_operations": 0, "actual_qnn_runtime_loaded": False,
              "inputs": inputs, "commands": commands, "error": None}
    binaries = []
    try:
        run("compiler-version", [a.cc, "--version"])
        numeric = a.out / "host_compare"
        sources = [a.source / "host_compare.c", a.source / "grouped_dense.c", a.parameters]
        sources += [a.original / name for name in ("lsq_model.c", "lsq_precision.c", "probe_reference.c", "probe_integrity.c")]
        run("compile-numerical", [a.cc] + flags + sources + ["-lm", "-o", numeric])
        binaries.append(identity(numeric))
        result["numerical"] = json.loads(run("execute-numerical", [numeric, a.fixture, a.phone_reference]))
        graph = a.out / "host_qnn_descriptor"
        run("compile-qnn-descriptor", [a.cc] + flags + ["-I", a.qnn_headers,
            a.source / "host_qnn_descriptor.c", a.source / "qnn_fc_descriptor.c", a.source / "grouped_dense.c", a.parameters,
            "-lm", "-o", graph])
        binaries.append(identity(graph))
        result["descriptor"] = json.loads(run("execute-qnn-descriptor", [graph]))
        result["original_inputs_unchanged"] = all(identity(Path(i["path"])) == i for i in inputs)
        result["passed"] = bool(result["numerical"]["grouping_qualification_passed"] and result["descriptor"]["passed"] and result["original_inputs_unchanged"])
        if not result["passed"]:
            raise RuntimeError("HOST candidate qualification rejected")
    except Exception as exc:
        result["error"] = str(exc)
    result["binaries"] = binaries
    result["temporary_binaries_removed"] = []
    # Their verified source and full command logs suffice to reproduce these
    # HOST executables, which embed the original model weights. Keep no copies.
    for item in binaries:
        path = Path(item["path"])
        if identity(path) != item:
            raise ValueError("owned temporary binary changed")
        path.unlink()
        result["temporary_binaries_removed"].append({k: item[k] for k in ("bytes", "sha256")})
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    (a.out / "RESULT.private.json").write_bytes(raw)
    print(json.dumps({"passed": result["passed"], "error": result["error"], "result": str(a.out / "RESULT.private.json"),
                      "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "phone_operations": 0}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
