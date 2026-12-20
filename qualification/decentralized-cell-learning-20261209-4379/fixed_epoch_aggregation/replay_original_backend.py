"""One frozen unit-fixture partition replay of the original HCSN backend.

This harness supplies no authenticated source owner, adoption, or task-utility
claim. The original producer source is copied without changes and hash checked.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import struct
import subprocess
import sys
import time
import traceback


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def write(path, value):
    data = value if isinstance(value, bytes) else canonical(value) + b"\n"
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def read(path):
    return json.loads(path.read_bytes())


def verify_sources(root):
    manifest = read(root / "INPUT_MANIFEST.json")
    for row in manifest["files"]:
        raw = (root / row["path"]).read_bytes()
        if len(raw) != row["bytes"] or digest(raw) != row["sha256"]:
            raise ValueError("frozen input changed: " + row["path"])
    return manifest


def modules(root):
    sys.path.insert(0, str(root / "source"))
    import numpy as np
    import torch
    from qualification.hcsn_adaptive.batched_flow import BatchedFlow, FlowConfig
    from qualification.hcsn_adaptive.budget import Budget, CostLedger
    from qualification.hcsn_streaming.backend import StreamingRidge, decode_state, tensor_record, tensor_restore, validate_statistics
    from qualification.hcsn_streaming.request import request_digest

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    runtime = {"python": platform.python_version(), "torch": torch.__version__,
               "numpy": np.__version__, "machine": platform.machine(), "device": "cpu",
               "dtype": "float64", "torch_threads": 1, "torch_interop_threads": 1}
    return locals()


def ieee(tensor, record):
    item = record(tensor)
    return [int(value).to_bytes(8, "big").hex() for value in item["bits"]]


def decode_tensor(record, torch):
    values = [struct.unpack(">d", bytes.fromhex(value))[0] for value in record["bits_hex"]]
    return torch.tensor(values, dtype=torch.float64).reshape(record["shape"])


def frozen_base(root, env):
    fixture = read(root / "source/codex-rs/hepta-neuron/tests/fixtures/hcsn-streaming-ridge-v1.json")
    raw = bytes.fromhex(fixture["state_hex"])
    if digest(raw) != fixture["state_digest"]:
        raise ValueError("original fixture state digest")
    return fixture, env["decode_state"](raw, fixture["binding"])


def run_case(root, name):
    verify_sources(root)
    env = modules(root)
    torch, record = env["torch"], env["tensor_record"]
    config = read(root / "PROTOCOL.json")
    data, epoch = read(root / "DATA.json"), read(root / "outputs/EPOCH.json")
    if env["runtime"] != epoch["runtime"]:
        raise ValueError("runtime epoch changed")
    fixture, frozen = frozen_base(root, env)
    out = root / "outputs" / name
    out.mkdir(exist_ok=False)
    selected = config["cases"][name]["episode_indices"]
    with torch.random.fork_rng(devices=[]):
        flow = env["BatchedFlow"](env["FlowConfig"](**frozen["backend"]["config"]))
        head = torch.nn.Linear(7, 1, dtype=torch.float64)
    if list(flow.feature_names) != config["feature_names"]:
        raise ValueError("feature namespace differs from the frozen protocol")
    with torch.no_grad():
        for group, module in (("flow", flow), ("readout", head)):
            for label, parameter in module.named_parameters():
                parameter.copy_(env["tensor_restore"](frozen["parameters"][group][label], parameter.shape))
    request = fixture["update_request"]
    request["proposal_id"] = "unit-partition-" + name
    request["scope"]["run_id"] = "unit-partition-" + name
    request["dataset_digest"] = digest((root / "DATA.json").read_bytes())
    request["dataset_bytes"] = len((root / "DATA.json").read_bytes())
    request["budget"]["maximum_dataset_bytes"] = 65536
    request["source_frontier"] = digest(canonical({"local_unit_rows": selected, "epoch": epoch["digest"]}))
    binding = dict(fixture["binding"])
    binding.update(request_digest=env["request_digest"](request),
                   base_checkpoint_digest=digest(canonical(frozen["parameters"])),
                   code_digest=epoch["source_manifest_sha256"], dataset_digest=request["dataset_digest"],
                   runtime_digest=digest(canonical(env["runtime"])))
    ledger = env["CostLedger"](out / "cost.jsonl", env["Budget"](wall_seconds=300), binding["request_digest"])
    ridge = struct.unpack(">d", bytes.fromhex(config["ridge_bits_hex"]))[0]
    model = env["StreamingRidge"](flow, head, batch=len(selected), ridge=ridge, binding=binding, ledger=ledger)
    write(out / "initial.bin", model.snapshot())
    rows = []
    original_active = {label: record(value) for label, value in model.readout.named_parameters()}
    for step, tick in enumerate(data["ticks"]):
        indices = torch.tensor(selected, dtype=torch.int64)
        inputs = decode_tensor(tick["inputs"], torch).index_select(0, indices)
        targets = decode_tensor(tick["targets"], torch).index_select(0, indices)
        boundary = decode_tensor(tick["boundary"], torch).index_select(0, indices)
        dt = struct.unpack(">d", bytes.fromhex(tick["dt_bits_hex"]))[0]
        prediction, features = model.observe(inputs, dt=dt, targets=targets, boundary=boundary)
        for local, episode in enumerate(selected):
            row = {"row_id": data["row_ids"][episode][step], "episode_id": data["episode_ids"][episode],
                   "step": step, "inputs_bits_hex": ieee(inputs[local], record),
                   "boundary_bits_hex": ieee(boundary[local], record), "dt_bits_hex": tick["dt_bits_hex"],
                   "features_bits_hex": ieee(features[local], record),
                   "targets_bits_hex": ieee(targets[local], record),
                   "active_prediction_bits_hex": ieee(prediction[local], record)}
            rows.append(row)
        write(out / f"observe-{step}.json", {"rows": rows[-len(selected):],
              "features": record(features), "targets": record(targets), "prediction": record(prediction),
              "gram": record(model.gram), "cross": record(model.cross)})
        write(out / f"observe-{step}.bin", model.snapshot())
    proposal = model.propose()
    candidate = {"weights_bits_hex": [ieee(row, record) for row in proposal.weight],
                 "bias_bits_hex": ieee(proposal.bias, record)}
    if original_active != {label: record(value) for label, value in model.readout.named_parameters()}:
        raise ValueError("original backend changed active readout")
    write(out / "final.bin", model.snapshot())
    write(out / "CASE.json", {"name": name, "runtime": env["runtime"], "request": request,
          "binding": binding, "epoch_digest": epoch["digest"], "feature_names": list(flow.feature_names),
          "rows": rows, "candidate": candidate, "gram": record(model.gram), "cross": record(model.cross),
          "examples": model.examples, "observations": model.observations, "solves": model.solves,
          "active_readout_unchanged": True, "cost": ledger.snapshot(), "source_authentication_claimed": False,
          "maximum_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    verify_sources(root)
    print(json.dumps({"case": name, "rows": len(rows), "actual_observe_calls": model.observations,
                      "actual_original_propose_calls": model.solves}))


def main_run(root):
    started = time.perf_counter()
    manifest = verify_sources(root)
    env = modules(root)
    torch, record = env["torch"], env["tensor_record"]
    config = read(root / "PROTOCOL.json")
    data = read(root / "DATA.json")
    fixture, frozen = frozen_base(root, env)
    out = root / "outputs"
    out.mkdir(exist_ok=False)
    common = {"source_manifest_sha256": digest(canonical(manifest)), "runtime": env["runtime"],
              "frozen_parameters": frozen["parameters"], "flow_config": frozen["backend"]["config"],
              "observation_law": "LegacyStepInitialActiveRisk", "feature_names": config["feature_names"],
              "target_contract": "original-unit-fixture-absolute-scalar-target", "loss": "sum_squared_error",
              "ridge_bits_hex": config["ridge_bits_hex"], "penalty": "diag(I_features,0_bias)",
              "mask": ["readout.bias", "readout.weight"], "reset": "fresh-config-initial-state-per-episode",
              "source_rows": data["row_ids"], "dataset_sha256": digest((root / "DATA.json").read_bytes()),
              "merge_order": ["episode-0", "episode-1"], "source_authentication_claimed": False}
    common["digest"] = digest(canonical(common))
    write(out / "EPOCH.json", common)

    def launch(name):
        t0 = time.perf_counter()
        with (out / (name + ".stdout")).open("xb") as stdout, (out / (name + ".stderr")).open("xb") as stderr:
            completed = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--root", str(root),
                                       "--case", name], stdout=stdout, stderr=stderr, check=False, timeout=120)
        result = {"name": name, "exit_code": completed.returncode, "elapsed_seconds": time.perf_counter() - t0}
        write(out / (name + ".process.json"), result)
        return result

    processes = [launch("baseline")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        processes += list(pool.map(launch, ["episode-0", "episode-1"]))
    if any(row["exit_code"] != 0 for row in processes):
        raise RuntimeError("original backend child failed; no automatic retry")
    cases = {name: read(out / name / "CASE.json") for name in config["cases"]}
    ridge = struct.unpack(">d", bytes.fromhex(config["ridge_bits_hex"]))[0]
    gram, cross = torch.zeros(8, 8, dtype=torch.float64), torch.zeros(8, 1, dtype=torch.float64)
    seen, accepted = set(), []
    allowed = {row for episode in data["row_ids"] for row in episode}

    def accumulator_digest():
        return digest(canonical({"gram": record(gram), "cross": record(cross), "seen": sorted(seen), "accepted": accepted}))

    def merge(shard, supplied_epoch):
        nonlocal gram, cross, seen, accepted
        if supplied_epoch != common["digest"]:
            raise ValueError("epoch mismatch")
        identifiers = [row["row_id"] for row in shard["rows"]]
        if len(set(identifiers)) != len(identifiers) or seen.intersection(identifiers):
            raise ValueError("duplicate source row")
        if set(identifiers) - allowed or len(identifiers) != shard["examples"]:
            raise ValueError("source coverage mismatch")
        staged_gram = gram + env["tensor_restore"](shard["gram"], (8, 8))
        staged_cross = cross + env["tensor_restore"](shard["cross"], (8, 1))
        if not torch.isfinite(staged_gram).all() or not torch.isfinite(staged_cross).all():
            raise ValueError("nonfinite sum")
        env["validate_statistics"](staged_gram, staged_cross, len(seen) + len(identifiers), ridge)
        gram, cross = staged_gram, staged_cross
        seen, accepted = seen.union(identifiers), accepted + [shard["name"]]

    for name in common["merge_order"]:
        merge(cases[name], common["digest"])
    if seen != allowed:
        raise ValueError("incomplete partition")
    rejections = []
    other_epoch = {key: value for key, value in common.items() if key != "digest"}
    other_epoch["observation_law"] = "PhysicalStepFullPopulationRisk"
    for name, shard, epoch_digest in [
        ("duplicate", {**cases["episode-0"], "name": "duplicate-remapped-delivery"}, common["digest"]),
        ("epoch_mismatch", cases["episode-1"], digest(canonical(other_epoch))),
    ]:
        before = accumulator_digest()
        try:
            merge(shard, epoch_digest)
        except ValueError as error:
            rejections.append({"name": name, "reason": str(error), "before": before,
                               "after": accumulator_digest(), "unchanged": before == accumulator_digest(),
                               "supplied_epoch": epoch_digest, "shard_delivery_name": shard["name"],
                               "source_rows": [row["row_id"] for row in shard["rows"]]})
        else:
            raise ValueError("invalid shard accepted")
    if not all(row["unchanged"] for row in rejections):
        raise ValueError("rejection mutated accumulator")
    penalty = torch.eye(8, dtype=torch.float64) * ridge
    penalty[-1, -1] = 0
    solve_start = time.perf_counter()
    weight = torch.linalg.solve(gram + penalty, cross)
    merge_solve_seconds = time.perf_counter() - solve_start
    merged = {"weights_bits_hex": [ieee(weight[:-1, 0], record)], "bias_bits_hex": ieee(weight[-1], record)}
    proposals = {"baseline_propose": cases["baseline"]["candidate"], "merged_normal_solve": merged}
    order = {row["row_id"]: i for i, row in enumerate(cases["baseline"]["rows"])}
    partition_rows = sorted(cases["episode-0"]["rows"] + cases["episode-1"]["rows"], key=lambda row: order[row["row_id"]])
    for filename, rows in [("FLOAT64_CASES.json", cases["baseline"]["rows"]),
                           ("FLOAT64_PARTITION_CASES.json", partition_rows)]:
        write(out / filename, {"schema": "hepta-streaming-ridge-fp64-cases-v1",
              "feature_names": config["feature_names"], "ridge_bits_hex": config["ridge_bits_hex"],
              "rows": rows, "proposals": proposals, "unit_fixture_only": True,
              "source_authentication_claimed": False, "new_task_episodes": 0})
    write(out / "MERGED.json", {"gram": record(gram), "cross": record(cross), "candidate": merged,
          "ridge_bits_hex": config["ridge_bits_hex"], "ridge_added_once": True,
          "bias_regularized": False, "normalization": "sum", "source_rows": sorted(seen),
          "rejections": rejections, "merge_solve_seconds": merge_solve_seconds,
          "merge_solver_calls": 1, "candidate_owner_admission_claimed": False})
    comparisons = {}
    def compare(name, first, second):
        diff = (first - second).abs()
        scale = 1.0 + torch.maximum(first.abs(), second.abs())
        comparisons[name] = {"exact_bits_equal": record(first) == record(second),
                             "max_absolute_difference": float(diff.max()),
                             "max_scaled_difference": float((diff / scale).max()),
                             "within_preregistered_tolerance": bool((diff <= config["diagnostic_tolerance"] * scale).all())}
    def rows_tensor(rows):
        return torch.tensor([[struct.unpack(">d", bytes.fromhex(x))[0] for x in row["features_bits_hex"]]
                             for row in rows], dtype=torch.float64)
    compare("features", rows_tensor(cases["baseline"]["rows"]), rows_tensor(partition_rows))
    compare("gram", env["tensor_restore"](cases["baseline"]["gram"], (8, 8)), gram)
    compare("cross", env["tensor_restore"](cases["baseline"]["cross"], (8, 1)), cross)
    base_theta = cases["baseline"]["candidate"]["weights_bits_hex"][0] + cases["baseline"]["candidate"]["bias_bits_hex"]
    compare("candidate", torch.tensor([struct.unpack(">d", bytes.fromhex(x))[0] for x in base_theta], dtype=torch.float64), weight[:, 0])
    verify_sources(root)
    result = {"schema": "hepta.hcsn-fixed-epoch-partition-result.v1", "unit_fixture_only": True,
              "passed": all(row["within_preregistered_tolerance"] for row in comparisons.values()),
              "runtime": env["runtime"], "processes": processes, "comparisons": comparisons,
              "rejections": rejections, "new_task_episodes": 0, "new_unique_unit_rows": 0,
              "replayed_existing_unit_rows": 4, "actual_forward_examples": 8, "actual_original_observe_calls": 6,
              "actual_original_propose_calls": 3, "additional_merged_equation_solves": 1,
              "new_backward_calls": 0, "source_authentication_claimed": False,
              "cross_host_distributed_execution_claimed": False, "production_adoption_claimed": False,
              "elapsed_seconds": time.perf_counter() - started,
              "maximum_parent_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(out / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True))
    if not result["passed"]:
        raise RuntimeError("preregistered diagnostic failed; original artifacts retained")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--case", choices=["baseline", "episode-0", "episode-1"])
    arguments = parser.parse_args()
    try:
        if arguments.case:
            run_case(Path(arguments.root), arguments.case)
        else:
            main_run(Path(arguments.root))
    except BaseException:
        traceback.print_exc()
        raise
