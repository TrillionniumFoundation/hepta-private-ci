"""One frozen stage-B rational solve; no Torch, forward, backward or parameter edits."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types


def check(condition, message):
    if not condition:
        raise ValueError(message)


def boot_read(path, expected):
    p = Path(path)
    check(p.resolve() == p and p.is_file() and 0 < p.stat().st_size <= 1024 ** 2, "bounded bootstrap path")
    before = p.stat()
    raw = p.read_bytes()
    after = p.stat()
    check((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
          == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
          "bootstrap input changed")
    check(hashlib.sha256(raw).hexdigest() == expected["sha256"]
          and ("bytes" not in expected or len(raw) == expected["bytes"]), "bootstrap byte identity")
    return raw


def jsonify(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): jsonify(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [jsonify(v) for v in value]
    return value


def main():
    started, cpu_started = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    check(sys.version_info[:3] == (3, 12, 3) and sys.flags.isolated and sys.flags.no_site,
          "original isolated Python 3.12.3 without site packages")
    sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_CPU, (330, 345))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2, 16 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def expired(signum, frame):
        raise TimeoutError("fixed 300-second signal deadline")
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(300)
    protocol_raw = boot_read(args.protocol, {"sha256": args.protocol_sha256})
    protocol = json.loads(protocol_raw)
    task = Path(protocol["expected_task_directory"])
    check(Path(__file__).resolve() == task / "solve_train.py"
          and Path(args.protocol) == task / "PROTOCOL.declared.public.json"
          and args.output == protocol["expected_output_directory"], "fixed task and output paths")
    check(protocol["schema"] == "hepta.ndu.speech-exact-stage-b-protocol.v1", "fixed protocol schema")
    sources = protocol["sources"]
    names = [r["file"] for r in sources]
    expected = ["scalar_io.py", "scalar_arithmetic.py", "scalar_bounds.py", "scalar_moments.py",
                "scalar_objective.py", "scalar_search.py", "scalar_controls.py", "scalar_input.py", "solve_train.py"]
    check(names == expected, "exact module inventory and import order")
    raw_sources = {r["file"]: boot_read(task / r["file"], r) for r in sources}
    forbidden = []
    def audit(event, arguments):
        if (event.startswith("socket.") or event.startswith("ctypes.")
                or event in ("subprocess.Popen", "os.system", "os.fork", "os.posix_spawn", "pickle.find_class")
                or (event == "import" and arguments[0].split(".")[0]
                    in {"torch", "numpy", "scipy", "requests", "urllib", "http"})):
            forbidden.append(event)
            raise RuntimeError("forbidden stage-B capability: " + event)
    sys.addaudithook(audit)
    for name in names[:-1]:
        module = types.ModuleType(name[:-3])
        module.__file__ = str(task / name)
        sys.modules[module.__name__] = module
        exec(compile(raw_sources[name], module.__file__, "exec"), module.__dict__)
    from scalar_io import Output, cgroup_observation, encode, inventory, pin, read_pinned
    from scalar_bounds import build_bounds, verify_preparation
    from scalar_controls import run_controls
    from scalar_input import load_arm, validate_stage_a
    from scalar_moments import integer_moments, polynomial_at, sample_polynomial
    from scalar_objective import FixedSpeechObjective
    from scalar_search import solve_concave
    inputs_row = {**protocol["inputs_declaration"], "path": str(task / protocol["inputs_declaration"]["file"]),
                  "label": "stage_B_inputs"}
    inputs = json.loads(read_pinned(inputs_row)[0])
    source_rows = [{**r, "path": str(task / r["file"]), "label": "stage_B_source/" + r["file"]}
                   for r in sources]
    constants_row = {**protocol["exact_constants"], "path": str(task / protocol["exact_constants"]["file"]),
                     "label": "exact_preparation"}
    rows = inputs["read_only_inputs"] + source_rows + [inputs_row, constants_row,
            {"path": args.protocol, "label": "stage_B_protocol", **pin(protocol_raw)}]
    check(len(rows) == protocol["read_only_identity_count"]
          and len({r["path"] for r in rows}) == len(rows), "complete unique pinned inventory")
    output = Output(args.output, started)
    result = {"schema": "hepta.ndu.speech-exact-stage-b-result.v1", "protocol_sha256": args.protocol_sha256,
              "inputs_sha256": inputs_row["sha256"], "execution_completed": False, "arms": [],
              "original_files_modified": False, "model_imports": 0, "model_forwards": 0,
              "model_backwards": 0, "scalar_neural_optimizer_steps": 0, "implicit_root_calls": 0,
              "parameters_edited": 0, "validation_or_test_used": False,
              "private_raw_fields_or_moments_published": False, "forbidden_attempts": forbidden,
              "scope": "real function of fixed TRAIN capture z; actual scaled-parameter replay remains separate"}
    failure = None
    try:
        result["cgroup_before"] = cgroup_observation()
        result["identities_before"] = inventory(rows)
        stage_a = validate_stage_a(inputs)
        bounds = build_bounds()
        result["constant_readback"] = verify_preparation(bounds, json.loads(read_pinned(constants_row)[0]))
        result["public_controls"] = run_controls(bounds, lambda r: output.event("public_control", r), output.guard)
        check(result["public_controls"]["control_count"] == 28, "all fixed public controls")
        for declared, old in zip(inputs["arms"], stage_a["records"]):
            arm_started, arm_cpu = time.monotonic(), time.process_time()
            data = load_arm(declared, old, stage_a)
            polynomials, digest = [], hashlib.sha256()
            baseline_bound = Fraction(0)
            for index, length in enumerate(data["lengths"]):
                start, stop = index * 4096, (index + 1) * 4096
                moments = integer_moments(data["z"][start:stop], data["targets"][start:stop], length,
                                          bounds, output.guard)
                digest.update(encode(jsonify(moments)))
                polynomial = sample_polynomial(moments, bounds)
                baseline_bound = max(baseline_bound,
                                     abs(polynomial_at(polynomial["y_coefficients"], Fraction(1))
                                         - data["speech_y"][index]) + bounds["EY"])
                polynomials.append(polynomial)
                if (index + 1) % 8 == 0:
                    output.event("moments", {"arm": declared["arm"], "completed_rows": index + 1})
            check(baseline_bound <= Fraction(1, 500000000000), "captured-real baseline compatibility 2e-12")
            objective = FixedSpeechObjective(data["image_y"], polynomials, bounds, output.guard)
            solve = solve_concave(objective.evaluate, output.guard,
                                  lambda r: output.event("scalar_evaluation", {"arm": declared["arm"], **jsonify(r)}))
            record = {"arm": declared["arm"], "generation": declared["generation"],
                      "capture_sha256": declared["binary"]["sha256"], "valid_coordinates": sum(data["lengths"]),
                      "sample_count": 64, "moment_table_sha256": digest.hexdigest(),
                      "real_baseline_vs_original_Y_absolute_bound": jsonify(baseline_bound),
                      "search": jsonify(solve), "wall_seconds": time.monotonic() - arm_started,
                      "CPU_seconds": time.process_time() - arm_cpu}
            result["arms"].append(record)
            output.event("arm_complete", {"arm": declared["arm"], "status": solve["status"],
                                          "selected_k": jsonify(solve["selected_k"])})
        result["execution_completed"] = True
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)[:500]}
    try:
        result["identities_after"] = inventory(rows)
        result["all_before_after_identities_pass"] = result.get("identities_before") == result["identities_after"]
        check(result["all_before_after_identities_pass"], "complete unchanged before/after inventory")
        result["cgroup_terminal"] = cgroup_observation()
    except Exception as error:
        result["postcheck_failure"] = {"type": type(error).__name__, "message": str(error)[:500]}
        failure = failure or result["postcheck_failure"]
    complete = (failure is None and result["execution_completed"] and len(result["arms"]) == 4)
    resolved = complete and all(r["search"]["resolved"] for r in result["arms"])
    result.update(status=("COMPLETED_ALL_FOUR_GLOBAL_GAPS" if resolved else
                          "COMPLETED_WITH_UNRESOLVED_ARMS" if complete else "FAILED_RETAINED"),
                  failure=failure, all_four_resolved=resolved, wall_seconds=time.monotonic() - started,
                  CPU_seconds=time.process_time() - cpu_started, maximum_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  public_progress_records=output.events,
                  resource_limits={"AS": list(resource.getrlimit(resource.RLIMIT_AS)),
                                   "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
                                   "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE))})
    receipt = output.write("RESULT.public.json", result)
    output.close()
    signal.alarm(0)
    print(json.dumps({"complete": complete, "status": result["status"], "result": receipt}, sort_keys=True))
    return 0 if resolved else 2 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
