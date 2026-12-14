"""Frozen constant-rounding candidate: retained qualification and native timing."""
import argparse
import ctypes
import gzip
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import re
import runpy
import statistics
import struct
import subprocess
import time

from generate_candidate import candidate_source

HERE = Path(__file__).resolve().parent
COMPILER = "b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f"
BASELINE = "22d9961785d2065f71bf177cca455c5e94c180e68ecdfa92922a414178c3fd98"
SUBJECT = "2675fd4f54a24996e68635f305cfc3ba18bcdca2aab3d183c6b21ec97bbfdb4e"
CORPUS = "98dbbd659f9316b0fc5f6e0dcf29d53fb87cccb4b945a3130b9029f3a43d3464"
Q = 1 << 24
MASK = (1 << 64) - 1
U64P = ctypes.POINTER(ctypes.c_uint64)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(test, message):
    if not test:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["baseline-dir", "compiler", "rustc", "rust-subject", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--freeze-commit", required=True, help="parent-pushed frozen commit; recorded as invoker attestation")
    args = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", args.freeze_commit), "40-character frozen commit required")
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 only")
    base, out = args.baseline_dir.resolve(), args.output.resolve()
    build_root = Path("/dev/shm/hepta-rounding-0a0996").resolve()
    require(out.is_relative_to(build_root) and out != build_root, "output must be a new child of the dedicated /dev/shm build root")
    out.mkdir(parents=True, exist_ok=False)
    (out / "tmp").mkdir()
    child_env = dict(os.environ, TMPDIR=str(out / "tmp"))
    baseline_manifest = json.loads((base / "MANIFEST.json").read_text())
    paths = [base / name for name in baseline_manifest["files"]]
    frozen = json.loads((HERE / "FROZEN_MANIFEST.json").read_text())
    paths += [base / "MANIFEST.json", args.compiler, args.rust_subject, HERE / "FROZEN_MANIFEST.json"]
    paths += [HERE / name for name in frozen["files"]]
    bound = {p.resolve(): p.read_bytes() for p in paths}
    for name, entry in baseline_manifest["files"].items():
        require(sha(bound[(base / name).resolve()]) == entry["sha256"], "baseline package drift: " + name)
    for name, entry in frozen["files"].items():
        require(sha(bound[(HERE / name).resolve()]) == entry["sha256"], "frozen package drift: " + name)
    pins = json.loads((HERE / "SOURCE_PINS.json").read_text())
    require(sha(bound[(base / "MANIFEST.json").resolve()]) == pins["original_hia_manifest_sha256"], "original HIA package identity")
    require(sha(bound[args.compiler.resolve()]) == COMPILER, "compiler hash")
    require(sha(bound[(HERE / "baseline.hepta").resolve()]) == BASELINE, "qualified word/put baseline source hash")
    require(sha(bound[args.rust_subject.resolve()]) == SUBJECT, "original Rust hash")
    manifest = json.loads((base / "corpus/MANIFEST.json").read_text())
    zipped = b"".join((base / "corpus" / p["name"]).read_bytes() for p in manifest["parts"])
    require(sha(zipped) == manifest["gzip_sha256"], "corpus gzip hash")
    corpus = gzip.decompress(zipped)
    require(sha(corpus) == CORPUS, "corpus JSONL hash")
    cases = [json.loads(line) for line in corpus.splitlines()]
    oracle_api = runpy.run_path(str(base / "qualify.py"))
    exact, frame = oracle_api["exact"], oracle_api["frame"]
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    (out / "PROTOCOL.json").write_bytes((HERE / "PROTOCOL.json").read_bytes())
    report = {"schema": "hepta.cell.q24-rounded-performance.v1", "status": "BUILDING",
              "freeze_commit_attested_by_invoker": args.freeze_commit,
              "protocol_sha256": sha((out / "PROTOCOL.json").read_bytes()), "commands": [],
              "inputs": {str(p): {"bytes": len(data), "sha256": sha(data)} for p, data in bound.items()},
              "claims": {"production_dispatch_changed": False, "compiler_changed": False, "RSI": False}}
    def save():
        (out / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    def run(argv, label, data=None):
        start = time.perf_counter()
        p = subprocess.run(argv, input=data, capture_output=True, timeout=60, env=child_env)
        (out / (label + ".stdout")).write_bytes(p.stdout)
        (out / (label + ".stderr")).write_bytes(p.stderr)
        report["commands"].append({"label": label, "exit": p.returncode, "wall_seconds": time.perf_counter() - start,
                                   "stdout_sha256": sha(p.stdout), "stderr_sha256": sha(p.stderr)})
        save()
        require(p.returncode == 0, "command failed: " + label)
        return p.stdout
    def compile_hia(source, label):
        (out / (label + ".hepta")).write_text(source)
        obj = run([str(args.compiler)], label + "-compile", source.encode())
        (out / (label + ".o")).write_bytes(obj)
        run(["ld", "-shared", "-z", "noexecstack", "-Bsymbolic", "-o", str(out / (label + ".so")), str(out / (label + ".o"))], label + "-link")
        return ctypes.CDLL(str(out / (label + ".so")))
    def function(lib, name):
        fn = getattr(lib, name)
        fn.argtypes = [U64P, U64P]
        fn.restype = None
        return fn
    def invoke(fn, raw):
        buf = ctypes.create_string_buffer(raw, max(1, len(raw)))
        slots = (ctypes.c_uint64 * 2)(ctypes.addressof(buf), len(raw))
        result = (ctypes.c_uint64 * 2)()
        fn(slots, result)
        return result[0], buf.raw[:len(raw)]
    try:
        report["rustc_version"] = run([str(args.rustc), "--version"], "rustc-version").decode().strip()
        require(report["rustc_version"] == pins["expected_rustc_version"], "Rust version drift")
        report["cc_version"] = run(["cc", "--version"], "cc-version").decode().splitlines()[0]
        originals = (HERE / "baseline.hepta").read_text()
        candidate = candidate_source(HERE / "baseline.hepta")
        require(candidate.encode() == bound[(HERE / "candidate.hepta").resolve()], "frozen candidate does not match exact transformation")
        report["candidate_source_sha256"] = sha(candidate.encode())
        libs = {"baseline": compile_hia(originals, "baseline"), "candidate": compile_hia(candidate, "candidate")}
        original_rust = args.rust_subject.read_text()
        helpers = []
        for name in ["mul_q24", "round_q24", "scale_toward_zero"]:
            start = original_rust.index("fn " + name + "(")
            helpers.append(original_rust[start:original_rust.index("\n}\n", start) + 3])
        rust = "const Q:i64=1<<24;\n#[derive(Debug)] enum PlasticityError{Arithmetic}\n" + "\n".join(helpers) + "\n" + (base / "oracle_wrapper.rs").read_text()
        (out / "oracle.rs").write_text(rust)
        run([str(args.rustc), "--edition=2021", "--crate-type=cdylib", "-C", "opt-level=3", "-C", "panic=abort", str(out / "oracle.rs"), "-o", str(out / "rust.so")], "rust-build")
        libs["rust"] = ctypes.CDLL(str(out / "rust.so"))
        funcs = {name: function(lib, "plasticity_step") for name, lib in libs.items()}
        counts = {"valid": 0, "invalid": 0}
        for row in cases:
            raw, expected = bytes.fromhex(row["input"]), bytes.fromhex(row["output"])
            if row["status"] == 0:
                require(exact(raw) == expected, "independent rational corpus disagreement")
            else:
                require(expected == raw, "invalid frozen frame must be unchanged")
            for name, fn in funcs.items():
                require(invoke(fn, raw) == (row["status"], expected), "corpus mismatch: " + name + ":" + row["category"])
            counts["valid" if row["status"] == 0 else "invalid"] += 1
        require(counts == {"valid": 2235, "invalid": 39}, "coverage drift")
        report["qualification"] = {**counts, "all_three_native_variants_byte_equal": True, "rational_reference_checked": True, "corpus_jsonl_sha256": CORPUS}
        run(["cc", "-O2", "-shared", "-fPIC", "-std=c11", "-Wall", "-Wextra", "-Werror", str(HERE / "clock_loop.c"), "-o", str(out / "clock_loop.so")], "clock-loop-build")
        clock = ctypes.CDLL(str(out / "clock_loop.so"))
        measure = clock.measure_block
        measure.argtypes = [ctypes.c_void_p, U64P, U64P, ctypes.c_uint64, U64P]
        measure.restype = ctypes.c_int
        affinity = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {affinity[0]})
        report["host"] = {"platform": platform.platform(), "python": platform.python_version(), "allowed_cpus": affinity,
                          "pinned_cpu": affinity[0], "load_average_start": os.getloadavg()}
        rows = []
        def block(fn, slots, result, count, fields):
            for _ in range(protocol["warmup_calls_each_block"]):
                fn(slots, result)
            stats = (ctypes.c_uint64 * 6)()
            require(measure(ctypes.cast(fn, ctypes.c_void_p), slots, result, count, stats) == 0, "native timer failure")
            rows.append({**fields, "calls": count, **dict(zip(["wall_ns", "cpu_ns", "voluntary_switches", "involuntary_switches", "cpu_start", "cpu_end"], stats))})
        for path in protocol["main_paths"]:
            for n in protocol["groups"]:
                values = [(Q // n + i, (-1 if i % 2 else 1) * Q) for i in range(n)] if path == "unscaled" else [(Q + i, (-1 if i % 2 else 1) * (Q - i)) for i in range(n)]
                raw = frame(values, Q // 2, Q, 4 * Q if path == "unscaled" else Q // 4)
                expected = exact(raw)
                for round_id, order in enumerate(protocol["main_orders"]):
                    for name in order:
                        buf = ctypes.create_string_buffer(raw, len(raw))
                        slots = (ctypes.c_uint64 * 2)(ctypes.addressof(buf), len(raw))
                        result = (ctypes.c_uint64 * 2)()
                        block(funcs[name], slots, result, protocol["main_calls_per_block"], {"kind": "main", "path": path, "groups": n, "round": round_id, "implementation": name})
                        require((result[0], buf.raw) == (0, expected), "benchmark changed result")
        (out / "TIMINGS.jsonl").write_text("\n".join(json.dumps(row, separators=(",", ":")) for row in rows) + "\n")
        probes = {}
        exports = "exports(plasticity_step,word,put,raw_delta,rounded,clip,probe_noop)"
        noop = 'fn probe_noop() -> (u64) effects(read,write,trap) entry(start)\nblock start()\n  v0:u64 = const() {"value":0}\n  ret(v0)\nend\n'
        for name, source in [("baseline", originals), ("candidate", candidate)]:
            probes[name] = compile_hia(source.replace("exports(plasticity_step)", exports, 1) + noop, name + "-probe")
        for helper in protocol["helpers"]:
            for round_id, order in enumerate(protocol["helper_orders"]):
                for name in order:
                    buf = ctypes.create_string_buffer(struct.pack("<4Q", 0, 0x0123456789ABCDEF, 0, 0), 32)
                    before = buf.raw
                    if helper == "word":
                        arguments, expected = [ctypes.addressof(buf), len(buf), 8, 0], 0x0123456789ABCDEF
                    elif helper == "put":
                        arguments, expected = [ctypes.addressof(buf), len(buf), 8, 0, 0xFEDCBA9876543210, 0], 0
                    elif helper == "raw_delta":
                        arguments = [Q + 17, 0, (-Q // 2) & MASK, 0, Q // 2, 0]
                        expected = struct.unpack_from("<q", exact(frame([(Q + 17, -Q // 2)], Q // 2)), 80)[0] & MASK
                    elif helper == "rounded":
                        arguments, expected = [(-3 * Q // 2) & MASK, 0], (-2) & MASK
                    elif helper == "clip":
                        arguments, expected = [(-2 * Q) & MASK, 0, Q, 0], (-Q) & MASK
                    else:
                        arguments, expected = [0, 0], 0
                    slots = (ctypes.c_uint64 * len(arguments))(*arguments)
                    result = (ctypes.c_uint64 * 2)()
                    fn = function(probes[name], helper)
                    block(fn, slots, result, protocol["helper_calls_per_block"], {"kind": "helper", "helper": helper, "round": round_id, "implementation": name})
                    require(result[0] == expected, "helper value mismatch: " + helper)
                    wanted = before[:8] + struct.pack("<Q", 0xFEDCBA9876543210) + before[16:] if helper == "put" else before
                    require(buf.raw == wanted, "helper buffer mismatch: " + helper)
        (out / "TIMINGS.jsonl").write_text("\n".join(json.dumps(row, separators=(",", ":")) for row in rows) + "\n")
        summaries = []
        keys = sorted({(r["kind"], r.get("path", r.get("helper")), r.get("groups", 0), r["implementation"]) for r in rows})
        for kind, subject, n, name in keys:
            selected = [r for r in rows if (r["kind"], r.get("path", r.get("helper")), r.get("groups", 0), r["implementation"]) == (kind, subject, n, name)]
            cpu, wall = [[r[metric] / r["calls"] for r in selected] for metric in ["cpu_ns", "wall_ns"]]
            summaries.append({"kind": kind, "subject": subject, "groups": n, "implementation": name, "blocks": len(selected),
                              "median_cpu_ns_per_call": statistics.median(cpu), "min_cpu_ns_per_call": min(cpu), "max_cpu_ns_per_call": max(cpu),
                              "median_wall_ns_per_call": statistics.median(wall), "max_wall_ns_per_call": max(wall)})
        report["summary"] = summaries
        report["noise"] = {"load_average_end": os.getloadavg(), "voluntary_switches": sum(r["voluntary_switches"] for r in rows),
                           "involuntary_switches": sum(r["involuntary_switches"] for r in rows), "cpu_migration_blocks": sum(r["cpu_start"] != r["cpu_end"] for r in rows),
                           "wall_over_cpu_max": max(r["wall_ns"] / r["cpu_ns"] for r in rows)}
        report["sources_unchanged"] = all(p.read_bytes() == data for p, data in bound.items())
        require(report["sources_unchanged"], "bound source changed during experiment")
        report["artifacts"] = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in out.iterdir() if p.is_file() and p.name != "RESULT.json"}
        report["status"] = "PASS_FINITE_PARITY_AND_FIXED_BENCHMARK"
        save()
        print(json.dumps({"status": report["status"], "qualification": report["qualification"], "timing_blocks": len(rows), "noise": report["noise"]}))
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        save()
        raise


if __name__ == "__main__":
    main()
