"""Train and cold-score a scoped BatchedFlow readout in a separate research process."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import struct
import sys
import tempfile

import numpy as np
import torch

from qualification.hcsn_adaptive.batched_flow import BatchedFlow, FlowConfig
from qualification.hcsn_adaptive.budget import Budget, CostLedger
from qualification.hcsn_streaming.backend import (
    StreamingRidge, canonical, decode_state, parse_json, tensor_record, tensor_restore, validate_geometry,
)
from qualification.hcsn_streaming.backend_tests import binding, candidate_record, update_request
from qualification.hcsn_streaming.request import request_digest


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_bytes(canonical(value) + b"\n")


def sources(repo):
    paths = ["qualification/hcsn_adaptive/" + x + ".py" for x in
             ("__init__", "batched_flow", "finite_control", "flow_semantics", "impulse_execution", "budget")]
    paths += ["qualification/hcsn_training/__init__.py", "qualification/hcsn_training/population_generator.py",
              "qualification/hcsn_streaming/__init__.py", "qualification/hcsn_streaming/backend_tests.py",
              "qualification/hcsn_streaming/backend.py", "qualification/hcsn_streaming/request.py"]
    return {p: digest((repo / p).read_bytes()) for p in paths}


def parent():
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(14)
        flow = BatchedFlow(FlowConfig(input_size=2, content_size=2, bins=4, stages=2))
        head = torch.nn.Linear(len(flow.feature_names), 1, dtype=torch.float64)
    validate_geometry(flow)
    return flow, head


def basis(flow, repo):
    return {"config": asdict(flow.config), "ordered_features": list(flow.feature_names),
            "ordered_physical_features": list(flow.physical_feature_names),
            "buffers": {k: tensor_record(t) for k, t in flow.named_buffers()},
            "source_sha256": sources(repo), "dtype": "cpu.float64",
            "sampling": "two 2-row batches; durations 25000 and 50000 microseconds; right-endpoint output",
            "dataset_encoding": "little-endian f64; per tick 4 inputs then 2 wall values then 2 labels"}


def state_record(flow, head):
    start = flow.initial_state(2)
    return {"flow": {k: tensor_record(t) for k, t in flow.named_parameters()},
            "readout": candidate_record(head), "density": tensor_record(start.density),
            "boundary": tensor_record(start.boundary), "initial_time_micros": start.time_micros}


def examples(seed, episodes):
    rng = np.random.default_rng(seed)
    x = rng.uniform(-.8, .8, (episodes, 2, 2, 2))
    walls = rng.uniform(-.16, .16, (episodes, 2, 2))
    target = .3*x[..., 0] - .2*x[..., 1] + .1*walls
    a = np.concatenate((x.reshape(episodes, 2, 4), walls, target), axis=2)
    return a.astype("<f8").tobytes()


def batches(blob):
    for episode in np.frombuffer(blob, dtype="<f8").reshape(-1, 2, 8).copy():
        yield [(torch.from_numpy(row[:4].reshape(2, 2)), torch.from_numpy(row[4:6]),
                torch.from_numpy(row[6:, None]), dt) for row, dt in zip(episode, (.025, .050))]


def runtime():
    return {"torch": torch.__version__, "numpy": np.__version__, "python": platform.python_version(),
            "machine": platform.machine()}


def train(root, repo):
    root.mkdir(exist_ok=False)
    support, held = examples(811043, 1), examples(811044, 12)
    assert len(support) == 128 and len(held) == 1536
    (root/"support.bin").write_bytes(support)
    (root/"held.bin").write_bytes(held)
    flow, head = parent()
    graph, base = basis(flow, repo), state_record(flow, head)
    spec = {"graph": graph, "graph_digest": digest(canonical(graph)), "base": base,
            "support": digest(support), "holdout": digest(held), "runtime": runtime(),
            "training_episodes": 1, "held_episodes": 12, "support_seed": 811043, "held_seed": 811044}
    req = update_request()
    req["dataset_digest"] = digest(support)
    bound = binding()
    bound.update(request_digest=request_digest(req), dataset_digest=digest(support),
                 base_checkpoint_digest=digest(canonical({"base": base, "basis": graph})),
                 code_digest=digest(canonical(graph["source_sha256"])), runtime_digest=digest(canonical(runtime())))
    spec["binding"] = bound
    spec["request"] = req
    # Sealed graph, population start, input scope and held partition precede the fit.
    save(root/"contract.json", spec)
    contract_digest = digest((root/"contract.json").read_bytes())
    ledger = CostLedger(root/"training-cost.jsonl", Budget(wall_seconds=300), bound["request_digest"])
    model = StreamingRidge(flow, head, batch=2, ridge=.01, binding=bound, ledger=ledger)
    for episode in batches(support):
        for x, wall, target, dt in episode:
            model.observe(x, dt=dt, targets=target, boundary=wall)
    out = model.propose()
    snap = model.snapshot()
    fixture = {"binding": bound, "state_hex": snap.hex(), "state_digest": digest(snap),
               "parameters_digest": digest(canonical(decode_state(snap, bound)["parameters"])),
               "time_micros": model.state.time_micros, "candidate_readout": candidate_record(out),
               "update_request": req, "origin": "fresh held-split shadow qualification"}
    save(root/"fixture.json", fixture)
    print(contract_digest)


def admit(spec, raw, pin, repo, root):
    if digest(raw) != pin:
        raise ValueError("candidate digest mismatch")
    flow, initial = parent()
    expected_graph = basis(flow, repo)
    if (canonical(expected_graph) != canonical(spec["graph"]) or digest(canonical(expected_graph)) != spec["graph_digest"]
            or runtime() != spec["runtime"]):
        raise ValueError("encoder graph, feature order or runtime mismatch")
    raw_base = state_record(flow, initial)
    if (raw_base != spec["base"]
            or digest(canonical({"base": raw_base, "basis": expected_graph})) != spec["binding"]["base_checkpoint_digest"]):
        raise ValueError("base identity mismatch")
    support = (root/"support.bin").read_bytes()
    if (len(support) != spec["request"]["dataset_bytes"] or digest(support) != spec["support"]
            or spec["support"] != spec["binding"]["dataset_digest"] or spec["support"] != spec["request"]["dataset_digest"]
            or request_digest(spec["request"]) != spec["binding"]["request_digest"]):
        raise ValueError("training scope mismatch")
    values = parse_json(raw)
    if set(values) != {"flow", "readout"} or values["flow"] != raw_base["flow"]:
        raise ValueError("frozen encoder changed")
    if set(values["readout"]) != set(raw_base["readout"]):
        raise ValueError("readout schema mismatch")
    new_head = torch.nn.Linear(initial.in_features, initial.out_features, dtype=torch.float64)
    new_head.load_state_dict({k: tensor_restore(values["readout"][k], v.shape)
                              for k, v in initial.named_parameters()}, strict=True)
    return flow, initial, new_head


def score(root, repo, contract_pin, candidate_pin, candidate_path):
    contract = (root/"contract.json").read_bytes()
    if digest(contract) != contract_pin:
        raise ValueError("independent contract hash mismatch")
    spec = parse_json(contract)
    raw = candidate_path.read_bytes()
    flow, base, head = admit(spec, raw, candidate_pin, repo, root)
    frozen = candidate_record(base)
    held = (root/"held.bin").read_bytes()
    if digest(held) != spec["holdout"] or spec["holdout"] == spec["support"]:
        raise ValueError("held data identity mismatch")
    support_rows = np.frombuffer((root/"support.bin").read_bytes(), '<f8').reshape(-1,8)
    held_rows = np.frombuffer(held,'<f8').reshape(-1,8)
    assert not {tuple(t) for t in support_rows}.intersection(tuple(t) for t in held_rows)
    predictions = []
    with tempfile.TemporaryDirectory() as cost:
        for i, episode in enumerate(batches(held)):
            models = []
            for name, h in (("base",base), ("direct",head)):
                ledger = CostLedger(Path(cost)/f"{i}-{name}", Budget(wall_seconds=300), spec["binding"]["request_digest"])
                models.append(StreamingRidge(flow, h, batch=2, ridge=.01, binding=spec["binding"], ledger=ledger))
            for x, wall, truth, dt in episode:
                a, fa = models[0].observe(x, dt=dt, boundary=wall)
                b, fb = models[1].observe(x, dt=dt, boundary=wall)
                if not torch.equal(fa, fb) or not torch.equal(b, head(fa)):
                    raise ValueError("encoder features or candidate prediction disagree")
                predictions.extend(zip(truth[:,0].tolist(), a[:,0].tolist(), b[:,0].tolist()))
            assert all(m.examples == 0 and m.solves == 0 for m in models)
    assert candidate_record(base) == frozen
    controls = []
    for kind in ("candidate_digest", "feature_order", "frozen_parameter", "support_digest"):
        altered = parse_json(contract)
        changed = raw
        pin = candidate_pin
        if kind == "candidate_digest":
            changed += b" "
        elif kind == "feature_order":
            altered["graph"]["ordered_features"].reverse()
            altered["graph_digest"] = digest(canonical(altered["graph"]))
        elif kind == "frozen_parameter":
            obj = parse_json(raw)
            obj["flow"]["drive.bias"]["bits"][0] ^= 1
            changed = canonical(obj)
            pin = digest(changed)
        else:
            altered["support"] = altered["holdout"]
        try:
            admit(altered, changed, pin, repo, root)
        except ValueError as e:
            controls.append([kind, str(e)])
        else:
            raise AssertionError(kind)
    vals = np.asarray(predictions)
    result = {"candidate":candidate_pin,"contract":contract_pin,"scope":"isolated research shadow, DENY_ALL",
              "support_examples":4,"held_trajectories":24,"held_predictions":len(vals),
              "graph_digest":spec["graph_digest"],"base_checkpoint_digest":spec["binding"]["base_checkpoint_digest"],
              "support_digest":spec["support"],"held_digest":spec["holdout"],"runtime":runtime(),
              "base_mse":float(np.mean((vals[:,0]-vals[:,1])**2)),"candidate_mse":float(np.mean((vals[:,0]-vals[:,2])**2)),
              "max_change":float(np.max(abs(vals[:,1]-vals[:,2]))),"all_paired_features_exactly_equal":True,
              "cold_native_weight_predictions":predictions,"rejections":controls}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["train","score"])
    p.add_argument("root",type=Path)
    p.add_argument("repo",type=Path)
    p.add_argument("--contract");p.add_argument("--candidate");p.add_argument("--payload",type=Path)
    a=p.parse_args()
    if a.mode=="train":
        train(a.root,a.repo)
    else:
        score(a.root,a.repo,a.contract,a.candidate,a.payload)
