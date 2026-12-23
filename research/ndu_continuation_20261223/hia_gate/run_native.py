"""Execute the exact verified HIA shared image against boundary and trace rows.

This is an independently authorized Linux scalar-call check. It does not adopt
a service slot, retrain a model, change the frozen study, or execute NumPy heads
inside HIA. The native image is copied from SHA-checked bytes to a private
temporary file; all observed outputs are compared with the independent oracle.
"""
import argparse
import ctypes
import hashlib
import json
import platform
from pathlib import Path
import resource
import tempfile
import time

from adapter import integer_reference


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(root, mapping, destination):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("The verified image requires Linux x86-64")
    root, mapping, destination = Path(root), Path(mapping), Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    proof_bytes = (root / "verification.json").read_bytes()
    proof = json.loads(proof_bytes)
    checks = {item["claim"]: item for item in proof["checks"]}
    if set(checks) != {"core_admission", "encoding_check", "lowering_refinement"}:
        raise ValueError("Incomplete scoped verification record")
    if any(item["status"] != "proved" for item in checks.values()):
        raise ValueError("The required checks did not establish their claims")
    refinement = checks["lowering_refinement"]
    if refinement["checker"]["method"] != "independent_safe_core_machine_validation":
        raise ValueError("An encoding identity check is not the independent native proof")
    image = (root / "gate.so").read_bytes()
    core = (root / "gate.core.json").read_bytes()
    object_bytes = (root / "gate.o").read_bytes()
    subject = refinement["subject"]
    if digest(image) != subject["native_artifact"]["sha256"]:
        raise ValueError("The image differs from the independently checked bytes")
    if digest(core) != subject["candidate_core_sha256"]:
        raise ValueError("The Core differs from the independently checked bytes")
    mapping_bytes = mapping.read_bytes()
    traces = json.loads(mapping_bytes)
    if traces["mismatches"]:
        raise ValueError("Float and quantized decisions disagree in the supplied trace")
    boundary_bytes = (root / "boundary_workload.json").read_bytes()
    boundary = json.loads(boundary_bytes)["cases"]
    rows = [("boundary", item["arguments"], item["expected"]["values"][0]) for item in boundary]
    rows += [("actual_trace", item["arguments"], item["float_action"]) for item in traces["rows"]]
    started, cpu_started = time.perf_counter(), time.process_time()
    answers = []
    with tempfile.TemporaryDirectory(prefix="ndu-hia-verified-") as temp:
        private_image = Path(temp) / "gate.so"
        private_image.write_bytes(image)
        private_image.chmod(0o500)
        library = ctypes.CDLL(str(private_image))
        choose = library.choose
        choose.argtypes = [ctypes.c_uint32] * 6
        choose.restype = ctypes.c_uint32
        for index, (kind, arguments, expected) in enumerate(rows):
            reference = integer_reference(*arguments)
            actual = int(choose(*arguments))
            if actual != reference or actual != expected:
                raise AssertionError((index, kind, arguments, actual, reference, expected))
            answers.append(actual)
        if digest(private_image.read_bytes()) != digest(image):
            raise RuntimeError("Loaded image changed during the checks")
    result = {
        "schema": "hepta.ndu.hia-gate.actual-native-comparison.v1",
        "status": "passed", "target": "Linux x86-64 SysV AMD64 scalar ABI",
        "python": platform.python_version(), "native_calls": len(rows),
        "boundary_cases": len(boundary), "actual_trace_decisions": len(traces["rows"]),
        "mismatches": 0, "targets_read": False, "neural_heads_executed_in_hia": False,
        "native_sha256": digest(image), "core_sha256": digest(core),
        "object_sha256": digest(object_bytes), "verification_sha256": digest(proof_bytes),
        "trace_mapping_sha256": digest(mapping_bytes), "boundary_workload_sha256": digest(boundary_bytes),
        "source_sha256": {name: digest((root / name).read_bytes()) for name in ("run_native.py", "adapter.py")},
        "answers_sha256": digest(json.dumps(answers, separators=(",", ":")).encode()),
        "wall_seconds": time.perf_counter() - started,
        "process_cpu_seconds": time.process_time() - cpu_started,
        "resource_limits": {"cpu_seconds": 30, "address_space_bytes": 256 * 1024 * 1024},
        "timing_scope": "load/copy/ABI/oracle loop and cleanup; not an isolated microbenchmark or speedup comparison",
        "service_slot_adopted": False,
    }
    with destination.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(Path(__file__).resolve().parent, args.mapping, args.output), sort_keys=True))
