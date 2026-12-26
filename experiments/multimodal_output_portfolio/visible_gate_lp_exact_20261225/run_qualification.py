"""Unique first qualification entry. Verify the frozen closure before LP imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import sys
import time
import traceback

ENTRY_NS = time.monotonic_ns()
PYTHON = "/usr/bin/python3.14"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
EXPECTED_HOST = "qian-qi-ROG-Flow-Z13-GZ302EA-GZ302EA"


def identity(root, expected):
    manifest_bytes = (root/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != expected:
        raise ValueError("Scientific manifest differs from the published expected identity")
    manifest = json.loads(manifest_bytes)
    for name, info in manifest["files"].items():
        path = root/name
        if not path.resolve().is_relative_to(root) or path.is_symlink():
            raise ValueError("Manifest source path escapes its immutable closure")
        raw = path.read_bytes()
        if len(raw) != info["bytes"] or hashlib.sha256(raw).hexdigest() != info["sha256"]:
            raise ValueError("Scientific source bytes differ: "+name)
    actual = Path(sys.executable).resolve()
    if actual != Path(PYTHON).resolve() or platform.python_version() != "3.14.4" or platform.node() != EXPECTED_HOST:
        raise ValueError("The qualification executable/version differs from its frozen profile")
    if hashlib.sha256(actual.read_bytes()).hexdigest() != PYTHON_SHA:
        raise ValueError("The qualification executable bytes differ")
    variables = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "PYTHONDONTWRITEBYTECODE")
    if any(os.environ.get(k) != "1" for k in variables) or os.environ.get("PYTHONHASHSEED") != "0":
        raise ValueError("Frozen thread/bytecode/hash environment differs")
    return {"source_manifest_sha256": expected, "members": len(manifest["files"]),
            "python": str(actual), "python_sha256": PYTHON_SHA,
            "python_version": platform.python_version(), "host": platform.node(),
            "platform": platform.platform(), "thread_environment": {k: os.environ[k] for k in variables},
            "python_hash_seed": os.environ["PYTHONHASHSEED"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-manifest", required=True)
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[0-9a-f]{64}", args.expected_manifest) is None or re.fullmatch(r"[0-9a-f]{40}", args.published_commit) is None:
        raise ValueError("Full immutable source and publication identities are required")
    root = Path(__file__).resolve().parent
    environment = identity(root, args.expected_manifest)
    resource.setrlimit(resource.RLIMIT_CPU, (100, 105))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024*1024, 4*1024*1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    from lp_evidence import Store
    store = Store(args.output)
    store.save("ADMISSION.json", {**environment, "published_commit": args.published_commit,
        "lp_imports_before_source_identity_validation": 0, "new_model_calls": 0,
        "entry_ns": ENTRY_NS, "limits": {"cpu_soft_seconds": 100, "cpu_hard_seconds": 105,
            "address_space_bytes": 512*1024*1024, "single_file_os_bytes": 4*1024*1024,
            "cooperative_seconds": 100, "evidence_bytes": 16*1024*1024}})
    ledgers, succeeded = [], False
    try:
        import lp_qualification_math as mathematics
        import lp_qualification_contracts as contracts
        deadline = ENTRY_NS/1_000_000_000+100
        maths = mathematics.run(store, deadline, ledgers)
        refusals = contracts.run(store, deadline, ledgers)
        counts = {"small_cases": len(maths["small_cases"]), "large_cases": maths["large_cases"],
                  "admission_refusals": len(refusals["admission_refusals"]),
                  "resource_refusals": len(refusals["resource_refusals"]),
                  "arithmetic_instances": len(ledgers)}
        store.event({"stage": "complete_counts_before_assert", "counts": counts})
        if counts != {"small_cases": 14, "large_cases": 1, "admission_refusals": 24,
                      "resource_refusals": 4, "arithmetic_instances": 43}:
            raise AssertionError("Qualification count differs from the frozen matrix")
        result = {"status": "passed", "source_manifest_sha256": args.expected_manifest,
                  "published_commit": args.published_commit, "mathematics": maths,
                  "refusals": refusals, "counts": counts,
                  "runtime_ns": time.monotonic_ns()-ENTRY_NS,
                  "new_model_or_data_reads": 0, "new_training_or_parameter_updates": 0,
                  "scope": "fixed synthetic exact numeric LP only; no population or native-model claim"}
        store.save("RESULT.json", result)
        succeeded = True
    except BaseException as error:
        failure = {"status": "failed", "source_manifest_sha256": args.expected_manifest,
                   "published_commit": args.published_commit, "exception_type": type(error).__name__,
                   "message": str(error), "traceback": traceback.format_exc(),
                   "runtime_ns": time.monotonic_ns()-ENTRY_NS}
        try:
            store.save("FAILURE.json", failure)
        except BaseException:
            traceback.print_exc()
        traceback.print_exc()
    finally:
        try:
            store.save("ARITHMETIC_PREFIX.json", {"instances": [x.snapshot() for x in ledgers],
                "entered_total": sum(x.entered for x in ledgers),
                "returned_total": sum(x.returned for x in ledgers),
                "validated_total": sum(x.validated for x in ledgers),
                "refused_total": sum(x.refused for x in ledgers)})
            store.finish()
        except BaseException:
            succeeded = False
            traceback.print_exc()
    print(json.dumps({"status": "passed" if succeeded else "failed",
                      "output": str(Path(args.output).resolve()), "new_model_calls": 0}))
    return 0 if succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
