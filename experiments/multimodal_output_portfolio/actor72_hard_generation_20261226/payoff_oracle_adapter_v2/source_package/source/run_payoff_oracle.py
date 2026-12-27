"""One bounded source-pinned readonly oracle, with complete return retention."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys
import time
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from actor72_io import read, write, save, identity, record, manifest, copy_members, preserve
from payoff_export_adapter import project_saved_payoff
from oracle_saved_admission import admit_saved_export
from qualify_payoff_adapter import run as synthetic8

ROOT = Path("/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1/payoff_oracle_adapter_v2")
OUTPUT = ROOT / "first_oracle_q1"
ORACLE_SHA = "a96c441a0bb19cbc6c11a53cb3f12bb94eb8a9aea1cbee1d0b6645a319f60a11"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"


def wire(value, depth=0):
    if depth > 32:
        raise ValueError("Bounded retained value nesting")
    if type(value) is Fraction:
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if value is None or type(value) in (str, bool, int, float):
        return value
    if type(value) is tuple:
        return {"tuple": [wire(x, depth + 1) for x in value]}
    if type(value) is list:
        return [wire(x, depth + 1) for x in value]
    if type(value) is dict:
        return {"dict_items": [[wire(k, depth + 1), wire(v, depth + 1)] for k, v in value.items()]}
    raise TypeError("Only complete exact finite oracle values")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--publication-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = Path(args.output)
    if out != OUTPUT or Path(__file__).resolve().parent != ROOT / "source":
        raise ValueError("Frozen source root and independent create-only output")
    out.mkdir(parents=False, exist_ok=False)
    start = time.monotonic()
    counts = {"requested": 0, "attempted": 0, "returned": 0, "retained": 0, "raised": 0}
    error = None; result = None; src = None; final_errors = []

    def checkpoint():
        if time.monotonic() - start > 45:
            raise TimeoutError("Fixed 45-second readonly/oracle work bound")

    def call(name, request, fn):
        counts["requested"] += 1
        stem = f"{counts['requested']:02d}_{name}"
        save(out / (stem + "_REQUEST.json"), wire(request))
        checkpoint(); counts["attempted"] += 1
        try:
            value = fn()
        except BaseException as exc:
            counts["raised"] += 1
            save(out / (stem + "_EXCEPTION.json"), {"type": type(exc).__name__, "message": str(exc),
                "traceback": traceback.format_exc()})
            raise
        counts["returned"] += 1
        save(out / (stem + "_RETURN.json"), wire(value))
        counts["retained"] += 1
        checkpoint()
        return value

    try:
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (50, 55))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
        save(out / "REQUEST.original.json", vars(args))
        env = {"executable": sys.executable, "version": sys.version, "isolated": sys.flags.isolated,
            "no_site": sys.flags.no_site, "dont_write_bytecode": sys.dont_write_bytecode,
            "executable_identity": record(Path(sys.executable), 16 << 20),
            "normal_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "limits": {"work_wall_seconds": 45, "cpu_seconds": [50, 55], "AS_bytes": 512 << 20,
                       "single_output_bytes": 64 << 20, "archive_bytes": 64 << 20}}
        save(out / "ENVIRONMENT.json", env)
        if (sys.executable != "/usr/bin/python3.14" or env["executable_identity"]["sha256"] != PYTHON_SHA
                or sys.flags.isolated != 1 or sys.flags.no_site != 1 or not sys.dont_write_bytecode):
            raise ValueError("Frozen existing interpreter and explicit isolated stdlib-only execution")
        src = manifest(ROOT / "source", "SOURCE_MANIFEST.json", args.source_manifest)
        copy_members(ROOT / "source", out / "source", src, "SOURCE_MANIFEST.json")
        save(out / "SOURCE_BEFORE.json", src)
        pubpath = Path(args.publication)
        if pubpath != ROOT / "ROOT_ACTUAL_PUBLICATION.json":
            raise ValueError("Fixed actual root authorization location")
        pubraw = read(pubpath, 262144)
        write(out / "PUBLICATION.original.json", pubraw)
        pub = json.loads(pubraw)
        if (hashlib.sha256(pubraw).hexdigest() != args.publication_sha256
                or pub.get("schema") != "ndu.actor72.payoff-oracle.publication.v2"
                or re.fullmatch(r"[0-9a-f]{40}", str(pub.get("commit"))) is None
                or re.fullmatch(r"[0-9a-f]{40}", str(pub.get("tree"))) is None
                or pub.get("source_manifest_sha256") != args.source_manifest
                or pub.get("oracle_sha256") != ORACLE_SHA
                or pub.get("authorize_once") != "first_oracle_q1"
                or pub.get("source_full_readback_passed") is not True
                or pub.get("original_G_failed_and_independent_readonly_success_reviewed") is not True
                or pub.get("law_scope_accepted") != "exact_saved_p_and_real_complement"
                or pub.get("original_G_relabelled_success") is not False):
            raise ValueError("Separate actual authorization for this immutable real-law diagnostic")
        q = call("synthetic_adapter8", {"source": src["qualify_payoff_adapter.py"], "actual_inputs": 0},
                 lambda: synthetic8(out / "synthetic8"))
        if (q["passed"] is not True or (q["requests"], q["returns"], q["expected_refusals"]) != (8, 1, 7)):
            raise ValueError("Complete fixed synthetic conversion matrix")
        pins = json.loads(read(ROOT / "source/ACTUAL_INPUT_PINS.json", 262144, src["ACTUAL_INPUT_PINS.json"]))
        admitted = call("saved_evidence_admission", {"pins": pins, "output": str(out / "admission")},
            lambda: admit_saved_export(pins, out / "admission", checkpoint))
        projected = call("exact_payoff_projection", {"saved_export": admitted["saved_export"],
                "provenance": admitted["provenance"], "admission": "root_admitted_readonly"},
            lambda: project_saved_payoff(admitted["saved_export"], provenance=admitted["provenance"],
                                        admission="root_admitted_readonly"))
        save(out / "ORACLE_INPUT.json", projected)
        import hard_payoff_oracle as oracle
        if src["hard_payoff_oracle.py"]["sha256"] != ORACLE_SHA:
            raise ValueError("Unchanged previously verified finite oracle source")
        decoded = call("oracle_decode_input", projected, lambda: oracle.decode_input(projected))
        compared = call("finite_floor_oracle", decoded, lambda: oracle.compare_two_rows(decoded))
        result = {"schema": "ndu.actor72.payoff-oracle.result.v2", "passed": True,
            "source_manifest_sha256": args.source_manifest, "publication": identity(pubraw),
            "actual_saved_export": admitted["provenance"]["saved_payoff"],
            "provenance": admitted["provenance"], "oracle_return": compared,
            "top_level_counts": dict(counts), "synthetic8": q,
            "new_exp_log_interval_Bellman_evaluations": 1,
            "new_model_target_codec_C0_gradient_or_training_calls": 0,
            "original_G_status": "FAILED", "original_G_relabelled_success": False,
            "C_executed_by_this_job": False, "adoption_or_reselection": False,
            "scope": "two retained contexts; ideal exact-p normalized floored policies; fixed hard payoff table; not original IEEE logword law or recursive C0"}
        save(out / "RESULT.json", result)
        if counts != {"requested": 5, "attempted": 5, "returned": 5, "retained": 5, "raised": 0}:
            raise ValueError("Five complete top-level retained calls")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        try: save(out / "FAILURE.json", error)
        except BaseException as close_error: final_errors.append({"stage": "failure_save", "message": str(close_error)})
    try:
        after = manifest(ROOT / "source", "SOURCE_MANIFEST.json", args.source_manifest)
        save(out / "SOURCE_AFTER.json", {"files": after, "unchanged": src is not None and src == after})
        if src is None or src != after:
            raise ValueError("Source closure changed or was not admitted")
    except BaseException as exc:
        final_errors.append({"stage": "source_after", "type": type(exc).__name__, "message": str(exc)})
    process = {"status": "PASSED" if error is None and not final_errors and result is not None else "FAILED",
        "error": error, "finalization_errors": final_errors, "counts": counts,
        "wall_before_archive": time.monotonic() - start, "original_G_status": "FAILED"}
    save(out / "PROCESS.json", process)
    archive = preserve(out, out.with_name(out.name + ".original.zip"), 64 << 20)
    receipt = {"schema": "ndu.actor72.payoff-oracle.receipt.v2",
        "passed": process["status"] == "PASSED" and archive["preservation_passed"],
        "process": process, "archive": archive, "normal_complete_durable_exit0_still_required": True,
        "original_G_status": "FAILED", "original_G_relabelled_success": False}
    save(out.with_name(out.name + ".RECEIPT.json"), receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
