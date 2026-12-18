"""Execute bounded HIA state kernels and the original vector plasticity body.

Linux x86-64 qualification only. Python hosts compilation, FFI and the independent
rational oracle; GNU ld links actual HIA machine objects. No serving owner changes.
"""
import argparse
import ctypes
from fractions import Fraction
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys

Q, H, E, REJECT = 1 << 24, 8 << 24, 4 << 24, -(1 << 63)
HERE = Path(__file__).resolve().parent
HEPTA_COMMIT = "1f42d962952a9ab76ac9d09be453d074e587b7fb"
PLASTICITY_COMMIT = "14b02a5e9d65289e72355922381f9acd878b9716"
PLASTICITY_SOURCE = "research/cell_rsi_20261213/hia/plasticity_q24.hepta"
PLASTICITY_SHA256 = "66d08c9b88ae467187dd409b9c6c7e87722721fdbe3aaed089ee765a4f4fe2c1"
BRIDGE = """
fn plasticity_probe(buf:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(buf:mutbuf)
  result:u64 = call(buf) {"function":"plasticity_step"}
  status:u32 = int.cast(result) {"mode":"wrap"}
  ret(status)
end
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, timeout=30).stdout


def reference(name, args):
    """Exact Fraction rounding is independent of the HIA quotient/parity code."""
    if name == "cell_eligibility":
        old, pre, post, decay = args
        if not (-E <= old <= E and -H <= pre <= H and 0 <= post <= H and 0 <= decay <= Q):
            return REJECT
        raw = round(Fraction(decay * old, Q)) + round(Fraction(pre * post, Q))
        return max(-E, min(E, raw))
    theta, activity, target, rate, lo, hi = args
    if not (-H <= lo <= theta <= hi <= H and 0 <= activity <= Q
            and 0 <= target <= Q and 0 <= rate <= Q):
        return REJECT
    raw = theta + round(Fraction(rate * (activity - target), Q))
    return max(lo, min(hi, raw))


def scalar_cases(rng):
    for old, pre, post, decay in itertools.product(
            [-E, -Q, -3, -1, 0, 1, 3, Q, E], [-H, -1, 0, 1, H],
            [0, 1, Q // 2, Q, H], [0, 1, Q // 2, Q]):
        yield "cell_eligibility", (old, pre, post, decay)
    for theta, activity, target, rate in itertools.product(
            [-H, -Q, 0, Q, H], [0, 1, Q // 2, Q], [0, Q // 2, Q], [0, 1, Q // 2, Q]):
        yield "cell_homeostasis", (theta, activity, target, rate, -H, H)
    for _ in range(1000):
        yield "cell_eligibility", (rng.randint(-E, E), rng.randint(-H, H),
                                   rng.randint(0, H), rng.randint(0, Q))
        lo, hi = sorted((rng.randint(-H, H), rng.randint(-H, H)))
        yield "cell_homeostasis", (rng.randint(lo, hi), rng.randint(0, Q),
                                   rng.randint(0, Q), rng.randint(0, Q), lo, hi)
    for name, base, bounds in [
            ("cell_eligibility", [0, 0, 0, Q], [(-E, E), (-H, H), (0, H), (0, Q)]),
            ("cell_homeostasis", [0, 0, 0, Q, -H, H],
             [(-H, H), (0, Q), (0, Q), (0, Q), (-H, 0), (0, H)])]:
        for index, (lo, hi) in enumerate(bounds):
            for value in (lo - 1, hi + 1, REJECT, (1 << 63) - 1):
                args = base.copy()
                args[index] = value
                yield name, tuple(args)


def frame(rows, lr, cap, total):
    return struct.pack("<8Q", 1, len(rows), lr, cap, total, 0, 111, 222) + b"".join(
        struct.pack("<3q", e, m, 333) for e, m in rows)


def frame_reference(raw):
    _, n, lr, cap, total, _, _, _ = struct.unpack_from("<8Q", raw)
    deltas, clips = [], 0
    for index in range(n):
        e, m, _ = struct.unpack_from("<3q", raw, 64 + 24 * index)
        delta = round(Fraction(round(Fraction(lr * m, Q)) * e, Q))
        clipped = max(-cap, min(cap, delta))
        deltas.append(clipped)
        clips += clipped != delta
    norm = sum(abs(x) for x in deltas)
    if norm > total:
        deltas = [int(Fraction(x * total, norm)) for x in deltas]
        clips += 1
    out = bytearray(raw)
    struct.pack_into("<2Q", out, 48, clips, norm)
    for index, value in enumerate(deltas):
        struct.pack_into("<q", out, 80 + 24 * index, value)
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--plasticity-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.hepta_root.resolve(), args.output.resolve()
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 required")
    require(git(root, "rev-parse", "HEAD").decode().strip() == HEPTA_COMMIT, "toolchain commit mismatch")
    require(not git(root, "status", "--porcelain", "--untracked-files=no"), "dirty toolchain")
    original = args.plasticity_source.read_bytes()
    require(sha(original) == PLASTICITY_SHA256, "original vector source mismatch")
    require(not any(k.startswith("HEPTA_HIA_") for k in __import__("os").environ), "native helper selection must be absent")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.cell.state-plasticity-qualification.v1", "status": "STARTED",
              "hepta_commit": HEPTA_COMMIT, "plasticity_commit": PLASTICITY_COMMIT,
              "plasticity_source": PLASTICITY_SOURCE, "plasticity_sha256": sha(original),
              "state_source_sha256": sha((HERE / "state_q24.hepta").read_bytes()),
              "driver_sha256": sha(Path(__file__).read_bytes()), "seed": 20261214,
              "host": {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version()},
              "claims": {"native_numeric_execution": False, "hosted_compiler": True,
                         "selfhost_compiler": False, "whole_cell": False,
                         "production_adoption": False, "learning_benefit": False, "RSI": False}}
    def save():
        (output / "RESULT.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    save()
    try:
        sys.path.insert(0, str(root))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        from hepta.hia_program import verify_program
        source = (HERE / "state_q24.hepta").read_bytes()
        state = assemble_program(source)
        # Preserve every original function byte. Only the old slot export is
        # replaced by an explicit current borrowed-byte/u32 adapter.
        line = b"exports(plasticity_step)\n"
        require(original.count(line) == 1, "unexpected original export")
        adapted = original.replace(line, b"", 1) + BRIDGE.encode()
        vector = assemble_program(adapted)
        (output / "vector_original.hepta").write_bytes(original)
        (output / "vector_adapted.hepta").write_bytes(adapted)
        report["adapted_sha256"] = sha(adapted)
        report["builds"] = {}
        for name, program, options in [("state", state, {}), ("vector", vector,
                {"foreign_buffer_exports": (("plasticity_probe", 6208),)})]:
            for kind, suffix in [("object", "o"), ("shared", "so")]:
                report["builds"][name + "." + kind] = build_core(
                    program, output / (name + "." + suffix), backend="native", kind=kind, **options)
        libraries = {key: ctypes.CDLL(str(output / (key + ".so"))) for key in ("state", "vector")}
        funcs = {}
        for name, arity in [("cell_eligibility", 4), ("cell_homeostasis", 6)]:
            funcs[name] = getattr(libraries["state"], name)
            funcs[name].argtypes, funcs[name].restype = [ctypes.c_int64] * arity, ctypes.c_int64
        vector_fn = libraries["vector"].plasticity_probe
        vector_fn.argtypes, vector_fn.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64
        records, counts = [], {"scalar_valid": 0, "scalar_rejected": 0, "vector_valid": 0, "vector_rejected": 0}
        def check(name, values):
            expected = reference(name, values)
            pair = [funcs[name](*values) for _ in range(2)]
            require(pair == [expected, expected], f"scalar mismatch {name}: {values} -> {pair}, expected {expected}")
            counts["scalar_rejected" if expected == REJECT else "scalar_valid"] += 1
            records.append([name, values, pair[0]])
            return pair[0]
        def check_frame(raw, valid=True):
            expected = frame_reference(raw) if valid else raw
            observed = []
            for _ in range(2):
                buffer = ctypes.create_string_buffer(b"A" + raw + b"Z")
                status = vector_fn(ctypes.addressof(buffer) + 1, len(raw))
                require(buffer.raw[0:1] == b"A" and buffer.raw[-2:-1] == b"Z", "frame canary changed")
                observed.append((status, buffer.raw[1:1 + len(raw)]))
            require(observed[0] == observed[1] and observed[0][1] == expected
                    and ((observed[0][0] == 0) if valid else (observed[0][0] != 0)), "vector mismatch")
            counts["vector_valid" if valid else "vector_rejected"] += 1
            records.append(["vector", raw.hex(), observed[0][0], observed[0][1].hex()])
        rng = random.Random(report["seed"])
        for name, values in scalar_cases(rng):
            check(name, values)
        # New integration: actual state outputs feed the retained vector HIA,
        # with one synapse so the eligibility clamp equals scalar L1 projection.
        for sequence in range(16):
            eligibility, theta = 0, 0
            for step in range(128):
                drive = rng.randint(-H, H)
                post = max(0, min(H, drive - theta))
                eligibility = check("cell_eligibility", (eligibility, drive, post, Q - Q // 8))
                theta = check("cell_homeostasis", (theta, Q if post else 0, Q // 4, Q // 32, -Q, Q))
                check_frame(frame([(eligibility, rng.randint(-Q, Q))], Q // 16, Q, Q))
        for n in (1, 7, 256):
            check_frame(frame([(E * (-1 if i % 2 else 1), Q) for i in range(n)], Q, E, Q))
        for e, m, lr in [(E, 0, Q), (E, Q, 0), (0, Q, Q)]:
            check_frame(frame([(e, m)], lr, E, E))
        raw = frame([(Q, Q)], Q, E, E)
        for bad in (raw[:63], raw[:-1], raw + b"x", b"x" * 6209):
            check_frame(bad, False)
        for offset, value in ((0, 2), (8, 257), (16, Q + 1), (40, 1), (64, E + 1), (72, Q + 1)):
            bad = bytearray(raw)
            struct.pack_into("<Q", bad, offset, value)
            check_frame(bytes(bad), False)
        refusals = 0
        for bad in (source.replace(b"int.mul.checked", b"int.unregistered", 1),
                    source.replace(b"product:i64", b"product:bool", 1), original):
            try:
                assemble_program(bad)
            except ValueError:
                refusals += 1
            else:
                raise ValueError("invalid or incompatible source accepted")
        require(verify_program(state).canonical_bytes == state.canonical_bytes, "Core changed")
        require(not git(root, "status", "--porcelain", "--untracked-files=no"), "toolchain changed")
        require(git(root, "rev-parse", "HEAD").decode().strip() == HEPTA_COMMIT, "toolchain head changed")
        corpus = ("\n".join(json.dumps(row, separators=(",", ":")) for row in records) + "\n").encode()
        (output / "CASES.jsonl.gz").write_bytes(gzip.compress(corpus, mtime=0))
        for name, receipt in report["builds"].items():
            require(sha(Path(receipt["output"]).read_bytes()) == receipt["artifact_sha256"], "artifact changed")
        report.update(status="PASS_FINITE_STATE_PLASTICITY_CHAIN", counts=counts,
                      native_calls=2 * len(records), source_refusals=refusals,
                      sequences=16, steps_per_sequence=128, cases_sha256=sha(corpus))
        report["claims"]["native_numeric_execution"] = True
    except Exception as error:
        report.update(status="FAILED", error=str(error))
        save()
        raise
    save()
    print(json.dumps({key: report[key] for key in ("status", "counts", "native_calls", "source_refusals")}))


if __name__ == "__main__":
    main()
