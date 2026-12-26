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
from search import identity, describe
from ray_math import policy_distribution, pooled
bias = load_module(ROOT / "bias_sweep.py", "wsp_bias_sweep")
evaluator = load_module(ROOT / "evaluation.py", "wsp_bias_evaluation")


class Evidence:
    def __init__(self, root):
        self.root = root

    def save(self, path, value, binary=False):
        content = value if binary else (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if path.suffix == ".gz":
            content = gzip.compress(content, mtime=0)
        assert len(content) <= 4 << 20
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        return {"file": str(path.relative_to(self.root)), **identity(content)}


def execute(options, protocol, evidence, progress):
    cpu_started = time.process_time()
    descriptor = json.loads(options.inputs.read_bytes())
    paths = {key: (options.inputs.parent / value).resolve() for key, value in descriptor.items()}
    reference = load_reference(paths["reference"], protocol)
    cases = load_cases(reference)
    radius = Fraction(protocol["radius"])
    bases = {}
    for label, entry in protocol["base_parameters"].items():
        content = pinned(paths[entry["source"]] / entry["file"], entry)
        values = np.frombuffer(content, dtype="<f8").reshape(3, 53)
        assert np.isfinite(values).all()
        assert sum((Fraction(float(value)) ** 2 for value in values.ravel()), Fraction()) <= radius ** 2
        bases[label] = values
    baselines = {}
    for label in ("e6", "zero159"):
        distributions = [policy_distribution(case, case["e6_actions" if label == "e6" else "zero_actions"]) for case in cases]
        pool, calls = pooled(distributions)
        baselines[label] = reference["summary"].metrics(pool, calls, reference["eta"])
    counts, records, parameters, expected_actions = Counter(), {}, {}, {}
    family = {"parameters": {}, "candidate_reselection_after_freeze": False, "production_adoption": False}
    for label, base in bases.items():
        progress.update(phase="exact_bias_events", label=label)
        started = time.process_time()
        limit = bias.norm_limit(base, radius)
        choices, theoretical, digest, initial_calls, final_calls = bias.sweep(cases, base, limit, baselines, reference, counts)
        available = "both_budgets" in choices
        chosen = choices.get("both_budgets")
        tau = Fraction() if chosen is None else limit * chosen["position"]
        parameters[label + "__base"] = base.copy()
        candidate = base.copy()
        for action in range(3):
            candidate[action, 48] = float(Fraction(float(base[action, 48])) - tau)
        assert sum((Fraction(float(value)) ** 2 for value in candidate.ravel()), Fraction()) <= radius ** 2
        parameters[label + "__budget_bias"] = candidate
        for suffix in ("__base", "__budget_bias"):
            family["parameters"][label + suffix] = evidence.save(options.output / "parameters" / (label + suffix + ".f64le"), parameters[label + suffix].astype("<f8").tobytes(), binary=True)
        if chosen is not None:
            expected_actions[label] = evidence.save(options.output / "expected_actions" / (label + ".bin"), chosen["actions"], binary=True)
        records[label] = {"feasible_both_budget_representative": available, "fallback_to_unchanged_base": not available,
            "tau_max": str(limit), "selected_tau": str(tau), "selected_tau_display": float(tau),
            "chosen": None if chosen is None else describe(chosen, reference["summary"]),
            "all_rules": {key: describe(value, reference["summary"]) for key, value in choices.items()},
            "theoretical_best": describe(theoretical, reference["summary"]), "curve_sha256": digest,
            "initial_calls": reference["summary"].scalar(initial_calls), "final_calls": reference["summary"].scalar(final_calls),
            "changed_bias_words": int(np.count_nonzero(base[:, 48] != candidate[:, 48])),
            "exact_radius_pass": True, "CPU_seconds": time.process_time() - started}
        evidence.save(options.output / (label + "__search.json"), records[label])
        print(json.dumps({"phase": "bias_search", "label": label, "feasible": available, "tau": float(tau), "CPU_seconds": records[label]["CPU_seconds"]}), flush=True)
    family_pin = evidence.save(options.output / "FAMILY_BEFORE_EVALUATION.json", family)
    progress["phase"] = "original_forward_and_two_law_PMFS"
    evaluation_started = time.process_time()
    evaluation = evaluator.evaluate(cases, parameters, reference, options.output, counts, evidence.save)
    evaluation_cpu = time.process_time() - evaluation_started
    mismatches = {}
    for label, entry in expected_actions.items():
        expected = pinned(options.output / entry["file"], entry)
        actual = b"".join(bytes.fromhex(json.loads(gzip.decompress((options.output / "actions" / (case["name"] + ".json.gz")).read_bytes()))["actions"][label + "__budget_bias"]) for case in cases)
        assert len(expected) == len(actual) == 80425
        mismatches[label] = sum(left != right for left, right in zip(expected, actual, strict=True))
    return {"completed": True, "searches": records, "family": family_pin, "evaluation": evaluation,
            "real_affine_action_mismatches": mismatches, "counts": dict(counts),
            "CPU_seconds": time.process_time() - cpu_started, "evaluation_CPU_seconds": evaluation_cpu,
            "new_fits": 0, "new_gradient_steps": 0, "new_worlds": 0, "production_adoption": False}


def interrupted(signum, frame):
    raise TimeoutError("fixed continuation-bias resource boundary")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    evidence = Evidence(options.output)
    sources = [ROOT / name for name in ("run.py", "bias_sweep.py", "evaluation.py", "test_bias.py", "THEORY.zh.md", "PROTOCOL.json")]
    sources.extend(ROOT.parent / "ndu_ray_search" / name for name in ("search.py", "ray_math.py", "reference_data.py"))
    evidence.save(options.output / "INTENT.json", {"protocol": protocol, "protocol_identity": identity(protocol_raw),
        "sources": {str(path.relative_to(ROOT.parent)): identity(path.read_bytes()) for path in sources},
        "input_descriptor": identity(options.inputs.read_bytes()), "provider": "local single-thread CPU after preserved cloud staging failure"})
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_soft_seconds"], protocol["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["address_space_bytes"], protocol["address_space_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(protocol["wall_seconds"])
    progress, started = {"phase": "input_validation"}, time.monotonic()
    try:
        result = execute(options, protocol, evidence, progress)
    except BaseException as error:
        result = {"completed": False, "progress": progress, "error": repr(error), "traceback": traceback.format_exc(), "production_adoption": False}
    finally:
        signal.alarm(0)
    result.update(wall_seconds=time.monotonic() - started, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result["saved_manifests"] = {name: identity((options.output / name).read_bytes()) for name in ("ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", "ALL_PMFS.json") if (options.output / name).is_file()}
    evidence.save(options.output / "RESULT.private.json", result)
    print(json.dumps({key: value for key, value in result.items() if key in ("completed", "error", "progress", "CPU_seconds", "wall_seconds", "counts")}), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
