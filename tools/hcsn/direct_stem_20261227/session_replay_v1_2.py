"""Local-session replay v1.2 for the explicitly pinned reporting-v2 stack."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import numpy as np
from .consumer import forward_checked, load_direct_stem
from .qualification_helpers import source_pins
from .session_state_v1 import save_snapshot, load_snapshot, numerical_profile

HERE = Path(__file__).resolve().parent
SOURCE_STACK_COMMIT = "20be00585afe3f97c1dcabce32d63e714f314b15"
NUMERIC_SOURCE_PINS = {
    "program.py": "3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562",
    "consumer.py": "a8cc904e3520a1fffb47b15395ff68b2b6f5d1c5a0456cd61110fe530455a0db",
    "upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "upstream/model.py": "ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26",
    "../foundation_20261227/artifacts.py": "9cbe03abfb79acf7a00991c7f9b1f867bd08253b2aa647bd81bb50b2fd44b57f"
}
REPORTING_SOURCE_PINS = {
    "failure_recording.py": "389e6c50f0ab58538ee524e025bf7e03554d5db28bfe0cc392ce4419bd644187",
    "head_patch.py": "e5a2b7780538f700fa44dbefd08b778d5030b1bf5f94ed8da3e2a69d2063ab3d",
    "qualification_helpers.py": "83cfe111c758fdbf7020b543b393686bb0786e9d9c3b597028df0f1ea11380d6",
    "qualification_protocol.json": "7fe72bc06b9a2582d48b0311d9234d19ed323cf1147abdb664836e9d56003834",
    "qualification_reference.py": "2706550c967e750a0839fed435619afe2f11e21775b026d6b2a623abe0aab0e2",
    "qualify.py": "b441e4694b039f1a382c34c55cb661222c758b3019b1e3bfd4b8a7188558341b"
}
EXPECTED_SOURCE_PINS = dict(NUMERIC_SOURCE_PINS, **REPORTING_SOURCE_PINS)



def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    with Path(path).open("x") as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def write_npz(path, data):
    with Path(path).open("xb") as stream:
        np.savez(stream, **data)
    return dict(path=str(path), bytes=Path(path).stat().st_size, sha256=sha(path))


def own_pins():
    names = ("session_state_v1.py", "test_session_state_v1.py",
             "session_replay_v1_2.py", "session_protocol_v1_2.json",
             "test_session_replay_v1_2.py")
    return {name: sha(HERE/name) for name in names}


def inputs():
    return np.random.Generator(np.random.PCG64(2026122703)).uniform(
        -.8, .8, size=(1, 7, 32)).astype(np.float32)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def validate_source_pins(observed):
    require(type(observed) is dict and observed == EXPECTED_SOURCE_PINS,
            "unsupported numeric or reporting source identity")
    return observed


def checked_source_pins():
    # Independently hash every approved path; the helper must report the same set.
    observed = {name: sha(HERE/name) for name in EXPECTED_SOURCE_PINS}
    validate_source_pins(observed)
    require(source_pins() == observed, "reporting helper pin inventory mismatch")
    return observed


def runtime_guard():
    require(sys.flags.optimize == 0, "optimized Python runtime is not permitted")


def configure():
    runtime_guard()
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")


def bind(model, receipt):
    return dict(base_manifest_sha256=receipt["manifest_sha256"],
                consumer_source_sha256=receipt["consumer_source_sha256"],
                head_edit=None, encoder_id="numeric32-uniform-pcg64-v1",
                preprocess_id="identity-f32-box-v1", projection_id="full-native-hidden-v1",
                generation=7, session_id="direct-stem-local-session-v1",
                state_shape=[model.config.layers, 1, model.config.width],
                numerical_profile=numerical_profile(model, "sequential"))


def run_events(model, values, state=None):
    import torch
    collected = {}
    for index in range(values.shape[1]):
        output = forward_checked(model, torch.from_numpy(values[:, index:index+1].copy()),
                                 state=state, scan_mode="sequential")
        state = output["state"]
        tensors = dict(hidden=output["hidden"],
                       **{"head."+key: value for key, value in output["heads"].items()})
        for key, value in tensors.items():
            collected.setdefault(key, []).append(value.detach().numpy().copy())
    packed = {key: np.concatenate(value, axis=1) for key, value in collected.items()}
    packed["b"] = np.stack([pair[0].detach().numpy() for pair in state])
    packed["ready"] = np.stack([pair[1].detach().numpy() for pair in state])
    require(all(np.isfinite(value).all() for value in packed.values()), "nonfinite forward")
    require(all(parameter.grad is None and not parameter.requires_grad
                for parameter in model.parameters()), "gradient contract")
    return packed


def comparison(actual, full, start, stop, include_state):
    details = {}
    for key, value in actual.items():
        if key in ("b", "ready"):
            if not include_state:
                continue
            expected = full[key]
        else:
            expected = full[key][:, start:stop]
        matching_shape = value.shape == expected.shape
        exact = (matching_shape and value.dtype == expected.dtype and
                 value.tobytes(order="C") == expected.tobytes(order="C"))
        maximum = (float(np.max(np.abs(value.astype(np.float64) -
                                       expected.astype(np.float64))))
                   if matching_shape else None)
        details[key] = dict(exact_bytes=bool(exact), max_abs=maximum,
                           dtype_match=value.dtype == expected.dtype)
    return dict(passed=all(item["exact_bytes"] for item in details.values()), outputs=details)


def reject_wrong_bindings(path, binding):
    checks = {}
    changes = {
        "model": ("base_manifest_sha256", "0"*64),
        "consumer": ("consumer_source_sha256", "0"*64),
        "head": ("head_edit", dict(manifest_sha256="3"*64, arrays_sha256="4"*64)),
        "generation": ("generation", 8), "session": ("session_id", "different-session"),
        "encoder": ("encoder_id", "different-encoder"),
        "preprocess": ("preprocess_id", "different-preprocess"),
        "projection": ("projection_id", "different-projection"),
    }
    for name, (key, value) in changes.items():
        changed = copy.deepcopy(binding)
        changed[key] = value
        try:
            load_snapshot(path, expected_binding=changed, expected_next_event_index=3)
        except ValueError:
            checks[name] = True
        else:
            checks[name] = False
    changed = copy.deepcopy(binding)
    changed["numerical_profile"]["torch_num_threads"] = 4
    for name, expected, position in (("profile", changed, 3), ("cursor", binding, 4)):
        try:
            load_snapshot(path, expected_binding=expected, expected_next_event_index=position)
        except ValueError:
            checks[name] = True
        else:
            checks[name] = False
    return checks


def stage(name, model_path, output):
    started, cpu = time.perf_counter(), time.process_time()
    sources = checked_source_pins()
    configure()
    model, receipt = load_direct_stem(model_path)
    protocol = json.loads((HERE/"session_protocol_v1_2.json").read_text())
    require(receipt["preset"] == "0.1B", "preset mismatch")
    require(receipt["assigned_scalars"] == protocol["model"]["actual_parameters"], "count mismatch")
    require(receipt["manifest_sha256"] == protocol["model"]["base_manifest_sha256"], "base identity mismatch")
    binding, values = bind(model, receipt), inputs()
    report = dict(stage=name, pid=os.getpid(), python_optimize_flag=sys.flags.optimize,
                  load=receipt, binding=binding,
                  input_sha256=hashlib.sha256(values.tobytes()).hexdigest(),
                  source_pins=own_pins(), numeric_consumer_source_pins=dict(NUMERIC_SOURCE_PINS),
                  reporting_v2_source_pins=dict(REPORTING_SOURCE_PINS),
                  source_stack_main_commit=SOURCE_STACK_COMMIT,
                  verified_source_pins=checked_source_pins())
    snapshot = output/"session_after_3.npz"
    if name == "baseline":
        result = run_events(model, values)
        report["raw"] = write_npz(output/"baseline_outputs.npz", result)
        report["passed"] = True
    elif name == "prefix":
        result = run_events(model, values[:, :3])
        report["snapshot"] = save_snapshot(snapshot, result["b"], result["ready"],
                                          next_event_index=3, binding=binding)
        before = sha(snapshot)
        try:
            save_snapshot(snapshot, result["b"], result["ready"],
                          next_event_index=3, binding=binding)
        except FileExistsError:
            report["overwrite_rejected_and_unchanged"] = sha(snapshot) == before
        else:
            report["overwrite_rejected_and_unchanged"] = False
        with np.load(output/"baseline_outputs.npz", allow_pickle=False) as full:
            report["comparison"] = comparison(result, full, 0, 3, False)
        report["raw"] = write_npz(output/"prefix_outputs.npz", result)
        report["passed"] = (report["comparison"]["passed"] and
                            report["overwrite_rejected_and_unchanged"])
    elif name == "resume":
        import torch
        report["identity_rejections"] = reject_wrong_bindings(snapshot, binding)
        b, ready, report["snapshot"] = load_snapshot(
            snapshot, expected_binding=binding, expected_next_event_index=3)
        state = [(torch.from_numpy(b[i].copy()), torch.from_numpy(ready[i].copy()))
                 for i in range(model.config.layers)]
        result = run_events(model, values[:, 3:], state)
        with np.load(output/"baseline_outputs.npz", allow_pickle=False) as full:
            report["comparison"] = comparison(result, full, 3, 7, True)
        report["raw"] = write_npz(output/"resumed_outputs.npz", result)
        report["passed"] = (report["comparison"]["passed"] and
                            all(report["identity_rejections"].values()))
    else:
        raise ValueError("unknown stage")
    report.update(internal_wall_seconds=time.perf_counter()-started,
                  internal_cpu_seconds=time.process_time()-cpu,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                  gradients=False, optimizer_steps=0, device="cpu",
                  gpu_visibility={key: os.environ.get(key) for key in
                                  ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES",
                                   "ROCR_VISIBLE_DEVICES")})
    require(checked_source_pins() == sources, "source stack changed during replay")
    write_json(output/(name+".json"), report)
    if not report["passed"]:
        raise AssertionError(name+" gate failed")


def orchestrate(model_path, output):
    runtime_guard()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = dict(schema="hepta.hcsn.local-session-replay-receipt.v1.2", passed=False,
                  protocol_sha256=sha(HERE/"session_protocol_v1_2.json"),
                  source_pins=own_pins(), numeric_consumer_source_pins=dict(NUMERIC_SOURCE_PINS),
                  reporting_v2_source_pins=dict(REPORTING_SOURCE_PINS),
                  source_stack_main_commit=SOURCE_STACK_COMMIT,
                  verified_source_pins=checked_source_pins(), phases=[],
                  scope="research-local same-profile CPU continuation; no owner/fencing authority")
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", HIP_VISIBLE_DEVICES="",
               ROCR_VISIBLE_DEVICES="", PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0")
    try:
        for name in ("unit_tests", "baseline", "prefix", "resume"):
            if name == "unit_tests":
                command = [sys.executable, "-m", "unittest",
                           "tools.hcsn.direct_stem_20261227.test_session_state_v1",
                           "tools.hcsn.direct_stem_20261227.test_session_replay_v1_2", "-v"]
            else:
                command = [sys.executable, "-m", __spec__.name, "--stage", name,
                           "--model", str(model_path), "--output", str(output)]
            wall = time.perf_counter()
            usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            with (output/(name+".stdout")).open("xb") as stdout, (output/(name+".stderr")).open("xb") as stderr:
                completed = subprocess.run(command, env=env, stdout=stdout, stderr=stderr, timeout=180)
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            report["phases"].append(dict(stage=name, exit_code=completed.returncode,
                external_wall_seconds=time.perf_counter()-wall,
                external_cpu_seconds=after.ru_utime+after.ru_stime-usage.ru_utime-usage.ru_stime))
            if completed.returncode:
                raise RuntimeError(name+" process failed; logs retained")
        stages = {name: json.loads((output/(name+".json")).read_text())
                  for name in ("baseline", "prefix", "resume")}
        report["distinct_process_ids"] = [value["pid"] for value in stages.values()]
        report["passed"] = (all(value["passed"] for value in stages.values()) and
                            len(set(report["distinct_process_ids"])) == 3)
        report["replay"] = stages["resume"]["comparison"]
        report["identity_rejections"] = stages["resume"]["identity_rejections"]
        report["snapshot"] = stages["resume"]["snapshot"]
        report["input_sha256"] = stages["resume"]["input_sha256"]
    except BaseException as error:
        report["error"] = type(error).__name__+": "+str(error)
        raise
    finally:
        report["orchestration_wall_seconds"] = time.perf_counter()-started
        report["external_child_cpu_seconds"] = sum(row["external_cpu_seconds"] for row in report["phases"])
        write_json(output/"execution.json", report)
    if not report["passed"]:
        raise AssertionError("session replay did not pass")
    print(json.dumps(dict(passed=True, output=str(output), execution_sha256=sha(output/"execution.json"))))


def main():
    runtime_guard()
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--stage", choices=("orchestrate", "baseline", "prefix", "resume"),
                        default="orchestrate")
    args = parser.parse_args()
    if args.stage == "orchestrate":
        orchestrate(args.model, args.output)
    else:
        stage(args.stage, args.model, args.output)


if __name__ == "__main__":
    main()



