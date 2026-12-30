"""Native Q24 linear inference qualification and retained-data engineering regression."""

import argparse
import ctypes
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import random
import shutil
import struct
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
Q, W, X, MAX_BYTES = 1 << 24, 8 << 24, 4 << 24, 4160
MAGIC = int.from_bytes(b"HIFQ24V1", "little")
COMPILER = "1f42d962952a9ab76ac9d09be453d074e587b7fb"
ARCHIVE = "e0af1ac22eedf672c58605ce52a8a843663a5b0f0c72a513f4f8446aa52df30a"
MEMBERS = {
    "formal/run/NATIVE_CANDIDATE.npz": "ac06c9a5e12ac4ce6f65d63cbc2f6fcbc452efa89979e14145bac5b1c073c264",
    "formal/run/CONFIRMATION_RAW.npz": "a7effca84e678c96628c0a75a85dfc09f9250006bfcd83a1de82961d3d8ab60e",
}
PARAMETERS = [12631769, 16455633, -34226729, 7916317, -970537]
SOURCES = ("linear_q24.hepta", "qualify.py", "PROTOCOL.md", "README.md")
SEED = 20261214


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          env=dict(os.environ, GIT_NO_LAZY_FETCH="1"), timeout=30).stdout


def specification():
    return {"schema": "hepta.cell.native-inference-protocol.v1", "compiler_commit": COMPILER,
            "sources": {name: sha((HERE / name).read_bytes()) for name in SOURCES},
            "archive_sha256": ARCHIVE, "members": MEMBERS, "parameters_q24": PARAMETERS,
            "seed": SEED, "widths": [1, 256], "calls_per_case": 2, "retained_rows": 4096,
            "numeric_cases": 397, "expected_formal_native_calls": 8986,
            "new_holdout": False, "RSI": False, "production_adoption": False}


def frame(rows):
    return struct.pack("<8Q", MAGIC, 1, len(rows), 0, 111, 222, 333, 0) + b"".join(
        struct.pack("<2q", weight, feature) for weight, feature in rows)


def reference(raw):
    """Independent exact Fraction oracle, including signed half-even rounding."""
    if not 64 <= len(raw) <= MAX_BYTES:
        return None
    magic, version, n, reserved0, _, _, _, reserved1 = struct.unpack_from("<8Q", raw)
    if (magic != MAGIC or version != 1 or not 1 <= n <= 256 or reserved0 or reserved1
            or len(raw) != 64 + 16 * n):
        return None
    rows = [struct.unpack_from("<2q", raw, 64 + 16 * i) for i in range(n)]
    if any(not (-W <= weight <= W and -X <= feature <= X) for weight, feature in rows):
        return None
    total = sum((Fraction(weight, Q) * Fraction(feature, Q) for weight, feature in rows), Fraction())
    accumulator = total * Q * Q
    require(accumulator.denominator == 1 and abs(accumulator) <= 1 << 61, "oracle bound failed")
    result = (int(accumulator), round(total * Q), int(total > 0))
    output = bytearray(raw)
    struct.pack_into("<2qQ", output, 32, *result)
    return bytes(output), result


def corpus():
    cases = []
    for n in range(1, 257):
        cases.append((f"width:{n}", frame([(W if i % 2 else -W, X if i % 3 else -X)
                                         for i in range(n)]), False))
    for sign in (-1, 1):
        cases.append((f"max-sum:{sign}", frame([(sign * W, X)] * 256), False))
        for value in (1, Q // 2 - 1, Q // 2, Q // 2 + 1):
            cases.append((f"tiny-margin:{sign}:{value}", frame([(1, sign * value)]), False))
        for k in range(4):
            for delta in (-1, 0, 1):
                value = sign * (k * Q + Q // 2 + delta)
                cases.append((f"half-even:{sign}:{k}:{delta}", frame([(1, value)]), False))
        cases.append((f"cancellation:{sign}", frame([(W, X), (-W, X), (sign, 1)]), False))
    cases.append(("exact-tie", frame([(W, X), (-W, X)]), False))
    cases.append(("zero-weights", frame([(0, X)] * 256), False))
    cases.append(("zero-features", frame([(W, 0)] * 256), False))
    rng = random.Random(SEED)
    for index in range(64):
        rows = [(rng.randint(-W, W), rng.randint(-X, X)) for _ in range(rng.randint(1, 256))]
        cases.append((f"seeded:{index}", frame(rows), False))
        if index % 8 == 0:
            cases.append((f"reverse:{index}", frame(rows[::-1]), False))
    raw = frame([(Q, Q)])
    placeholders = bytearray(raw)
    struct.pack_into("<3Q", placeholders, 32, 2**63, 2**64 - 1, 2**64 - 1)
    cases.append(("unconstrained-output-slots", bytes(placeholders), False))
    for index, bad in enumerate((b"", raw[:63], raw[:-1], raw + b"x", b"x" * (MAX_BYTES + 1))):
        cases.append((f"bad-length:{index}", bad, True))
    for offset, value in ((0, 0), (8, 0), (8, 2), (16, 0), (16, 257),
                          (16, 2**64 - 1), (24, 1), (56, 2**64 - 1)):
        bad = bytearray(raw)
        struct.pack_into("<Q", bad, offset, value)
        cases.append((f"bad-header:{offset}:{value}", bytes(bad), True))
    for coordinate, bound in ((0, W), (1, X)):
        for position in (0, 255):
            for value in (-bound - 1, bound + 1, -(1 << 63), (1 << 63) - 1):
                rows = [[Q, Q] for _ in range(256)]
                rows[position][coordinate] = value
                cases.append((f"bad-row:{position}:{coordinate}:{value}", frame(rows), True))
    return cases


def smoke_corpus():
    rows = [[(Q, Q)], [(-Q, Q)], [(0, Q)], [(1, 1)], [(1, -1)],
            [(1, 3 * Q // 2)], [(1, Q // 2)]]
    cases = [(f"development:{i}", frame(row), False) for i, row in enumerate(rows)]
    cases.append(("development:late-invalid", frame([(Q, Q)] * 255 + [(W + 1, Q)]), True))
    return cases


def retained(path):
    import numpy as np
    raw = path.read_bytes()
    require(sha(raw) == ARCHIVE, "retained archive hash mismatch")
    contents = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as stream:
        entries = stream.getmembers()
        for name, digest in MEMBERS.items():
            selected = [entry for entry in entries if entry.name == name]
            require(len(selected) == 1 and selected[0].isfile(), "retained member shape mismatch")
            contents[name] = stream.extractfile(selected[0]).read()
            require(sha(contents[name]) == digest, "retained member hash mismatch: " + name)
    with np.load(io.BytesIO(contents["formal/run/NATIVE_CANDIDATE.npz"]), allow_pickle=False) as data:
        theta = data["parameters_q24"]
        require(theta.dtype == np.dtype("int64") and theta.shape == (5,) and
                theta.tolist() == PARAMETERS, "retained candidate differs")
    with np.load(io.BytesIO(contents["formal/run/CONFIRMATION_RAW.npz"]), allow_pickle=False) as data:
        cue, goals, decisions = data["cue"].copy(), data["goal"].copy(), data["decision_native"].copy()
    require(cue.dtype == np.dtype("float64") and cue.shape == (4096, 4) and
            np.isfinite(cue).all() and np.abs(cue).max() <= 4, "retained cue contract differs")
    require(goals.shape == decisions.shape == (4096,) and goals.dtype == decisions.dtype == np.dtype("int64")
            and np.isin(goals, (0, 1)).all() and np.isin(decisions, (0, 1)).all(), "retained labels differ")
    return cue, goals, decisions, {"archive_sha256": ARCHIVE, "member_sha256": MEMBERS,
        "parameters_q24": PARAMETERS, "parameters_bytes_sha256": sha(theta.tobytes()),
        "cue_bytes_sha256": sha(cue.tobytes()), "goal_bytes_sha256": sha(goals.tobytes()),
        "decision_bytes_sha256": sha(decisions.tobytes()), "numpy_version": np.__version__}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--protocol-only", action="store_true")
    mode.add_argument("--development-smoke", action="store_true")
    mode.add_argument("--frozen-manifest", type=Path)
    parser.add_argument("--hepta-root", type=Path)
    parser.add_argument("--retained-archive", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.cell.native-inference-qualification.v1", "status": "STARTED",
              "host_clock_started_utc": datetime.now(timezone.utc).isoformat(),
              "mode": "protocol" if args.protocol_only else "development" if args.development_smoke else "formal",
              "native_calls_started": 0, "native_calls_completed": 0,
              "counts": {"numeric_cases": 0, "retained_cases": 0, "accepted": 0, "rejected": 0,
                         "abi_rejections": 0, "core_rejections": 0},
              "claims": {"native_numeric_execution": False, "hosted_compiler": True,
                         "selfhost_compiler": False, "production_adoption": False,
                         "new_holdout": False, "new_training": False, "RSI": False}}
    cases_path = output / "CASES.jsonl"
    try:
        write_json(output / "REPORT.json", report)
        spec = specification()
        report["specification"] = spec
        for name in SOURCES:
            (output / name).write_bytes((HERE / name).read_bytes())
        if args.protocol_only:
            write_json(output / "PROTOCOL_MANIFEST.json", spec)
            report["status"] = "PROTOCOL_ONLY_NO_NATIVE_EXECUTION"
            return
        require(args.hepta_root is not None, "--hepta-root is required for native execution")
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 required")
        root = args.hepta_root.resolve()
        require(git(root, "rev-parse", "HEAD").decode().strip() == COMPILER, "compiler pin mismatch")
        require(not git(root, "status", "--porcelain", "--untracked-files=no"), "dirty compiler")
        require(not any(key.startswith("HEPTA_HIA_") for key in os.environ), "inherited compiler helper selection")
        if args.frozen_manifest:
            frozen = args.frozen_manifest.read_bytes()
            require(json.loads(frozen) == spec, "frozen protocol/source mismatch")
            require(args.retained_archive is not None, "--retained-archive required for formal regression")
            report["frozen_manifest_sha256"] = sha(frozen)
        executable = Path(sys.executable).resolve()
        linker = Path(shutil.which("ld") or "")
        require(linker.is_file(), "GNU ld is required")
        report["host"] = {"system": platform.system(), "machine": platform.machine(),
            "python": platform.python_version(), "python_executable_sha256": sha(executable.read_bytes()),
            "linker_path": str(linker), "linker_sha256": sha(linker.read_bytes()),
            "linker_version": subprocess.run([str(linker), "--version"], check=True, capture_output=True,
                                              text=True, timeout=10).stdout.splitlines()[0]}
        report["repository_commit"] = git(HERE.parents[1], "rev-parse", "HEAD").decode().strip()
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(output / "unused-cold-cache")
        sys.path.insert(0, str(root))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        from hepta.hia_program import verify_program
        source = (HERE / "linear_q24.hepta").read_bytes()
        program = assemble_program(source)
        require(verify_program(program).canonical_bytes == program.canonical_bytes, "Core validation changed bytes")
        (output / "linear.core.json").write_bytes(program.canonical_bytes)
        report["builds"] = {}
        for kind, suffix in (("object", "o"), ("shared", "so")):
            report["builds"][kind] = build_core(program, output / ("linear." + suffix),
                backend="native", kind=kind, foreign_buffer_exports=(("cell_linear_infer", MAX_BYTES),))
        compiler_modules = {name: Path(module.__file__).resolve() for name, module in sys.modules.items()
                            if name.startswith("hepta.") and getattr(module, "__file__", None)}
        require(all(path.is_relative_to(root) for path in compiler_modules.values()), "compiler module root differs")
        report["compiler_module_sha256"] = {str(path.relative_to(root)): sha(path.read_bytes())
                                            for path in sorted(set(compiler_modules.values()))}
        library = ctypes.CDLL(str(output / "linear.so"))
        function = library.cell_linear_infer
        function.argtypes, function.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64
        tested_widths = set()
        write_json(output / "REPORT.json", report)
        with cases_path.open("w") as records:
            def check(raw, label, reject=False, group="numeric", extra=None):
                expected = reference(raw)
                require((expected is None) == reject, "fixture validity differs: " + label)
                observations = []
                for _ in range(2):
                    owned = ctypes.create_string_buffer(b"A" + raw + b"Z")
                    report["native_calls_started"] += 1
                    status = int(function(ctypes.addressof(owned) + 1, len(raw)))
                    report["native_calls_completed"] += 1
                    observations.append({"status": status, "output_hex": owned.raw[1:1 + len(raw)].hex(),
                        "canaries_intact": owned.raw[:1] == b"A" and owned.raw[-2:-1] == b"Z"})
                record = {"case": label, "group": group, "input_hex": raw.hex(), "rejected_expected": reject,
                    "expected_output_hex": (raw if reject else expected[0]).hex(), "calls": observations,
                    "expected_numeric": None if reject else list(expected[1]), "extra": extra}
                records.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
                records.flush()
                require(observations[0] == observations[1], "native replay differs: " + label)
                require(all(row["canaries_intact"] for row in observations), "adjacent canary changed: " + label)
                require(observations[0]["output_hex"] == record["expected_output_hex"], "native bytes differ: " + label)
                status = observations[0]["status"]
                require(status != 0 if reject else status == 0, "native status differs: " + label)
                report["counts"][group + "_cases"] += 1
                report["counts"]["rejected" if reject else "accepted"] += 1
                if reject:
                    report["counts"]["abi_rejections" if status >> 32 else "core_rejections"] += 1
                    return None
                tested_widths.add(struct.unpack_from("<Q", raw, 16)[0])
                return struct.unpack_from("<2qQ", bytes.fromhex(observations[0]["output_hex"]), 32)
            for label, raw, reject in smoke_corpus() if args.development_smoke else corpus():
                check(raw, label, reject)
            if args.frozen_manifest:
                cue, goals, decisions, identity = retained(args.retained_archive)
                report["retained_identity"] = identity
                regression = {"rows": 4096, "archived_decision_mismatches": 0, "goal_matches": 0,
                              "feature_quantization_sign_changes": 0, "margin_sufficient_rows": 0}
                minimum_margin = None
                for index, row in enumerate(cue):
                    original = [Fraction.from_float(float(value)) for value in row] + [Fraction(1)]
                    features = [round(value * Q) for value in original]
                    real_logit = sum((Fraction(w, Q) * x for w, x in zip(PARAMETERS, original)), Fraction())
                    bound = sum((abs(Fraction(w, Q)) * abs(Fraction(xq, Q) - x)
                                 for w, xq, x in zip(PARAMETERS, features, original)), Fraction())
                    extra = {"row": index, "goal": int(goals[index]), "archived_decision": int(decisions[index]),
                             "original_logit_fraction": str(real_logit), "feature_error_bound_fraction": str(bound)}
                    accumulator, _, choice = check(frame(list(zip(PARAMETERS, features))),
                        f"retained:{index}", group="retained", extra=extra)
                    require(abs(Fraction(accumulator, Q * Q) - real_logit) <= bound, "margin bound failed")
                    sufficient = abs(real_logit) > bound
                    require(not sufficient or choice == int(real_logit > 0), "sufficient margin sign failed")
                    regression["margin_sufficient_rows"] += int(sufficient)
                    regression["archived_decision_mismatches"] += int(choice != decisions[index])
                    regression["goal_matches"] += int(choice == goals[index])
                    regression["feature_quantization_sign_changes"] += int(choice != int(real_logit > 0))
                    minimum_margin = abs(accumulator) if minimum_margin is None else min(minimum_margin, abs(accumulator))
                regression["minimum_absolute_q48_accumulator"] = minimum_margin
                regression["goal_accuracy_descriptive"] = regression["goal_matches"] / 4096
                report["retained_regression"] = regression
                require(regression["archived_decision_mismatches"] == 0, "archived choices differ")
        require(specification() == spec, "qualification sources changed during execution")
        require(git(root, "rev-parse", "HEAD").decode().strip() == COMPILER and
                not git(root, "status", "--porcelain", "--untracked-files=no"), "compiler changed during execution")
        for receipt in report["builds"].values():
            require(sha(Path(receipt["output"]).read_bytes()) == receipt["artifact_sha256"], "native artifact changed")
        require(report["native_calls_started"] == report["native_calls_completed"] ==
                2 * (report["counts"]["numeric_cases"] + report["counts"]["retained_cases"]), "call count differs")
        if args.frozen_manifest:
            require(report["counts"]["numeric_cases"] == 397 and report["counts"]["retained_cases"] == 4096 and
                    report["native_calls_completed"] == 8986 and tested_widths == set(range(1, 257)), "coverage differs")
        report["tested_widths"] = sorted(tested_widths)
        report["status"] = "PASS_DEVELOPMENT_SMOKE" if args.development_smoke else "PASS_FINITE_NATIVE_INFERENCE_AND_RETAINED_REGRESSION"
        report["claims"]["native_numeric_execution"] = True
    except BaseException as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        if cases_path.exists():
            data = cases_path.read_bytes()
            (output / "CASES.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
            report["cases_sha256"] = sha(data)
        for name in SOURCES:
            if (HERE / name).is_file() and not (output / name).exists():
                (output / name).write_bytes((HERE / name).read_bytes())
        report["host_clock_finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(output / "REPORT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "mode", "counts", "native_calls_completed")}))


if __name__ == "__main__":
    main()
