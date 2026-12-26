import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import resource
import signal
import time
import traceback

import numpy as np
import evaluate
from ray_math import policy_distribution, pooled
from reference_data import load_reference, load_cases
from search import describe, identity, load_directions, save, sweep


def search_control(options, protocol, progress):
    started = time.process_time()
    reference = load_reference(options.reference, protocol)
    directions = load_directions(options.fit, protocol)
    cases = load_cases(reference)
    baselines = {}
    for label in ("zero159", "e6"):
        distributions = [policy_distribution(case, case["zero_actions" if label == "zero159" else "e6_actions"]) for case in cases]
        pool, calls = pooled(distributions)
        baselines[label] = reference["summary"].metrics(pool, calls, reference["eta"])
    frozen = {"candidates": {}, "world_order": [case["name"] for case in cases],
              "world_states": [len(case["keys"]) for case in cases], "source": identity(Path(__file__).read_bytes()),
              "protocol": identity(Path(__file__).with_name("MATCHED_ADAM_PROTOCOL.json").read_bytes()),
              "fit_archive": identity(options.fit.read_bytes()), "production_adoption": False}
    counts, result = Counter(), {"completed": False, "rays": {}}
    radius = Fraction(protocol["radius"])
    for label, direction in directions.items():
        progress.update(phase="matched_adam_ray", direction=label)
        ray_started = time.process_time()
        candidates, theoretical, digest = sweep(cases, direction, baselines, reference, counts)
        ray = {"theoretical_best": describe(theoretical, reference["summary"]), "candidates": {},
               "curve_sha256": digest, "CPU_seconds": time.process_time() - ray_started}
        for rule, record in candidates.items():
            name = label + "__" + rule
            parameters = np.array([float(Fraction(float(value)) * record["position"]) for value in direction.ravel()], dtype="<f8").reshape(3, 53)
            squared_norm = sum((Fraction(float(value)) ** 2 for value in parameters.ravel()), Fraction())
            assert squared_norm <= radius ** 2
            content = parameters.tobytes()
            (options.output / (name + ".f64le")).write_bytes(content)
            (options.output / (name + ".actions.private.bin")).write_bytes(record["actions"])
            details = describe(record, reference["summary"])
            details.update(parameters=identity(content), real_affine_actions=identity(record["actions"]),
                           exact_norm_squared=str(squared_norm), exact_radius_pass=True)
            frozen["candidates"][name] = details
            ray["candidates"][rule] = details
        result["rays"][label] = ray
        save(options.output / (label + ".json"), ray)
        print(json.dumps({"direction": label, "candidate_rules": list(candidates), "CPU_seconds": ray["CPU_seconds"]}), flush=True)
    assert len(frozen["candidates"]) <= protocol["maximum_candidates"]
    frozen["candidate_count"] = len(frozen["candidates"])
    result["frozen_candidates"] = save(options.output / "FROZEN_PARAMETERS.private.json", frozen)
    result.update(completed=True, counts=dict(counts), CPU_seconds=time.process_time() - started,
                  baseline_metrics={label: reference["summary"].display(values) for label, values in baselines.items()},
                  new_model_backward_calls=0, new_surrogate_gradient_steps=0, new_worlds=0,
                  finite_exposed_development_only=True, production_adoption=False)
    return result


def interrupted(signum, frame):
    raise TimeoutError("matched control resource limit")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("search", "evaluate"), required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--search", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    if options.phase == "evaluate" and options.search is None:
        parser.error("--search is required for evaluation")
    options.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(Path(__file__).with_name("MATCHED_ADAM_PROTOCOL.json").read_bytes())
    contract = protocol if options.phase == "search" else json.loads(Path(__file__).with_name("EVALUATION_PROTOCOL.json").read_bytes())
    save(options.output / "INTENT.json", {"protocol": protocol, "contract": contract, "sources": {
        name: identity(Path(__file__).with_name(name).read_bytes())
        for name in ("matched_control.py", "search.py", "evaluate.py", "ray_math.py", "reference_data.py", "MATCHED_ADAM_PROTOCOL.json")},
        "input_fit": identity(options.fit.read_bytes()), "provider": "local single-thread CPU after preserved cloud failure"})
    resource.setrlimit(resource.RLIMIT_CPU, (contract["CPU_soft_seconds"], contract["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (contract["address_space_bytes"], contract["address_space_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(contract["wall_seconds"])
    progress, started = {"phase": "validation"}, time.monotonic()
    try:
        result = search_control(options, protocol, progress) if options.phase == "search" else evaluate.execute(options, protocol, progress)
    except BaseException as error:
        result = {"completed": False, "progress": progress, "error": repr(error), "traceback": traceback.format_exc(), "production_adoption": False}
    finally:
        signal.alarm(0)
    result.update(wall_seconds=time.monotonic() - started, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    name = "RESULT.private.json" if options.phase == "search" else "RESULT.json"
    save(options.output / name, result)
    print(json.dumps({key: value for key, value in result.items() if key in ("completed", "error", "progress", "CPU_seconds", "wall_seconds")}), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
