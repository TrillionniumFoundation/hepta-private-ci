#!/usr/bin/env python3
"""One frozen native qualification of the uniform rational NDU box criterion."""
import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sys
import time
import types

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
SYMBOL = "ndu_box_monotonicity"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


class Native:
    def __init__(self, path, stream, transport):
        self.library = ctypes.CDLL(str(path))
        self.fn = getattr(self.library, SYMBOL)
        self.fn.argtypes = [ctypes.c_uint64] * 5
        self.fn.restype = ctypes.c_uint64
        self.stream, self.transport = stream, transport
        self.dispatched, self.completed = 0, 0
        self.category_counts, self.status_counts = Counter(), Counter()

    def event(self, value):
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        require(self.stream.tell() + len(raw.encode()) <= (12 << 20), "ABI observation log cap")
        self.stream.write(raw)
        self.stream.flush()

    def call(self, category, args, expected):
        words = self.transport(args)
        require(type(expected) is int and expected in (0, 1, 2), "exact oracle status")
        require(self.dispatched < 10000, "frozen ABI ceiling exceeded")
        self.dispatched += 1
        index = self.dispatched
        self.event({"event": "dispatch", "index": index, "category": category,
                    "arguments_hex": [f"{x:016x}" for x in words], "expected_status": expected})
        observed = int(self.fn(*words))
        self.completed += 1
        self.category_counts[category] += 1
        self.status_counts[observed] += 1
        self.event({"event": "return", "index": index, "observed_status": observed,
                    "expected_status": expected, "matches": observed == expected,
                    "accepted": observed == 1})
        require(observed == expected, "native exact-rational differential mismatch")
        return observed


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.alarm(180)
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), "nonempty allowed CPU set")
    os.sched_setaffinity(0, {min(allowed)})
    os.setpriority(os.PRIO_PROCESS, 0, max(10, os.getpriority(os.PRIO_PROCESS, 0)))
    require(sys.platform == "linux" and os.uname().machine == "x86_64" and
            sys.byteorder == "little" and ctypes.sizeof(ctypes.c_void_p) == 8,
            "fixed Linux x86-64 LP64 little-endian target")
    output = args.output.resolve()
    require(output == ROOT / "qualification", "one fixed new qualification directory")
    output.mkdir(exist_ok=False)
    native, protocol_bytes = None, b""
    try:
        protocol_bytes = (ROOT / "PROTOCOL.json").read_bytes()
        require(sha(protocol_bytes) == args.protocol_sha256, "frozen protocol identity")
        protocol = strict_json(protocol_bytes)
        require(protocol["schema"] == "hepta.ndu-box-monotonicity.protocol.v1", "fixed protocol schema")
        files = {name: (ROOT / name).read_bytes() for name in protocol["source_files_sha256"]}
        require(set(files) == {"ndu_box_monotonicity.hepta", "cases.py", "qualify.py",
                               "MATHEMATICAL_SOURCE_ZH.md"}, "exact frozen source inventory")
        for name, raw in files.items():
            require(sha(raw) == protocol["source_files_sha256"][name], "frozen source changed: " + name)
        cases = types.ModuleType("frozen_ndu_box_cases")
        exec(compile(files["cases.py"], str(ROOT / "cases.py"), "exec"), cases.__dict__)
        require(cases.case_commitments() == protocol["case_commitments"], "frozen corpus mismatch")
        for name, words, expected in cases.named_cases():
            require(cases.exact_oracle(words) == expected, "predeclared named oracle contradiction: " + name)
        compiler = args.compiler.resolve(strict=True)
        for name, expected in protocol["compiler_module_sha256"].items():
            require(sha((compiler / name).read_bytes()) == expected, "compiler module source changed")
        linker = Path(shutil.which("ld")).resolve(strict=True)
        require(str(linker) == protocol["linker_path"] and
                sha(linker.read_bytes()) == protocol["linker_sha256"], "existing linker identity changed")
        sys.path.insert(0, str(compiler))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import compile_program_machine, emit_program_machine
        core = assemble_program(files["ndu_box_monotonicity.hepta"])
        save(output / "core.json", core.as_dict() if hasattr(core, "as_dict") else core)
        image = emit_program_machine(core)
        require(image.implementation_sha256 == protocol["backend_implementation_sha256"],
                "whole selected backend implementation changed")
        with (output / "ndu_box_monotonicity.o").open("xb") as stream:
            stream.write(image.object_bytes)
        library = output / "ndu_box_monotonicity.so"
        receipt = compile_program_machine(image, program=core, output=library,
                                           linker="ld", timeout_seconds=30)
        save(output / "build_receipt.json", receipt)
        require(receipt["exports"] == [SYMBOL] and
                receipt["profile"] == protocol["profile"] and
                receipt["object_sha256"] == sha(image.object_bytes) and
                receipt["toolchain"]["sha256"] == protocol["linker_sha256"] and
                receipt["artifact_sha256"] == sha(library.read_bytes()), "native artifact binding")
        named_results = []
        with (output / "observations.jsonl").open("x") as observations:
            native = Native(library, observations, cases.transport_words)
            for category, words in cases.corpus():
                expected = cases.exact_oracle(words)
                status = native.call(category, words, expected)
                if category.startswith("named_"):
                    named_results.append({"name": category[6:], "inputs": list(words),
                                          "status": status, "accepted": status == 1})
            host_rejections = 0
            before = (native.dispatched, native.completed)
            for words in cases.host_invalid_cases():
                rejected = False
                try:
                    native.call("host_invalid", words, 2)
                except ValueError:
                    rejected = True
                require(rejected and before == (native.dispatched, native.completed),
                        "host transport rejection dispatched native code")
                host_rejections += 1
            observations.flush()
            os.fsync(observations.fileno())
        commitments = protocol["case_commitments"]
        require(native.dispatched == native.completed == commitments["native_case_count"] and
                dict(native.category_counts) == commitments["case_counts"] and
                host_rejections == commitments["host_rejection_cases"], "actual finite corpus counts")
        for name, expected in protocol["source_files_sha256"].items():
            require(sha((ROOT / name).read_bytes()) == expected, "frozen source changed during qualification")
        require(sha((ROOT / "PROTOCOL.json").read_bytes()) == args.protocol_sha256,
                "protocol changed during qualification")
        result = {
            "schema": "hepta.ndu-box-monotonicity.native-qualification.v1",
            "result": "PASS_FROZEN_RATIONAL_PROFILE_COMPONENT",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "protocol_sha256": args.protocol_sha256,
            "source_sha256": sha(files["ndu_box_monotonicity.hepta"]),
            "driver_sha256": sha(files["qualify.py"]),
            "mathematical_source_sha256": sha(files["MATHEMATICAL_SOURCE_ZH.md"]),
            "backend_implementation_sha256": image.implementation_sha256,
            "profile": receipt["profile"], "object_sha256": sha(image.object_bytes),
            "artifact_sha256": sha(library.read_bytes()),
            "build_receipt_sha256": sha((output / "build_receipt.json").read_bytes()),
            "observations_sha256": sha((output / "observations.jsonl").read_bytes()),
            "case_commitments": commitments, "native_abi_dispatched": native.dispatched,
            "native_abi_completed": native.completed, "observed_status_counts": dict(native.status_counts),
            "host_rejections_without_native_call": host_rejections, "named_cases": named_results,
            "all_exact_rational_comparisons_match": True, "native_hia_executed": True,
            "oracle_uses_normalized_Fraction_equation_2": True,
            "ABI_is_five_u64_and_one_u64": True, "pointer_ABI": False,
            "cpu_affinity_count": len(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "main_CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - started,
            "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "python": sys.version, "limits": protocol["limits"],
            "machine_refinement_proof": False, "model_domain_authenticated": False,
            "uniform_probability_authenticated": False, "runtime_beta_upper_bound_authenticated": False,
            "actual_NDU_return_evaluated": False, "MCP_route_implemented": False,
            "new_model_calls": 0, "new_parameter_proposals": 0, "new_observations": 0,
            "new_solver_calls": 0, "production_changes": False, "runtime_CI_changed": False,
        }
        save(output / "qualification.json", result)
        signal.alarm(0)
        print(json.dumps({"result": result["result"], "native_abi_completed": native.completed,
                          "host_rejections": host_rejections,
                          "qualification_sha256": sha((output / "qualification.json").read_bytes())}))
    except Exception as error:
        save(output / "failure.json", {
            "schema": "hepta.ndu-box-monotonicity.qualification-failure.v1",
            "protocol_sha256": sha(protocol_bytes), "error_type": type(error).__name__,
            "error": str(error), "native_dispatched": native.dispatched if native else 0,
            "native_completed": native.completed if native else 0,
            "partial_original_outputs_preserved": True, "automatic_retry": False})
        raise


if __name__ == "__main__":
    main()
