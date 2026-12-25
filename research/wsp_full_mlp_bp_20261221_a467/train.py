# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Frozen full-MLP Adam baselines on E6 one-step policy-evaluation targets."""
import argparse
import copy
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time
import numpy as np
from network import KEYS, from_model, parameters, loss_and_gradient, gradient_check

RATES = (("adam_lr1e3", 1e-3), ("adam_lr3e4", 3e-4))
STEPS = 5000
BATCH = 256
SNAPSHOTS = (1000, 5000)
SEED = 46720261221


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, value):
    raw = value if isinstance(value, bytes) else encoded(value)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise RuntimeError("write readback mismatch")
    return pin(raw)


def read_bound(root, item):
    raw = (root/item["file"]).read_bytes()
    if pin(raw) != {k: item[k] for k in ("bytes", "sha256")}:
        raise ValueError("input identity mismatch: " + item["file"])
    return raw


def open_dataset(index_path):
    index_raw = index_path.read_bytes()
    index = json.loads(index_raw)
    root = index_path.parent
    model_raw = read_bound(root, index["model"])
    model = json.loads(gzip.decompress(model_raw) if model_raw[:2] == b"\x1f\x8b" else model_raw)
    worlds = index["worlds"]
    if len(worlds) != 177 or any(w["group"] != "development177" for w in worlds):
        raise ValueError("only the fixed 177 development worlds may be used for training")
    xs, targets, masks, oldouts, counts = [], [], [], [], []
    for world in worlds:
        n = world["states"]
        arrays = {}
        for key, width, dtype in (("x", 85, "<f8"), ("learned", 6, "<f8"),
                                  ("independent", 6, "<f8"), ("legal", 6, "u1"), ("out", 4, "<f8")):
            raw = read_bound(root, world["files"][key])
            arrays[key] = np.frombuffer(raw, dtype=dtype).reshape(n, width)
            if not np.isfinite(arrays[key]).all():
                raise ValueError("nonfinite dataset field")
        if not np.isin(arrays["legal"], [0, 1]).all():
            raise ValueError("nonboolean legal mask")
        xs.append(arrays["x"])
        targets.append(np.stack((arrays["learned"], arrays["independent"]), axis=1))
        masks.append(arrays["legal"])
        oldouts.append(arrays["out"])
        counts.append(n)
    return index, model, np.concatenate(xs), np.concatenate(targets), np.concatenate(masks), np.concatenate(oldouts), np.array(counts)


def baseline_qualification(net, x, oldout, mask):
    mismatch, maximum, changed_words = 0, 0.0, 0
    for row, reference, legal in zip(x, oldout, mask):
        actual = net["w2"] @ np.tanh(net["w1"] @ row+net["b1"])+net["b2"]
        maximum = max(maximum, float(np.max(np.abs(actual-reference))))
        changed_words += int(np.count_nonzero(actual.view(np.uint64) != reference.view(np.uint64)))
        actions = []
        for out in (actual, reference):
            p = 1/(1+np.exp(-np.clip(out[3], -700, 700)))
            q = np.r_[0., out[:3], 1-2*p, 2*p-1]
            actions.append(int(np.argmax(np.where(legal, q, -np.inf))))
        mismatch += actions[0] != actions[1]
    return {"states": len(x), "scalar_full_MLP_forward_rows": len(x),
            "E6_action_mismatches": int(mismatch), "E6_output_word_differences": changed_words,
            "maximum_abs_output_difference": maximum, "passed": mismatch == 0 and maximum <= 1e-10}


def full_loss(net, x, targets, mask, counts):
    values, offset = [], 0
    for count in counts:
        end = offset+int(count)
        values.append(loss_and_gradient(net, x[offset:end], targets[offset:end], mask[offset:end], False))
        offset = end
    return float(np.mean(values))


def freeze(args):
    index, model, x, targets, mask, oldout, counts = open_dataset(args.index)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    sources = {name: pin((Path(__file__).parent/name).read_bytes()) for name in ("network.py", "train.py", "prepare_index.py")}
    protocol = {"schema": "hepta.full-mlp-bp.e6-evaluation-targets.v1",
        "input_index": pin(args.index.read_bytes()), "source_files": sources,
        "initial_model": index["model"], "worlds": 177, "states": len(x),
        "editable_parameters": 4324, "editable": "all MLP W1/b1/W2/b2; analytic core fixed",
        "loss": "equal-law mean legal-action MSE to Q^{E6}, equal world weight and uniform states within world",
        "action_map": "[0,o0,o1,o2,1-2*sigmoid(o3),2*sigmoid(o3)-1]",
        "optimizer": "Adam, beta1=.9 beta2=.999 epsilon=1e-8, no weight decay, no gradient clipping",
        "learning_rates": list(RATES), "steps_per_rate": STEPS, "batch_size": BATCH,
        "snapshots": list(SNAPSHOTS), "rng": "NumPy PCG64, shared frozen index schedule for both rates", "seed": SEED,
        "compute_dtype": "float64", "numpy_version": np.__version__,
        "quality_selection": "retain all four checkpoints; no validation or heldout selection",
        "new_world_generation": "only after these and the direct-edit candidate family are frozen",
        "cost_scope": "backprop, forward rows, gradient check, full development loss and baseline qualification counted separately",
        "comparison_limit": "4,324-parameter value-regression BP vs 49-parameter constrained editing; distinct objectives and parameter supports",
        "production_write": False, "CPU_cap_seconds": 600, "wall_cap_seconds": 900,
        "memory_cap_bytes": 2*1024**3, "BLAS_threads": 1}
    offsets = np.r_[0, np.cumsum(counts)[:-1]]
    rng = np.random.default_rng(SEED)
    chosen_worlds = rng.integers(0, len(counts), size=(STEPS, BATCH))
    schedule = (offsets[chosen_worlds]+rng.integers(0, counts[chosen_worlds])).astype("<u4")
    protocol["schedule"] = save(output/"BATCH_INDICES.u32le.gz", gzip.compress(schedule.tobytes(), mtime=0))
    protocol["schedule_raw"] = pin(schedule.tobytes())
    save(output/"PROTOCOL.json", protocol)
    print(json.dumps({"protocol": pin((output/"PROTOCOL.json").read_bytes()), "states": len(x), "worlds": len(counts)}))


def run(args):
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        if os.environ.get(key) != "1":
            raise ValueError("fixed single-thread environment required: " + key)
    resource.setrlimit(resource.RLIMIT_CPU, (600, 605))
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("frozen wall cap")))
    signal.alarm(900)
    began, cpu = time.monotonic(), time.process_time()
    protocol_raw = (args.output/"PROTOCOL.json").read_bytes()
    if pin(protocol_raw)["sha256"] != args.protocol_sha256:
        raise ValueError("protocol changed")
    protocol = json.loads(protocol_raw)
    if protocol["input_index"] != pin(args.index.read_bytes()):
        raise ValueError("input index changed")
    for name, identity in protocol["source_files"].items():
        if pin((Path(__file__).parent/name).read_bytes()) != identity:
            raise ValueError("source changed after freeze")
    index, model, x, targets, mask, oldout, counts = open_dataset(args.index)
    initial = from_model(model)
    original_parameters = parameters(initial)
    qualification = baseline_qualification(initial, x, oldout, mask)
    save(args.output/"BASELINE_QUALIFICATION.json", qualification)
    if not qualification["passed"]:
        raise RuntimeError("original E6 full MLP does not reproduce the source actions")
    gradient = gradient_check(initial, x[:64], targets[:64], mask[:64])
    save(args.output/"GRADIENT_CHECK.json", gradient)
    if not gradient["all_passed"] or parameters(initial) != original_parameters:
        raise RuntimeError("actual-network backprop gradient validation failed")
    schedule_raw = (args.output/"BATCH_INDICES.u32le.gz").read_bytes()
    if pin(schedule_raw) != protocol["schedule"]:
        raise ValueError("minibatch schedule changed")
    schedule_raw = gzip.decompress(schedule_raw)
    if pin(schedule_raw) != protocol["schedule_raw"]:
        raise ValueError("decoded schedule changed")
    schedule = np.frombuffer(schedule_raw, dtype="<u4").reshape(STEPS, BATCH)
    baseline_loss = full_loss(initial, x, targets, mask, counts)
    result = {"baseline_development_loss": baseline_loss, "arms": {},
              "cost": {"baseline_qualification_forward_rows": len(x),
                       "gradient_check_forward_rows": gradient["forward_rows"],
                       "full_development_loss_forward_rows": len(x),
                       "training_forward_rows": 0, "backprop_rows": 0, "optimizer_steps": 0}}
    for label, rate in RATES:
        net = {k: initial[k].copy() for k in KEYS}
        m, v = ({k: np.zeros_like(net[k]) for k in KEYS} for _ in range(2))
        start, start_cpu = time.monotonic(), time.process_time()
        trace = (args.output/(label+"_TRACE.jsonl")).open("x")
        try:
            for step, rows in enumerate(schedule, 1):
                loss, grads = loss_and_gradient(net, x[rows], targets[rows], mask[rows])
                for key in KEYS:
                    m[key] = .9*m[key]+.1*grads[key]
                    v[key] = .999*v[key]+.001*np.square(grads[key])
                    net[key] -= rate*(m[key]/(1-.9**step))/(np.sqrt(v[key]/(1-.999**step))+1e-8)
                if any(not np.isfinite(value).all() for value in net.values()):
                    raise FloatingPointError("nonfinite Adam parameters")
                result["cost"]["training_forward_rows"] += BATCH
                result["cost"]["backprop_rows"] += BATCH
                result["cost"]["optimizer_steps"] += 1
                if step % 100 == 0:
                    trace.write(json.dumps({"step": step, "batch_loss_before_update": loss})+"\n")
                    trace.flush()
                if step in SNAPSHOTS:
                    name = label+"_step"+str(step)
                    directory = args.output/name
                    directory.mkdir()
                    checkpoint = copy.deepcopy(model)
                    checkpoint["network"] = {k: net[k].tolist() for k in KEYS}
                    raw = parameters(net)
                    before = np.frombuffer(original_parameters, dtype="<f8")
                    after = np.frombuffer(raw, dtype="<f8")
                    arm = {"steps": step, "learning_rate": rate,
                           "parameters": save(directory/"PARAMETERS.f64le", raw),
                           "model": save(directory/"MODEL.json", checkpoint),
                           "development_loss": full_loss(net, x, targets, mask, counts),
                           "delta_l2": float(np.linalg.norm(after-before)),
                           "changed_parameter_words": int(np.count_nonzero(after.view(np.uint64) != before.view(np.uint64))),
                           "cumulative_fit_wall_seconds": time.monotonic()-start,
                           "cumulative_fit_CPU_seconds": time.process_time()-start_cpu,
                           "quality_admission": False, "heldout_evaluation_required": True}
                    result["cost"]["full_development_loss_forward_rows"] += len(x)
                    save(directory/"RESULT.json", arm)
                    result["arms"][name] = arm
                    print(json.dumps({"saved": name, "development_loss": arm["development_loss"]}), flush=True)
        finally:
            trace.close()
    result.update(completed=True, protocol=pin(protocol_raw), input_index=protocol["input_index"],
                  CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-began,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  model_backpropagation=True, model_parameter_count=4324,
                  new_worlds_seen=0, production_adoption=False)
    save(args.output/"RESULT.json", result)
    print(json.dumps({"completed": True, "arms": list(result["arms"]), "cost": result["cost"],
                      "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("freeze", "run"))
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol-sha256")
    args = parser.parse_args()
    freeze(args) if args.phase == "freeze" else run(args)
