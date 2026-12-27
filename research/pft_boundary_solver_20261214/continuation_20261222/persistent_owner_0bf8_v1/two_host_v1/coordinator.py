"""Durable single-coordinator control; H tool calls remain externally explicit."""
import argparse
import importlib.util
import json
import math
import platform
import re
import sys
import time
from pathlib import Path

import numpy as np

from math_core import digest, encode, matrix_payload, matrix_values, validate
from records import canonical, clock, context, frames, load, once, record

SINGLE = {"owner_core.py": "4fd94865e45a2fe8b637c533ed349e57d89112d3fc44f0123d034e8e57801641",
          "run.py": "58314ea46e72ef75ececc5530b917c68ce861d817cfacd53825a7b00362b1286"}
SINGLE_PROTOCOL = "c932264bb7aa2b1d63f264f4aeb0c8998c3cf32c8331076ba3823bb4ce369818"
DATA_SHA = "d40a3f8a856940d6d69582800a20fce8a0c96105429dc7995bade54397cd006b"
TRAJECTORIES_SHA = "7a3b2b98e83234347073ad55a071e9d262b5083880f1e4e3b9e1956b922b48b3"
SOURCES = ("math_core.py", "tty_owner.py", "records.py", "reference.py", "stage.py", "coordinator.py", "PROTOCOL.json")
HERE = Path(__file__).resolve().parent


def np_reference(out):
    path = out / "reference_owner_core.py"
    if digest(path.read_bytes()) != SINGLE["owner_core.py"]:
        raise ValueError("NUMPY_REFERENCE_SOURCE_CHANGED")
    spec = importlib.util.spec_from_file_location("numpy_reference", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def model_at(out):
    model = load(out / "MODEL.json")
    binding = {k: v for k, v in model.items() if k not in ("model_id", "session", "prepared_clock")}
    if digest(canonical(binding)) != model["model_id"]:
        raise ValueError("MODEL_BINDING_CHANGED")
    if any(digest((HERE / n).read_bytes()) != sha for n, sha in model["sources"].items()):
        raise ValueError("CONTROLLER_SOURCE_CHANGED")
    if digest((out / "DATA.npz").read_bytes()) != model["input_sha256"]:
        raise ValueError("INPUT_CHANGED")
    return model


def prepare(args):
    if not re.fullmatch(r"pft2-[a-z0-9-]{1,64}", args.session):
        raise ValueError("SESSION_NAME")
    source = Path(args.single_run)
    bound_raw = (source / "BOUND_PROTOCOL.json").read_bytes()
    bound = json.loads(bound_raw)
    expected = {"mu": 1., "owners": 2, "steps": 24, "shape": [8, 12], "rows": 256, "anchor_rows": 128,
                "source": SINGLE, "registered_protocol_sha256": SINGLE_PROTOCOL}
    if any(bound.get(k) != v for k, v in expected.items()):
        raise ValueError("SINGLE_HOST_FIXTURE_BINDING")
    old_binding = {k: bound[k] for k in ("schema", "input_sha", "mu", "owners", "steps", "source", "registered_protocol_sha256")}
    if digest(json.dumps(old_binding, sort_keys=True).encode()) != bound["model_id"]:
        raise ValueError("SINGLE_MODEL_IDENTITY")
    data_raw = (source / "DATA.npz").read_bytes()
    if digest(data_raw) != bound["input_sha"] or digest(data_raw) != DATA_SHA:
        raise ValueError("SINGLE_DATA_IDENTITY")
    if digest((source / "TRAJECTORIES.npz").read_bytes()) != TRAJECTORIES_SHA:
        raise ValueError("REGISTERED_NUMPY_TRAJECTORIES")
    manifest = load(source / "MANIFEST.json")
    for name in ("DATA.npz", "BOUND_PROTOCOL.json", "TRAJECTORIES.npz", "RESULTS.json"):
        raw = (source / name).read_bytes()
        if manifest[name] != {"bytes": len(raw), "sha256": digest(raw)}:
            raise ValueError("SINGLE_MANIFEST_IDENTITY")
    single_result = load(source / "RESULTS.json")
    if not single_result.get("completed") or not single_result.get("all_gates_passed"):
        raise ValueError("SINGLE_RUN_NOT_ACCEPTED")
    with np.load(source / "DATA.npz", allow_pickle=False) as archive:
        data = {k: archive[k] for k in archive.files}
    js = {k: array.tolist() for k, array in data.items()}
    validate(js, bound["shape"])
    if abs(math.fsum(js["weights"]) - 1) > 1e-13 or abs(math.fsum(js["anchor_weights"]) - .25) > 1e-13:
        raise ValueError("GLOBAL_NORMALIZATION")
    lipschitz = bound["mu"] + .5 * (np.dot(data["weights"], np.sum(data["phi"] ** 2, axis=1)) +
                                     np.dot(data["anchor_weights"], np.sum(data["anchor_phi"] ** 2, axis=1)))
    if abs(bound["step"] - 1 / lipschitz) > 1e-15:
        raise ValueError("REFERENCE_STEP")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    once(out / "DATA.npz", data_raw)
    once(out / "SINGLE_BOUND_PROTOCOL.json", bound_raw)
    once(out / "SINGLE_TRAJECTORIES.npz", (source / "TRAJECTORIES.npz").read_bytes())
    reference_raw = (HERE.parent / "owner_core.py").read_bytes()
    if digest(reference_raw) != SINGLE["owner_core.py"]:
        raise ValueError("FINAL_NUMPY_SOURCE_MISSING")
    once(out / "reference_owner_core.py", reference_raw)
    full = {"shape": bound["shape"], "input_sha256": bound["input_sha"], "data": js}
    once(out / "FULL.json", full)
    shards = {}
    for owner in range(2):
        shard = {"owner": owner, "owners": 2, "shape": bound["shape"], "input_sha256": bound["input_sha"],
                 "training_indices": list(range(owner, bound["rows"], 2)),
                 "anchor_indices": list(range(owner, bound["anchor_rows"], 2)),
                 "data": {k: array[owner::2].tolist() for k, array in data.items()}}
        name = "shard_" + str(owner) + ".json"
        once(out / name, shard)
        shards[str(owner)] = digest((out / name).read_bytes())
    sources = {n: digest((HERE / n).read_bytes()) for n in SOURCES}
    for name in SOURCES:
        once(out / "sources" / name, (HERE / name).read_bytes())
    binding = {"schema": "pft.two-host-persistent.ascii.v1", "sources": sources, "input_sha256": bound["input_sha"],
               "single_bound_sha256": digest(bound_raw), "single_trajectories_sha256": digest((source / "TRAJECTORIES.npz").read_bytes()),
               "single_model_id": bound["model_id"], "shape": bound["shape"], "mu": bound["mu"], "step": bound["step"],
               "steps": 24, "owners": 2, "shards": shards, "full_json_sha256": digest((out / "FULL.json").read_bytes()),
               "hosts": {"0": "rog", "1": "ai395", "central": "rog"}, "backend": "stdlib-scalar-f64"}
    model = {**binding, "model_id": digest(canonical(binding)), "session": args.session, "prepared_clock": clock()}
    once(out / "MODEL.json", model)
    once(out / "states" / "000.json", {"round": 0, "parameters": matrix_payload(np.zeros(bound["shape"]).tolist()),
                                        "previous_state_sha256": None})
    return {"prepared": True, "model_id": model["model_id"], "scientific_iterations_executed": 0}


def bundle(out, model, owner):
    names = ["math_core.py", "tty_owner.py", "MODEL.json", "shard_" + str(owner) + ".json"]
    if owner == 0:
        names += ["reference.py", "FULL.json"]
    files = {}
    for name in names:
        raw = ((HERE if name.endswith(".py") else out) / name).read_bytes()
        files[name] = {"content": raw.decode("ascii"), "sha256": digest(raw)}
    return {"session": model["session"], "files": files}


def requests(out, model, iteration=None, command="evaluate"):
    if command == "evaluate":
        if type(iteration) is not int or not 0 <= iteration < model["steps"]:
            raise ValueError("REQUEST_ROUND")
        state = load(out / "states" / (str(iteration).zfill(3) + ".json"))
        marker = out / "rounds" / (str(iteration).zfill(3) + "_start.json")
        if not marker.exists():
            once(marker, clock())
        fields = {"command": command, "round": iteration, "parameters": state["parameters"]}
    else:
        if command == "stop" and not (out / "states" / "024.json").exists():
            raise ValueError("STOP_BEFORE_COMPLETION")
        fields = {"command": command}
    result = []
    for owner in range(2):
        binding = load(out / ("owner_" + str(owner)) / "BINDING.json")
        name = (("round_" + str(iteration).zfill(3)) if command == "evaluate" else command) + "_owner_" + str(owner) + ".line"
        raw = encode({**context(model, owner), **fields}).encode("ascii")
        once(out / "requests" / name, raw)
        result.append({"owner": owner, "host": binding["host"], "session_id": binding["session_id"],
                       "request_name": name, "request_id": model["session"] + "-" + name[:-5],
                       "bytes": len(raw), "sha256": digest(raw), "data": raw.decode("ascii")})
    return result


def advance(out, model, iteration):
    if type(iteration) is not int or not 0 <= iteration < model["steps"]:
        raise ValueError("ADVANCE_ROUND")
    state_path = out / "states" / (str(iteration).zfill(3) + ".json")
    state = load(state_path)
    b = np.array(matrix_values(state["parameters"]))
    gradient = model["mu"] * b
    contributions, kernel_cpu, kernel_wall = [], 0., 0.
    for owner in range(2):
        replies = frames(out, owner)
        if any(r["kind"] in ("failure", "rejected") for r in replies):
            raise ValueError("OWNER_REJECTION_OR_FAILURE")
        candidates = [r for r in replies if r["kind"] == "gradient" and r["round"] == iteration]
        if len(candidates) != 1:
            raise ValueError("MISSING_OR_DUPLICATE_OWNER_CONTRIBUTION")
        response = candidates[0]
        if response["parameter_sha256"] != state["parameters"]["sha256"] or response["compute_calls"] != iteration + 1:
            raise ValueError("GRADIENT_VERSION_OR_RECOMPUTATION")
        local = np.array(matrix_values(response["gradient"]))
        if list(local.shape) != model["shape"] or not math.isfinite(response["local_loss"]):
            raise ValueError("LOCAL_GRADIENT_SHAPE_OR_LOSS")
        gradient += local
        contributions.append(digest((out / ("owner_" + str(owner)) / "frames" / (str(response["sequence"]).zfill(3) + ".line")).read_bytes()))
        kernel_cpu += response["kernel_cpu"]
        kernel_wall += response["kernel_wall"]
    next_state = {"round": iteration + 1, "parameters": matrix_payload((b - model["step"] * gradient).tolist()),
                  "previous_state_sha256": digest(state_path.read_bytes()), "contribution_sha256": contributions}
    next_path = out / "states" / (str(iteration + 1).zfill(3) + ".json")
    once(next_path, next_state)
    end_path = out / "rounds" / (str(iteration).zfill(3) + "_end.json")
    if not end_path.exists():
        start = load(out / "rounds" / (str(iteration).zfill(3) + "_start.json"))
        end = clock()
        once(end_path, {**end, "observed_round_wall": (end["monotonic_ns"] - start["monotonic_ns"]) / 1e9,
                        "kernel_cpu_sum": kernel_cpu, "kernel_wall_sum": kernel_wall})
    return {"committed_round": iteration, "next_parameter_sha256": next_state["parameters"]["sha256"]}


def finish(out, model):
    ref = np_reference(out)
    with np.load(out / "DATA.npz", allow_pickle=False) as archive:
        data = {k: archive[k] for k in ref.KEYS}
    distributed = np.array([matrix_values(load(out / "states" / (str(r).zfill(3) + ".json"))["parameters"]) for r in range(25)])
    for r in range(24):
        advance(out, model, r)  # exact immutable replay, no second application
    baselines = frames(out, "central")
    if len(baselines) != 1 or baselines[0]["kind"] != "reference" or not baselines[0]["completed"]:
        raise ValueError("CENTRAL_REFERENCE_INCOMPLETE")
    scalar = np.array([matrix_values(p) for p in baselines[0]["trajectory"]])
    if scalar.shape != distributed.shape:
        raise ValueError("REFERENCE_TRAJECTORY_SHAPE")
    if digest((out / "SINGLE_TRAJECTORIES.npz").read_bytes()) != model["single_trajectories_sha256"]:
        raise ValueError("NUMPY_TRAJECTORY_CHANGED")
    with np.load(out / "SINGLE_TRAJECTORIES.npz", allow_pickle=False) as archive:
        central = archive["central_0"]
    np_checks = []
    for r in range(24):
        _, gradient = ref.evaluate(distributed[r], data)
        expected = distributed[r] - model["step"] * (gradient + model["mu"] * distributed[r])
        np_checks.append(float(np.max(np.abs(expected - distributed[r + 1]))))
    errors = {"two_host_vs_numpy_central": float(np.max(np.abs(distributed - central))),
              "two_host_vs_same_kernel_central": float(np.max(np.abs(distributed - scalar))),
              "same_kernel_vs_numpy_central": float(np.max(np.abs(scalar - central))),
              "per_update_numpy_residual": max(np_checks)}
    loss, gradient = ref.evaluate(distributed[-1], data)
    gradient += model["mu"] * distributed[-1]
    residual = float(np.linalg.norm(gradient))
    probability_error = max(float(np.max(np.abs(np.exp(ref.log_probs(data[p + "base"] + data[p + "phi"] @ distributed[-1].T)) -
                                                np.exp(ref.log_probs(data[p + "base"] + data[p + "phi"] @ central[-1].T))))) for p in ("", "anchor_"))
    owners, starts, terminal_observed, tool_ends = {}, [], [], []
    for owner in (0, 1, "central"):
        folder = out / ("owner_" + str(owner))
        status, binding = load(folder / "STATUS.json"), load(folder / "BINDING.json")
        cursor = load(folder / "CURSOR.json")
        if status["status"]["state"] != "exited" or status["status"]["exit_code"] != 0 or not status["output_complete"] or cursor["buffer_hex"]:
            raise ValueError("UNCONFIRMED_SUCCESSFUL_PROCESS_EXIT")
        tools = [load(p) for p in (folder / "tools").glob("*.json")]
        tool_ends.extend(r["finished_unix_ms"] for r in tools)
        start_calls = [r for r in tools if r["phase"] == "start"]
        if not start_calls:
            raise ValueError("MISSING_START_RECEIPT")
        if not any(r["phase"] == "close" for r in tools):
            raise ValueError("MISSING_CLOSE_ATTEMPT_RECEIPT")
        starts.append(min(r["started_unix_ms"] for r in start_calls))
        terminal_observed.append(status["observed_unix_ms"])
        received = frames(out, owner)
        if owner != "central":
            terminal = [r for r in received if r["kind"] == "terminal"]
            if len(received) != 26 or len(terminal) != 1 or not terminal[0]["completed"] or terminal[0]["compute_calls"] != 24 or terminal[0]["completed_rounds"] != 24:
                raise ValueError("OWNER_TERMINAL_COUNTS")
            wrote = [r for r in tools if r["phase"] == "write" and r.get("result", {}).get("complete")]
            names = [r["request_name"] for r in wrote]
            if len(set(names)) != 25:
                raise ValueError("MISSING_SUCCESSFUL_REQUEST_RECEIPTS")
            sent = sum((out / "requests" / name).stat().st_size for name in set(names))
            if terminal[0]["input_bytes"] != sent:
                raise ValueError("OWNER_INPUT_BYTE_MISMATCH")
            terminal_bytes = len(encode(terminal[0]).encode("ascii"))
            if terminal[0]["output_bytes_before_terminal"] + terminal_bytes != cursor["offset"]:
                raise ValueError("OWNER_OUTPUT_BYTE_MISMATCH")
            owners[str(owner)] = {"binding": binding, "ready": received[0], "terminal": terminal[0],
                                  "request_bytes": sent, "response_bytes": cursor["offset"],
                                  "h_elapsed_ms_by_phase": {p: sum(r["elapsed_ms"] for r in tools if r["phase"] == p) for p in ("start", "write", "read", "close")},
                                  "close_receipts": [r for r in tools if r["phase"] == "close"]}
    distinct = (owners["0"]["ready"]["hostname_sha256"] != owners["1"]["ready"]["hostname_sha256"] and
                owners["0"]["binding"]["boot_sha256"] != owners["1"]["binding"]["boot_sha256"])
    rounds = [load(out / "rounds" / (str(r).zfill(3) + "_end.json")) for r in range(24)]
    gates = {"all_iterates_agree": max(errors.values()) <= 1e-11, "final_gradient_small": residual <= 1e-6,
             "output_probabilities_agree": probability_error <= 1e-11, "distinct_host_fingerprints": distinct,
             "central_on_owner_zero_host": baselines[0]["hostname_sha256"] == owners["0"]["ready"]["hostname_sha256"] and
                 baselines[0]["boot_sha256"] == owners["0"]["binding"]["boot_sha256"]}
    result = {"schema": "pft.two-host-persistent.result.v1", "completed": True, "gates": gates, "all_gates_passed": all(gates.values()),
              "model_id": model["model_id"], "scope": "Two configured Linux hosts over authenticated H transport; central coordinator; no decentralized consensus or independent fault-domain proof.",
              "owners": owners, "central_reference": {k: v for k, v in baselines[0].items() if k != "trajectory"},
              "process_starts": {"persistent_owners": 2, "central_reference": 1}, "rounds": rounds,
              "maximum_iterate_errors": errors, "final_gradient_norm": residual,
              "final_objective": loss + model["mu"] * float(np.sum(distributed[-1] ** 2)) / 2,
              "maximum_output_probability_error": probability_error,
              "first_start_to_last_exit_observation_wall": (max(terminal_observed) - min(starts)) / 1000,
              "first_start_to_last_lifecycle_tool_wall": (max(tool_ends) - min(starts)) / 1000,
              "iteration_observation_wall_sum": sum(r["observed_round_wall"] for r in rounds),
              "worker_kernel_cpu_sum": sum(r["kernel_cpu_sum"] for r in rounds),
              "worker_kernel_wall_sum": sum(r["kernel_wall_sum"] for r in rounds),
              "prepared_to_result_wall": (time.monotonic_ns() - model["prepared_clock"]["monotonic_ns"]) / 1e9,
              "timing_scope": "Observed H/orchestrator windows include transport, tool execution and orchestration gaps; they are not raw network RTT. Host process CPU includes interpreter startup up to terminal-frame construction, excluding that final serialization/exit. Central kernel time is measured on rog; no matched-fleet speedup claim.",
              "numerical_scope": "Ordinary F64 diagnostic, not a rigorous interval certificate.",
              "verifier_environment": {"python": platform.python_version(), "numpy": np.__version__}}
    once(out / "RESULTS.json", result)
    np.savez(out / "TRAJECTORIES.npz", distributed=distributed, scalar_central=scalar, numpy_central=central)
    manifest = {str(p.relative_to(out)): {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
                for p in sorted(out.rglob("*")) if p.is_file() and p.name != "MANIFEST.json" and "__pycache__" not in p.parts}
    once(out / "MANIFEST.json", manifest)
    return {"completed": True, "gates": gates, "errors": errors, "final_gradient_norm": residual}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "bundle", "record", "requests", "stop", "abort", "advance", "finish"))
    parser.add_argument("--out", required=True)
    parser.add_argument("--single-run")
    parser.add_argument("--session")
    parser.add_argument("--owner", choices=("0", "1", "central"))
    parser.add_argument("--phase")
    parser.add_argument("--operation")
    parser.add_argument("--round", type=int)
    args = parser.parse_args()
    out = Path(args.out)
    owner = int(args.owner) if args.owner in ("0", "1") else args.owner
    if args.command == "prepare":
        result = prepare(args)
    else:
        model = model_at(out)
        if args.command == "bundle":
            result = bundle(out, model, owner)
        elif args.command == "record":
            result = record(out, model, owner, args.phase, args.operation, json.load(sys.stdin))
        elif args.command in ("requests", "stop", "abort"):
            result = requests(out, model, args.round, "evaluate" if args.command == "requests" else args.command)
        elif args.command == "advance":
            result = advance(out, model, args.round)
        else:
            result = finish(out, model)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
