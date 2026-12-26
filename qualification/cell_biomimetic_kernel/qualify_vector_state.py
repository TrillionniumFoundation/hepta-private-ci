"""Finite native vector-state arithmetic qualification, without adoption authority."""

import argparse
import ctypes
from fractions import Fraction
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
Q, H, E, MAX_BYTES = 1 << 24, 8 << 24, 4 << 24, 8256
MAGIC = int.from_bytes(b"HVEQ24V1", "little")
HEPTA_COMMIT = "1f42d962952a9ab76ac9d09be453d074e587b7fb"
SPARSE_COMMIT = "7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6"
SPARSE_PATH = "codex-rs/hepta-neuron/src/sparse.rs"
SPARSE_SHA256 = "c6784f36825e0376d7e6a105ec47ba88de3d42fc0c757d568d245f99d408042d"
PRESERVED = {
    "state_q24.hepta": "abba524371dc4cb59b939b4fae9449b15001ba463eb1976aeb80abdff046c977",
    "qualify.py": "492801fdd00ae45bb9dc6a8ad09f6bd86df0e19a202cecb0f3db53b3129dfbeb",
    "README.md": "0d01f3e9fc788df495c54da1d2b43f5816cb5d956e4761ee94ecadc27ae774c7",
    "evidence/MANIFEST.json": "8fb1b5812da48434f80f2c097b50b5042a2671dcb0751c8a517165fa86f5e55e",
    "evidence/native_run_01.tar.gz": "7f4cd7b146a658b372c75047e49509174a837c508c1647301249301a6ced75f1",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          env=dict(os.environ, GIT_NO_LAZY_FETCH="1"), timeout=30).stdout


def preserved():
    observed = {name: sha((HERE / name).read_bytes()) for name in PRESERVED}
    require(observed == PRESERVED, "existing scalar/plasticity evidence changed")
    return observed


def frame(rows, decay):
    return struct.pack("<8Q", MAGIC, 1, len(rows), decay, 0, 0, 111, 222) + b"".join(
        struct.pack("<4q", old, drive, activation, 0x1234567890ABCDEF)
        for old, drive, activation in rows)


def reference(raw):
    """Independent exact oracle: Fraction RNE and Fraction-to-int truncation."""
    if not 64 <= len(raw) <= MAX_BYTES:
        return None
    magic, version, n, decay, r0, r1, _, _ = struct.unpack_from("<8Q", raw)
    if (magic != MAGIC or version != 1 or not 1 <= n <= 256 or decay > Q
            or r0 or r1 or len(raw) != 64 + 32 * n):
        return None
    rows = [struct.unpack_from("<4q", raw, 64 + 32 * i)[:3] for i in range(n)]
    if (any(not (-E <= old <= E and -H <= drive <= H and 0 <= activation <= H)
            for old, drive, activation in rows) or sum(abs(row[0]) for row in rows) > E):
        return None
    updated = [round(Fraction(decay * old, Q)) + round(Fraction(drive * activation, Q))
               for old, drive, activation in rows]
    norm = sum(abs(value) for value in updated)
    projected = norm > E
    if projected:
        updated = [int(Fraction(value * E, norm)) for value in updated]
    output = bytearray(raw)
    struct.pack_into("<2Q", output, 48, norm, int(projected))
    for i, value in enumerate(updated):
        struct.pack_into("<q", output, 88 + 32 * i, value)
    return bytes(output), updated, projected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, default=HERE.parent.parent)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.hepta_root.resolve(), args.output.resolve()
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 required")
    require(git(root, "rev-parse", "HEAD").decode().strip() == HEPTA_COMMIT, "compiler pin mismatch")
    require(not git(root, "status", "--porcelain", "--untracked-files=no"), "dirty compiler")
    require(not any(k.startswith("HEPTA_HIA_") for k in os.environ), "inherited native helper selection")
    sparse = git(args.repository_root, "show", SPARSE_COMMIT + ":" + SPARSE_PATH)
    require(sha(sparse) == SPARSE_SHA256, "canonical sparse source mismatch")
    old_hashes = preserved()
    output.mkdir(parents=True, exist_ok=False)
    source = (HERE / "vector_state_q24.hepta").read_bytes()
    report = {"schema": "hepta.cell.vector-state-qualification.v1", "status": "STARTED",
              "hepta_commit": HEPTA_COMMIT, "sparse_commit": SPARSE_COMMIT,
              "sparse_path": SPARSE_PATH, "sparse_sha256": sha(sparse), "source_sha256": sha(source),
              "driver_sha256": sha(Path(__file__).read_bytes()), "preserved_scalar_files": old_hashes,
              "seed": 20261214, "host": {"system": platform.system(), "machine": platform.machine(),
                                         "python": platform.python_version()},
              "claims": {"native_numeric_execution": False, "hosted_compiler": True,
                         "selfhost_compiler": False, "whole_sparse_tick": False, "persistence": False,
                         "live_RX_identity": False, "production_adoption": False,
                         "credit_causality": False, "learning_benefit": False, "RSI": False}}
    def save():
        (output / "RESULT.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    save()
    try:
        sys.path.insert(0, str(root))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        from hepta.hia_program import verify_program
        program = assemble_program(source)
        report["builds"] = {}
        for kind, suffix in [("object", "o"), ("shared", "so")]:
            report["builds"][kind] = build_core(program, output / ("vector_state." + suffix),
                backend="native", kind=kind, foreign_buffer_exports=(("cell_eligibility_vector", MAX_BYTES),))
        library = ctypes.CDLL(str(output / "vector_state.so"))
        function = library.cell_eligibility_vector
        function.argtypes, function.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64
        records, widths = [], set()
        counts = {"valid_frames": 0, "rejected_frames": 0, "projected_frames": 0,
                  "abi_rejections": 0, "core_rejections": 0}
        def check(raw, label, reject=False):
            expected = reference(raw)
            require((expected is None) == reject, "fixture validity mismatch: " + label)
            observed = []
            for _ in range(2):
                buffer = ctypes.create_string_buffer(b"A" + raw + b"Z")
                status = function(ctypes.addressof(buffer) + 1, len(raw))
                require(buffer.raw[:1] == b"A" and buffer.raw[-2:-1] == b"Z", "canary changed")
                observed.append((status, buffer.raw[1:1 + len(raw)]))
            require(observed[0] == observed[1], "nondeterminism: " + label)
            status, actual = observed[0]
            require(actual == (raw if reject else expected[0]), "byte difference: " + label)
            require((status != 0) if reject else (status == 0), "status difference: " + label)
            counts["rejected_frames" if reject else "valid_frames"] += 1
            records.append([label, raw.hex(), status, actual.hex()])
            if reject:
                counts["abi_rejections" if status >> 32 else "core_rejections"] += 1
                return None
            n = struct.unpack_from("<Q", raw, 16)[0]
            result = [struct.unpack_from("<q", actual, 88 + 32 * i)[0] for i in range(n)]
            require(sum(abs(value) for value in result) <= E, "L1 bound exceeded")
            widths.add(n)
            counts["projected_frames"] += int(expected[2])
            return result
        rng = random.Random(report["seed"])
        for n in range(1, 257):
            check(frame([(0, H if i % 2 else -H, H) for i in range(n)], Q), f"width:{n}")
        for sign in (-1, 1):
            for total in (E - 1, E, E + 1):
                check(frame([(0, sign * total, Q)], Q), f"one-boundary:{sign}:{total}")
                check(frame([(0, sign * (total // 3), Q), (0, -sign * (total - total // 3), Q)], Q),
                      f"radial-boundary:{sign}:{total}")
            check(frame([(sign * E, sign * H, H)], Q), f"largest-product:{sign}")
        for decay in (Q // 2 - 1, Q // 2, Q // 2 + 1):
            for post in (Q // 2 - 1, Q // 2, Q // 2 + 1):
                check(frame([(v, v, post) for v in (1, 3, -1, -3)], decay), f"RNE:{decay}:{post}")
        for n in (1, 2, 5, 7, 31, 256):
            for decay in (0, 1, Q // 2, Q - 1, Q):
                check(frame([(E // n * (-1 if i % 2 else 1), H, 0) for i in range(n)], decay),
                      f"decay-zero-activation:{n}:{decay}")
                check(frame([(0, 0, H)] * n, decay), f"zero-drive:{n}:{decay}")
        for trial in range(64):
            n = rng.randint(1, 256)
            old = [rng.randint(-E, E) for _ in range(n)]
            norm = sum(abs(value) for value in old)
            if norm > E:
                old = [int(Fraction(value * E, norm)) for value in old]
            rows = [(value, rng.randint(-H, H), rng.randint(0, H)) for value in old]
            decay = rng.randint(0, Q)
            result = check(frame(rows, decay), f"random:{trial}")
            if trial % 8 == 0:
                require(check(frame(rows[::-1], decay), f"reversed:{trial}") == result[::-1], "permutation mismatch")
        history_widths = (1, 2, 5, 7, 31, 64, 127, 256)
        for sequence in range(16):
            n = history_widths[sequence % len(history_widths)]
            old = [0] * n
            for step in range(64):
                rows = [(value, rng.randint(-H, H), rng.randint(0, H) if rng.randrange(5) == 0 else 0)
                        for value in old]
                decay = (Q, Q - 1, Q // 2, Q - Q // 8, Q)[step % 5]
                old = check(frame(rows, decay), f"history:{sequence}:{step}")
        raw = frame([(0, 0, 0)], Q)
        for index, bad in enumerate((b"", raw[:63], raw[:-1], raw + b"x", b"x" * (MAX_BYTES + 1))):
            check(bad, f"bad-length:{index}", True)
        for offset, value in ((0, 0), (8, 0), (8, 2), (16, 0), (16, 257), (16, 2**64 - 1),
                              (24, Q + 1), (24, 2**64 - 1), (32, 1), (40, 1)):
            bad = bytearray(raw)
            struct.pack_into("<Q", bad, offset, value)
            check(bytes(bad), f"bad-header:{offset}:{value}", True)
        for column, bounds in enumerate(((-E, E), (-H, H), (0, H))):
            for value in (bounds[0] - 1, bounds[1] + 1, -(1 << 63), (1 << 63) - 1):
                rows = [[0, 0, 0] for _ in range(256)]
                rows[-1][column] = value
                check(frame(rows, Q), f"late-bad-value:{column}:{value}", True)
        for rows in ([(E, 0, 0), (E, 0, 0)], [(E // 2, 0, 0), (-E // 2 - 1, 0, 0)]):
            check(frame(rows, Q), "bad-prior-global-L1", True)
        refusals = 0
        for bad in (source.replace(b"int.mul.checked", b"int.unregistered", 1),
                    source.replace(b"raw:i64 = int.add.checked", b"raw:bool = int.add.checked", 1)):
            try:
                assemble_program(bad)
            except ValueError:
                refusals += 1
            else:
                raise ValueError("corrupt source accepted")
        require(verify_program(program).canonical_bytes == program.canonical_bytes, "Core changed")
        require(preserved() == old_hashes, "previous evidence changed during run")
        require(git(root, "rev-parse", "HEAD").decode().strip() == HEPTA_COMMIT, "compiler HEAD changed")
        require(not git(root, "status", "--porcelain", "--untracked-files=no"), "compiler changed")
        corpus = ("\n".join(json.dumps(row, separators=(",", ":")) for row in records) + "\n").encode()
        (output / "CASES.jsonl.gz").write_bytes(gzip.compress(corpus, mtime=0))
        for name in ("vector_state_q24.hepta", "qualify_vector_state.py", "VECTOR_STATE.md"):
            (output / name).write_bytes((HERE / name).read_bytes())
        (output / "sparse_pinned.rs").write_bytes(sparse)
        for receipt in report["builds"].values():
            require(sha(Path(receipt["output"]).read_bytes()) == receipt["artifact_sha256"], "artifact changed")
        report.update(status="PASS_CANONICAL_VECTOR_ELIGIBILITY_ARITHMETIC", counts=counts,
                      native_calls=2 * len(records), source_refusals=refusals, tested_widths=sorted(widths),
                      histories=16, steps_per_history=64, max_absolute_integer_error=0, cases_sha256=sha(corpus))
        report["claims"]["native_numeric_execution"] = True
    except Exception as error:
        report.update(status="FAILED", error=str(error))
        save()
        raise
    save()
    print(json.dumps({key: report[key] for key in ("status", "counts", "native_calls", "source_refusals")}))


if __name__ == "__main__":
    main()
