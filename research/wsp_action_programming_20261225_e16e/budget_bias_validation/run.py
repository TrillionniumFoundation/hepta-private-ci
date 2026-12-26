import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ndu_ray_search"))
from reference_data import load_module, load_reference, load_cases, pinned
from search import identity
producer = load_module(ROOT.parent / "budget_bias_programming" / "run.py", "wsp_frozen_bias_producer")
evaluation = load_module(ROOT / "evaluation.py", "wsp_corrected_bias_evaluation")


def interrupted(signum, frame):
    raise TimeoutError("frozen bias validation resource boundary")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    evidence = producer.Evidence(options.output)
    sources = [ROOT / "run.py", ROOT / "evaluation.py", ROOT / "PROTOCOL.json", ROOT.parent / "budget_bias_programming" / "run.py",
               *[ROOT.parent / "ndu_ray_search" / name for name in ("reference_data.py", "search.py", "ray_math.py")]]
    evidence.save(options.output / "INTENT.json", {"protocol": protocol, "protocol_identity": identity(protocol_raw),
        "sources": {str(path.relative_to(ROOT.parent)): identity(path.read_bytes()) for path in sources},
        "reason": "Explicit validation-only continuation after missing NumPy import; preserve failed search run and every frozen parameter"})
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_soft_seconds"], protocol["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["address_space_bytes"], protocol["address_space_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(protocol["wall_seconds"])
    counts, progress, started = Counter(), "verify_failed_parent_and_frozen_family", time.process_time()
    try:
        failed = json.loads(pinned(options.source / "RESULT.private.json", protocol["parent_result"]))
        assert failed["completed"] is False and failed["error"] == "NameError(\"name 'np' is not defined\")"
        assert failed["progress"]["phase"] == "original_forward_and_two_law_PMFS"
        for filename, expected in protocol["source_artifacts"].items():
            pinned(options.source / filename, expected)
        source_family = json.loads(pinned(options.source / "FAMILY_BEFORE_EVALUATION.json", protocol["source_family"]))
        assert len(source_family["parameters"]) == 12
        radius = Fraction(protocol["radius"])
        parameters, frozen = {}, {"parameters": {}, "source_family": protocol["source_family"], "selection_changed": False}
        for label, entry in source_family["parameters"].items():
            content = pinned(options.source / entry["file"], entry)
            values = np.frombuffer(content, dtype="<f8").reshape(3, 53)
            assert np.isfinite(values).all()
            assert sum((Fraction(float(value)) ** 2 for value in values.ravel()), Fraction()) <= radius ** 2
            parameters[label] = values
            frozen["parameters"][label] = evidence.save(options.output / entry["file"], content, binary=True)
        family_pin = evidence.save(options.output / "FAMILY_BEFORE_EVALUATION.json", frozen)
        reference = load_reference(options.reference, protocol)
        cases = load_cases(reference)
        progress = "original_F64_and_complete_PMFS"
        evaluated = evaluation.evaluate(cases, parameters, reference, options.output, counts, evidence.save)
        mismatches = {}
        for label, entry in protocol["expected_actions"].items():
            expected = pinned(options.source / entry["file"], entry)
            actual = b"".join(bytes.fromhex(json.loads(gzip.decompress((options.output / "actions" / (case["name"] + ".json.gz")).read_bytes()))["actions"][label + "__budget_bias"]) for case in cases)
            assert len(expected) == len(actual) == 80425
            mismatches[label] = sum(left != right for left, right in zip(expected, actual, strict=True))
        result = {"completed": True, "evaluation": evaluated, "family": family_pin, "real_affine_action_mismatches": mismatches,
                  "source_search_receipts": protocol["source_artifacts"], "parent_failed_run_retained": True,
                  "new_searches": 0, "new_fits": 0, "new_gradient_steps": 0, "new_worlds": 0, "production_adoption": False}
    except BaseException as error:
        result = {"completed": False, "phase": progress, "error": repr(error), "traceback": traceback.format_exc(), "production_adoption": False}
    finally:
        signal.alarm(0)
    result.update(CPU_seconds=time.process_time() - started, counts=dict(counts), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result["saved_manifests"] = {name: identity((options.output / name).read_bytes()) for name in ("ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", "ALL_PMFS.json") if (options.output / name).is_file()}
    evidence.save(options.output / "RESULT.private.json", result)
    print(json.dumps({key: value for key, value in result.items() if key in ("completed", "CPU_seconds", "error", "phase", "counts")}), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
