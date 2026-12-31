"""Signed Q24 native qualification; rebuilt before execution after workspace loss."""
import argparse
import ctypes
import gzip
import hashlib
import json
import platform
import random
import resource
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
Q, LIMIT, MASK = 1 << 24, 1 << 48, (1 << 64) - 1
PIN = "62649f3b05e84ef1309837de52958ca6df8fb923"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def signed(word):
    return word - (1 << 64) if word >= 1 << 63 else word

def rounded(a):
    k, r = divmod(abs(a), Q)
    k += int(2 * r > Q or (2 * r == Q and k % 2 == 1))
    return -k if a < 0 else k

def compiler_identity(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    identity = {"head": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
                "status": git("status", "--porcelain")}
    if identity["head"] != PIN or identity["status"]:
        raise ValueError("unchanged clean pinned compiler required")
    return identity

def run(compiler, output):
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise RuntimeError("Linux x86_64 profile required")
    compiler = compiler.resolve(strict=True)
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    frozen = {p.name: sha(p) for p in sorted(source.iterdir()) if p.is_file()}
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    assert protocol["compiler_commit"] == PIN
    before = compiler_identity(compiler)
    sys.path.insert(0, str(compiler))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_profiles
    from hepta.hia_program_native import build_program_machine
    modules = {}
    for name in ("hepta", "hepta.hia_agent_assembly", "hepta.hia_core_api", "hepta.hia_program_native"):
        path = Path(sys.modules[name].__file__).resolve(strict=True)
        assert path.is_relative_to(compiler), name
        modules[name] = {"path": str(path.relative_to(compiler)), "sha256": sha(path)}
    (output / "backend.json").write_text(json.dumps(build_profiles()["native"], indent=2) + "\n")
    started = time.monotonic()
    core = assemble_program((source / "affine_q24.hepta").read_bytes())
    (output / "core.json").write_text(json.dumps(core.as_dict(), indent=2) + "\n")
    image = output / "affine_q24.so"
    build = build_program_machine(core.as_dict(), image, kind="shared", linker="cc")
    (output / "build.json").write_text(json.dumps(build, indent=2) + "\n")
    compile_wall = time.monotonic() - started
    lib = ctypes.CDLL(str(image.resolve()))
    funcs, calls = {}, {"bias": 0, "mac": 0, "round": 0}
    for name, arity in (("bias", 1), ("mac", 3), ("round", 1)):
        f = getattr(lib, "q24_affine_" + name)
        f.argtypes, f.restype = [ctypes.c_uint64] * arity, ctypes.c_uint64
        funcs[name] = f
    evidence = {"primitive_cases": [], "matrices": [], "guard_children": []}
    trace = hashlib.sha256()
    started, cpu = time.monotonic(), time.process_time()
    def checked(name, args, expected, retain=True):
        actual = signed(int(funcs[name](*(a & MASK for a in args))))
        calls[name] += 1
        row = {"export": name, "args": list(args), "actual": actual, "expected": expected}
        trace.update((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode())
        if actual != expected:
            (output / "FAILURE.json").write_text(json.dumps(row, indent=2) + "\n")
            raise AssertionError(row)
        if retain:
            evidence["primitive_cases"].append(row)
        return actual

    edge = [-Q, -Q + 1, -Q // 2, -1, 0, 1, Q // 2, Q - 1, Q]
    for b in edge:
        checked("bias", (b,), b * Q)
    boundary_macs = 0
    for a in [-LIMIT, -LIMIT + 1, -Q, -1, 0, 1, Q, LIMIT - 1, LIMIT]:
        for w in edge:
            for x in edge:
                total = a + w * x
                if abs(total) <= LIMIT:
                    checked("mac", (a, w, x), total)
                    boundary_macs += 1
    for k in [0, 1, 2, 3, Q // 2 - 1, Q // 2, Q - 2, Q - 1]:
        for r in [0, Q // 2 - 1, Q // 2, Q // 2 + 1, Q - 1]:
            for sign in [-1, 1]:
                a = sign * (k * Q + r)
                checked("round", (a,), rounded(a))
    for a in [-LIMIT, -LIMIT + 1, LIMIT - 1, LIMIT]:
        checked("round", (a,), rounded(a))
    rng = random.Random(protocol["random_seed"])
    for _ in range(protocol["random_mac_cases"]):
        w, x = rng.randint(-Q, Q), rng.randint(-Q, Q)
        product = w * x
        a = rng.randint(max(-LIMIT, -LIMIT - product), min(LIMIT, LIMIT - product))
        checked("mac", (a, w, x), a + product)
    for _ in range(protocol["random_round_cases"]):
        a = rng.randint(-LIMIT, LIMIT)
        checked("round", (a,), rounded(a))

    for case in range(protocol["dense_matrix_cases"] + protocol["sparse_boundary_matrix_cases"]):
        dense = case < protocol["dense_matrix_cases"]
        x = [rng.randint(-Q, Q) for _ in range(32)] if dense else [edge[(j + case) % len(edge)] for j in range(32)]
        weights, biases = [], []
        for row in range(32):
            if dense:
                cuts = sorted([0, Q] + [rng.randrange(Q + 1) for _ in range(32)])
                parts = [(cuts[i + 1] - cuts[i]) * rng.choice([-1, 1]) for i in range(33)]
                w, b = parts[:32], parts[32]
            else:
                w, b = [0] * 32, 0
                choice = case - protocol["dense_matrix_cases"]
                if choice < 2:
                    w[row] = Q if choice == 0 else -Q
                elif choice < 4:
                    b = Q if choice == 2 else -Q
                else:
                    w[row], b, x[row] = (1 if choice == 4 else -1), row % 4 - 2, Q // 2
            assert abs(b) + sum(map(abs, w)) <= Q
            weights.append(w)
            biases.append(b)
        expected = [rounded(b * Q + sum(wj * xj for wj, xj in zip(w, x))) for w, b in zip(weights, biases)]
        actual = []
        for row, b in zip(weights, biases):
            a = checked("bias", (b,), b * Q, retain=False)
            for w, v in zip(row, x):
                a = checked("mac", (a, w, v), a + w * v, retain=False)
            actual.append(checked("round", (a,), rounded(a), retain=False))
        assert actual == expected and all(abs(v) <= Q for v in actual)
        evidence["matrices"].append({"case": case, "dense": dense, "weights": weights,
                                    "bias": biases, "input": x, "actual": actual, "expected": expected})
    invalid = [("bias", [Q + 1]), ("bias", [-Q - 1]), ("bias", [-(1 << 63)]),
               ("mac", [LIMIT + 1, 0, 0]), ("mac", [-LIMIT - 1, 0, 0]),
               ("mac", [0, Q + 1, 0]), ("mac", [0, 0, -Q - 1]),
               ("mac", [LIMIT, 1, 1]), ("mac", [-LIMIT, -1, 1]),
               ("round", [LIMIT + 1]), ("round", [-LIMIT - 1]), ("round", [-(1 << 63)])]
    assert len(invalid) == protocol["invalid_subprocesses"]
    for name, args in invalid:
        script = ("import ctypes,resource,sys;resource.setrlimit(resource.RLIMIT_CORE,(0,0));"
                  "f=getattr(ctypes.CDLL(sys.argv[1]),'q24_affine_'+sys.argv[2]);"
                  "a=[int(x)&((1<<64)-1) for x in sys.argv[3:]];"
                  "f.argtypes=[ctypes.c_uint64]*len(a);f.restype=ctypes.c_uint64;f(*a)")
        child = subprocess.run([sys.executable, "-B", "-c", script, str(image.resolve()), name, *map(str, args)],
                               capture_output=True, timeout=10)
        row = {"export": name, "args": args, "returncode": child.returncode,
               "stdout": child.stdout.decode(errors="replace"), "stderr": child.stderr.decode(errors="replace")}
        evidence["guard_children"].append(row)
        if child.returncode != protocol["required_invalid_returncode"]:
            (output / "FAILURE.json").write_text(json.dumps(row, indent=2) + "\n")
            raise AssertionError(row)
    wall, parent_cpu = time.monotonic() - started, time.process_time() - cpu
    after = compiler_identity(compiler)
    assert before == after and frozen == {name: sha(source / name) for name in frozen}
    raw = (json.dumps(evidence, sort_keys=True, separators=(",", ":")) + "\n").encode()
    (output / "EVIDENCE.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    result = {"schema": "hepta.hcsn.numeric-affine-q24.native-result.v1", "passed": True,
              "compiler_before": before, "compiler_after": after, "compiler_modules": modules,
              "source_sha256": frozen, "sources_unchanged": True, "image_sha256": sha(image),
              "image_bytes": image.stat().st_size, "build_sha256": sha(output / "build.json"),
              "core_sha256": sha(output / "core.json"), "boundary_mac_cases": boundary_macs,
              "primitive_cases_retained": len(evidence["primitive_cases"]), "matrix_cases": len(evidence["matrices"]),
              "matrix_output_values": 32 * len(evidence["matrices"]), "native_calls_by_export": calls,
              "successful_native_calls": sum(calls.values()), "guard_children": evidence["guard_children"],
              "native_call_trace_sha256": trace.hexdigest(), "evidence_uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
              "evidence_sha256": sha(output / "EVIDENCE.json.gz"), "max_integer_error": 0,
              "compile_wall_seconds": compile_wall, "qualification_wall_seconds": wall,
              "qualification_parent_cpu_seconds": parent_cpu,
              "peak_parent_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "python": sys.version, "platform": platform.platform(), "host_work": protocol["host_work"],
              "not_established": protocol["not_established"], "scientific_model_forward_calls": 0}
    (output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.compiler, args.output)
