#!/usr/bin/env python3
"""Final-only lazy decoding of source-bound frozen generators and v2 policies."""
import argparse
import hashlib
import importlib.util
import itertools
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
import numpy as np
import torch
from torch import nn

BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL_SHA = "ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
V2_SHA = "ba58cd351ecd7bca711a49e4186bdcedc3c7caa73b35edbd2739531be3de18f8"
RIDGE_SHA = "0949ebe907a5c627160dbf6b4730c0630b2706546394787e61d0a0178b270e83"
V2_RESULT = "457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365"
V2_MANIFEST = "e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c"
INITIAL, LATENT_INITIAL, FINAL_HEADS, LATENT_ACTION = 10368, 4224, 6144, 2448
HEADS, ACTIONS, BUDGET, KAPPA = (1056, 1056, 1152, 2880), (3504, 3504, 3600, 5328), 25184, .01 / 18336
PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
METHODS = ("none", "fixed", "text_open", "all_open", "text_feedback")
SPLITS = {"iid": (64, 960101, False), "ood": (64, 960202, True)}
TOLERANCE = 3e-6


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    temp = Path(path).with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def module(path, expected, name):
    if sha(path) != expected:
        raise ValueError(name + " source SHA mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def array(value):
    return value.detach().cpu().numpy()


def full_state(state):
    return torch.cat([*state[0], *[v for core in state[1] for v in core], state[3], *state[4]], 1)


def full_output(state):
    return torch.cat(state[2], 1)


def compare(left, right):
    left, right = np.asarray(left), np.asarray(right)
    if left.shape != right.shape or left.dtype != right.dtype:
        raise AssertionError("paired evidence geometry mismatch")
    finite = bool(np.isfinite(left).all() and np.isfinite(right).all())
    difference = np.abs(left.astype("float64") - right.astype("float64"))
    return {"shape": list(left.shape), "dtype": str(left.dtype), "finite": finite,
            "unequal_values": int((left != right).sum()),
            "bytes_equal": left.tobytes() == right.tobytes(),
            "maximum_absolute_difference": float(difference.max(initial=0))}


class LazyResidual:
    """Only omits decoded y; every latent operation follows the frozen sources."""
    def __init__(self, model):
        self.model = model

    def initial(self, xs):
        base = self.model.base
        h = base.fuse(torch.cat([e(x).tanh() for e, x in zip(base.enc, xs)], -1)).tanh()
        zero = torch.zeros_like(h)
        z, core = base.core(h, (h, zero, zero, zero))
        return ([z.clone() for _ in range(4)],
                [tuple(v.clone() for v in core) for _ in range(4)],
                [z.new_empty((len(z), 0)) for _ in range(4)],
                torch.zeros(len(z), 4, device=z.device),
                [z.clone() for _ in range(4)])

    def advance(self, state, modality):
        model = self.model
        z, core, y, count, anchor = list(state[0]), list(state[1]), list(state[2]), state[3].clone(), state[4]
        others = z if model.arm == "latest" else anchor
        context = torch.cat([z[modality], *core[modality], *[others[j] for j in range(4) if j != modality]], 1)
        proposed, core[modality] = model.base.core(model.drive[modality](context).tanh(), core[modality])
        delta = model.delta[modality](proposed).tanh()
        z[modality] = z[modality] + delta
        count[:, modality] += 1
        return (z, core, y, count, anchor), delta

    def emit(self, state):
        return state[0], state[1], [self.model.base.decode(state[0][m], m) for m in range(4)], state[3], state[4]


class HeadMeter:
    def __init__(self, model):
        self.macs, self.calls = [0] * 4, [0] * 4
        for index, head in enumerate(model.base.heads):
            if type(head) is not nn.Sequential or len(head) != 3 or type(head[0]) is not nn.Linear or type(head[1]) is not nn.Tanh or type(head[2]) is not nn.Linear:
                raise AssertionError("head purity/geometry contract changed")
            if (head[0].in_features, head[0].out_features, head[2].in_features) != (12, 24, 24):
                raise AssertionError("head widths changed")
            if sum(p.numel() for p in head.buffers()) or head.training:
                raise AssertionError("head has mutable buffers or training behavior")
            for layer in (head[0], head[2]):
                layer.register_forward_hook(self.make_hook(index))

    def make_hook(self, index):
        def hook(layer, inputs, output):
            self.macs[index] += output.numel() // layer.out_features * layer.in_features * layer.out_features
            self.calls[index] += 1
        return hook

    def snap(self):
        return {"head_macs": list(self.macs), "head_calls": list(self.calls)}


def ledgers(raw, kind):
    trace, n = raw["traces"], len(raw["traces"])
    virtual = np.full((n, 4), INITIAL, dtype="int64")
    physical = np.full((n, 4), LATENT_INITIAL, dtype="int64")
    fees = np.zeros((n, 2), dtype="int64")
    if kind in ("text_open", "all_open"):
        fees[:, 0] = 180 if kind == "text_open" else 1260
    if kind == "text_feedback":
        fees[:, 0] = 60
        fees[:, 1] = 72 * (trace[:, 0] >= 0)
    for depth in range(2):
        acted = trace[:, depth] >= 0
        action_cost = np.zeros(n, dtype="int64")
        for m, cost in enumerate(ACTIONS):
            action_cost[trace[:, depth] == m] = cost
        virtual[:, depth + 1] = virtual[:, depth] + fees[:, depth] + action_cost
        physical[:, depth + 1] = physical[:, depth] + fees[:, depth] + LATENT_ACTION * acted
    virtual[:, 3] = virtual[:, 2]
    physical[:, 3] = physical[:, 2] + FINAL_HEADS
    reserve = np.broadcast_to(np.asarray([FINAL_HEADS, FINAL_HEADS, FINAL_HEADS, 0]), (n, 4)).copy()
    if not np.array_equal(virtual[:, -1], raw["mac"]) or not np.array_equal(fees.sum(1), raw["query_mac"]):
        raise AssertionError("virtual ledger or query reconstruction mismatch")
    if np.any(physical + reserve > virtual) or np.any(virtual > BUDGET):
        raise AssertionError("physical reserve or unchanged virtual budget violation")
    return {"virtual_ledger": virtual, "physical_ledger": physical, "head_reserve": reserve,
            "physical_mac": physical[:, -1], "virtual_mac": virtual[:, -1]}


def expected_calls(raw, kind):
    groups = sum(bool(np.any(raw["traces"][:, depth] == m)) for depth in range(2) for m in range(4))
    queries = int(kind in ("text_open", "all_open", "text_feedback"))
    queries += int(kind == "text_feedback" and bool(np.any(raw["traces"][:, 0] >= 0)))
    return 18 + 9 * groups + queries, 10 + 7 * groups + queries


def main(args):
    output = Path(args.output).resolve()
    inputs = [Path(v).resolve() for v in (args.base_results, args.residual_results, args.v2_results)]
    for parent in inputs:
        if output == parent or output.is_relative_to(parent) or parent.is_relative_to(output):
            raise ValueError("output overlaps frozen inputs")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("output must be empty or absent")
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    result = {"protocol": "lazy-decoder-final-only-v1", "complete": False, "invariants_passed": False,
              "runs": [], "config": vars(args), "source_sha256": sha(__file__),
              "protocol_sha256": sha(args.protocol), "splits": SPLITS, "paths": PATHS,
              "methods": METHODS, "budget": BUDGET, "kappa": KAPPA, "head_macs": HEADS,
              "initial_mac": INITIAL, "latent_initial_mac": LATENT_INITIAL,
              "final_heads_mac": FINAL_HEADS, "latent_action_mac": LATENT_ACTION,
              "old_action_macs": ACTIONS, "tolerance": TOLERANCE,
              "training_steps": 0, "new_route_selection": False, "old_sealed_data_opened": False}
    try:
        if not 0 < args.max_seconds <= 180:
            raise ValueError("source bound must be positive and <=180 seconds")
        ridge = module(args.ridge_source, RIDGE_SHA, "ridge_controller")
        v2 = module(args.v2_source, V2_SHA, "frozen_control_v2")
        base = module(args.base_source, BASE_SHA, "frozen_base_lazy")
        residual = module(args.residual_source, RESIDUAL_SHA, "frozen_residual_lazy")
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is required")
        device = torch.device("cuda")
        torch.set_num_threads(1)
        torch.set_grad_enabled(False)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        result.update(torch=torch.__version__, device_name=torch.cuda.get_device_name(device),
                      cuda_available=True, device="cuda")
        original, base_bindings = v2.frozen_input(inputs[0], v2.BASE_RESULT, v2.BASE_MANIFEST)
        old, residual_bindings = v2.frozen_input(inputs[1], v2.RESIDUAL_RESULT, v2.RESIDUAL_MANIFEST)
        control, control_bindings = v2.frozen_input(inputs[2], V2_RESULT, V2_MANIFEST)
        old_rows = {(v["seed"], v["mode"], v["arm"]): v for v in old["runs"]}
        control_rows = {(v["seed"], v["mode"], v["arm"]): v for v in control["runs"]}
        result["bindings"] = {"base_source": BASE_SHA, "residual_source": RESIDUAL_SHA,
                              "v2_source": V2_SHA, "ridge_source": RIDGE_SHA,
                              "base_result": v2.BASE_RESULT, "base_manifest": v2.BASE_MANIFEST,
                              "residual_result": v2.RESIDUAL_RESULT, "residual_manifest": v2.RESIDUAL_MANIFEST,
                              "v2_result": V2_RESULT, "v2_manifest": V2_MANIFEST}
        result["scope"] = {"interface": "final-only delivery of all four outputs",
                           "cost": "actual Linear MAC; separate synchronized timings; scalar/special/memory work excluded",
                           "selection": "frozen v2 fixed and deployment choices; old virtual feasibility",
                           "data": "fresh diagnostic noise on60 IID/four OOD factors; no tuning or statistical gate"}
        data = {name: base.dataset(*spec, device) for name, spec in SPLITS.items()}

        def guard():
            if time.perf_counter() - started > args.max_seconds:
                raise TimeoutError("cooperative source bound reached")

        def phase(fn, meter, heads):
            guard()
            before, hb = meter.snap(), heads.snap()
            cpu_rng, cuda_rng = torch.get_rng_state(), torch.cuda.get_rng_state(device)
            base.sync(device)
            tick = time.perf_counter()
            value = fn()
            base.sync(device)
            seconds = time.perf_counter() - tick
            rng_unchanged = bool(torch.equal(cpu_rng, torch.get_rng_state()) and
                                 torch.equal(cuda_rng, torch.cuda.get_rng_state(device)))
            if not rng_unchanged:
                raise AssertionError("pure inference phase consumed RNG")
            after, ha = meter.snap(), heads.snap()
            guard()
            return value, {"seconds": seconds, **base.difference(before, after),
                           "head_macs": [a - b for a, b in zip(ha["head_macs"], hb["head_macs"])],
                           "head_calls": [a - b for a, b in zip(ha["head_calls"], hb["head_calls"])],
                           "rng_unchanged": rng_unchanged}

        all_passed = True

        for seed in (11, 23, 37):
            for mode in ("hepta", "ordinary"):
                for arm in ("latest", "initial_only"):
                    guard()
                    identity = (seed, mode, arm)
                    old_row, control_row = old_rows[identity], control_rows[identity]
                    cp = v2.checkpoint(inputs[0], f"checkpoint_{seed}_{mode}.pt", base_bindings, device)
                    if cp["width"] != 12 or cp["mode"] != mode:
                        raise AssertionError("base checkpoint identity")
                    generator = base.Generator(12, mode).to(device)
                    generator.load_state_dict(cp["generator"])
                    model = residual.ResidualGenerator(generator, arm).to(device)
                    adapter_name = f"residual_{seed}_{mode}_{arm}.pt"
                    adapter = v2.checkpoint(inputs[1], adapter_name, residual_bindings, device)
                    if (adapter["seed"], adapter["mode"], adapter["arm"], adapter["selected_step"]) != identity + (old_row["selected_step"],):
                        raise AssertionError("adapter checkpoint identity")
                    model.drive.load_state_dict(adapter["drive"])
                    model.delta.load_state_dict(adapter["delta"])
                    residual.freeze(model)
                    model_hash = residual.state_hash(model)
                    if model_hash != old_row["frozen_generator_sha256"] or model_hash != control_row["frozen_generator_sha256"]:
                        raise AssertionError("generator tensor hash")
                    controller_name = f"controllers_{seed}_{mode}_{arm}.pt"
                    saved = v2.checkpoint(inputs[2], controller_name, control_bindings, device)
                    if tuple(saved[k] for k in ("seed", "mode", "arm")) != identity or saved["protocol"] != "frozen-refiner-control-v2":
                        raise AssertionError("v2 checkpoint identity")
                    policies = {}
                    for name, state in saved["policies"].items():
                        net = ridge.Affine(array(state["mean"]), array(state["scale"]),
                                           array(state["linear.weight"]).T, array(state["linear.bias"]), device)
                        net.load_state_dict(state)
                        residual.freeze(net)
                        if residual.state_hash(net) != control_row["learned_controller_hashes"][name]:
                            raise AssertionError("controller tensor hash")
                        policies[name] = net
                    if set(policies) != {"text_open", "all_open", "feedback_root", "feedback_terminal"}:
                        raise AssertionError("policy coverage changed")
                    if any(p.requires_grad for item in (model, *policies.values()) for p in item.parameters()):
                        raise AssertionError("inference parameters not frozen")
                    meter, heads = ridge.Meter(), HeadMeter(model)
                    for item in (model, *policies.values()):
                        meter.add(item)
                    lazy = LazyResidual(model)
                    record = {"seed": seed, "mode": mode, "arm": arm,
                              "frozen_generator_sha256": model_hash,
                              "controller_tensor_hashes": control_row["learned_controller_hashes"],
                              "input_checkpoints": {"base": base_bindings[f"checkpoint_{seed}_{mode}.pt"],
                                                    "adapter": residual_bindings[adapter_name],
                                                    "controllers": control_bindings[controller_name]},
                              "registered_generator_parameters": sum(p.numel() for p in model.parameters()),
                              "registered_controller_parameters": sum(p.numel() for q in policies.values() for p in q.parameters()),
                              "fixed_path_id": control_row["fixed_path_id"], "fixed_path": control_row["fixed_path"],
                              "selected_method": control_row["selected_method"], "evaluation": {}}
                    result["runs"].append(record)
                    for split, (xs, targets) in data.items():
                        guard()
                        n = len(xs[0])
                        evidence = {f"input_{m}": array(xs[m]) for m in range(4)}
                        evidence.update({f"target_{m}": array(targets[m]) for m in range(4)})
                        eager_tree, eager_time = phase(lambda: residual.tree(model, xs), meter, heads)
                        lazy_tree, latent_time = phase(lambda: residual.tree(lazy, xs), meter, heads)
                        lazy_emitted, emit_time = phase(lambda: {p: lazy.emit(lazy_tree[p]) for p in PATHS}, meter, heads)
                        if eager_time["forward_dense_macs"] != n * 90048 or eager_time["linear_calls"] != 198:
                            raise AssertionError("eager21 tree accounting")
                        if eager_time["head_macs"] != [n * 6 * h for h in HEADS] or eager_time["head_calls"] != [12] * 4:
                            raise AssertionError("eager21 head accounting")
                        if latent_time["forward_dense_macs"] != n * 53184 or latent_time["linear_calls"] != 150 or any(latent_time["head_macs"]) or any(latent_time["head_calls"]):
                            raise AssertionError("lazy latent tree accounting/premature decode")
                        if emit_time["forward_dense_macs"] != n * 21 * FINAL_HEADS or emit_time["linear_calls"] != 168:
                            raise AssertionError("all21 final emission accounting")
                        if emit_time["head_macs"] != [n * 21 * h for h in HEADS] or emit_time["head_calls"] != [42] * 4:
                            raise AssertionError("all21 final-head accounting")
                        for name, states in (("eager", eager_tree), ("lazy", lazy_emitted)):
                            evidence["tree_" + name + "__state"] = array(torch.stack([full_state(states[p]) for p in PATHS], 1))
                            evidence["tree_" + name + "__output"] = array(torch.stack([full_output(states[p]) for p in PATHS], 1))
                            evidence["tree_" + name + "__losses"] = array(torch.stack([base.losses(states[p][2], targets) for p in PATHS], 1))
                            evidence["tree_" + name + "__utility"] = array(torch.stack([base.utility(states[p][2], targets) for p in PATHS], 1))
                        evidence["tree__virtual_mac"] = np.asarray([INITIAL + sum(ACTIONS[m] for m in p) for p in PATHS], dtype="int64")
                        evidence["tree__physical_mac"] = np.asarray([INITIAL + LATENT_ACTION * len(p) for p in PATHS], dtype="int64")
                        checks = {key: compare(evidence["tree_eager__" + key], evidence["tree_lazy__" + key])
                                  for key in ("state", "output", "losses", "utility")}
                        tree_passed = (checks["state"]["maximum_absolute_difference"] == 0 and
                                       all(v["finite"] for v in checks.values()) and
                                       checks["output"]["maximum_absolute_difference"] <= TOLERANCE and
                                       checks["utility"]["maximum_absolute_difference"] <= TOLERANCE)
                        report = {"tree": {"eager_execution": eager_time, "lazy_latent_execution": latent_time,
                                           "lazy_emission_execution": emit_time, "checks": checks, "passed": tree_passed},
                                  "methods": {}, "passed": tree_passed}
                        del eager_tree, lazy_tree, lazy_emitted

                        for kind in METHODS:
                            (eager_state, eager_raw), eager_execution = phase(
                                lambda: v2.execute(model, xs, kind, policies, control_row["fixed_path_id"], residual), meter, heads)
                            (latent_state, lazy_raw), lazy_control = phase(
                                lambda: v2.execute(lazy, xs, kind, policies, control_row["fixed_path_id"], residual), meter, heads)
                            lazy_state, lazy_emission = phase(lambda: lazy.emit(latent_state), meter, heads)
                            raw_checks = {key: compare(eager_raw[key], lazy_raw[key]) for key in eager_raw}
                            if set(eager_raw) != set(lazy_raw):
                                raise AssertionError("paired policy evidence keys changed")
                            eager_ledger = ledgers(eager_raw, kind)
                            lazy_ledger = ledgers(lazy_raw, kind)
                            eager_raw.update(virtual_ledger=eager_ledger["virtual_ledger"],
                                             physical_ledger=eager_ledger["virtual_ledger"],
                                             head_reserve=np.zeros_like(eager_ledger["head_reserve"]),
                                             physical_mac=eager_raw["mac"].copy(),
                                             virtual_mac=eager_raw["mac"].copy())
                            lazy_raw.update(lazy_ledger)
                            calls_eager, _ = expected_calls(eager_raw, kind)
                            _, calls_lazy = expected_calls(lazy_raw, kind)
                            if eager_execution["forward_dense_macs"] != int(eager_raw["physical_mac"].sum()) or eager_execution["linear_calls"] != calls_eager:
                                raise AssertionError("eager cold actual hook/ledger mismatch")
                            if lazy_control["forward_dense_macs"] != int(lazy_raw["physical_mac"].sum()) - n * FINAL_HEADS or lazy_control["linear_calls"] != calls_lazy:
                                raise AssertionError("lazy cold control hook/ledger mismatch")
                            if any(lazy_control["head_macs"]) or any(lazy_control["head_calls"]):
                                raise AssertionError("lazy policy/transition decoded before termination")
                            if lazy_emission["forward_dense_macs"] != n * FINAL_HEADS or lazy_emission["linear_calls"] != 8 or lazy_emission["head_macs"] != [n * h for h in HEADS] or lazy_emission["head_calls"] != [2] * 4:
                                raise AssertionError("lazy final decoder reserve/hook mismatch")
                            head_counts = [int((eager_raw["traces"] == m).sum()) for m in range(4)]
                            head_calls = [2 + 2 * sum(bool(np.any(eager_raw["traces"][:, t] == m)) for t in range(2)) for m in range(4)]
                            if eager_execution["head_macs"] != [(n + head_counts[m]) * HEADS[m] for m in range(4)] or eager_execution["head_calls"] != head_calls:
                                raise AssertionError("eager head update accounting")
                            for label, state, raw in (("eager", eager_state, eager_raw), ("lazy", lazy_state, lazy_raw)):
                                raw.update(state=array(full_state(state)), output=array(full_output(state)),
                                           losses=array(base.losses(state[2], targets)),
                                           utility=array(base.utility(state[2], targets)))
                                raw["net"] = raw["utility"].astype("float64") - KAPPA * raw["physical_mac"]
                                evidence.update({kind + "__" + label + "__" + key: value for key, value in raw.items()})
                            state_check = compare(eager_raw["state"], lazy_raw["state"])
                            output_check = compare(eager_raw["output"], lazy_raw["output"])
                            utility_check = compare(eager_raw["utility"], lazy_raw["utility"])
                            saved = eager_raw["physical_mac"] - lazy_raw["physical_mac"]
                            head_saving = sum(HEADS[m] * (eager_raw["traces"] == m).sum(1) for m in range(4))
                            quality_gap = lazy_raw["utility"].astype("float64") - eager_raw["utility"].astype("float64")
                            net_gap = lazy_raw["net"] - eager_raw["net"]
                            if np.max(np.abs(net_gap - quality_gap - KAPPA * saved)) > 1e-12:
                                raise AssertionError("paired net decomposition mismatch")
                            evidence[kind + "__physical_mac_saved"] = saved
                            evidence[kind + "__same_trace_head_saving"] = head_saving
                            evidence[kind + "__net_difference"] = net_gap
                            evidence[kind + "__quality_difference"] = quality_gap
                            passed = (all(v["finite"] and v["unequal_values"] == 0 for v in raw_checks.values()) and
                                      state_check["finite"] and state_check["unequal_values"] == 0 and
                                      output_check["finite"] and output_check["maximum_absolute_difference"] <= TOLERANCE and
                                      utility_check["finite"] and utility_check["maximum_absolute_difference"] <= TOLERANCE and
                                      np.array_equal(saved, head_saving))
                            report["methods"][kind] = {"passed": bool(passed), "raw_policy_checks": raw_checks,
                                "state_check": state_check, "output_check": output_check, "utility_check": utility_check,
                                "eager_execution": eager_execution, "lazy_control_execution": lazy_control,
                                "lazy_emission_execution": lazy_emission,
                                "eager_utility": float(eager_raw["utility"].astype("float64").mean()),
                                "lazy_utility": float(lazy_raw["utility"].astype("float64").mean()),
                                "eager_net": float(eager_raw["net"].mean()), "lazy_net": float(lazy_raw["net"].mean()),
                                "eager_mac": float(eager_raw["physical_mac"].mean()),
                                "lazy_mac": float(lazy_raw["physical_mac"].mean()),
                                "maximum_lazy_mac": int(lazy_raw["physical_mac"].max()),
                                "mean_mac_saved": float(saved.mean()), "minimum_mac_saved": int(saved.min()),
                                "mean_quality_difference": float(quality_gap.mean()), "mean_net_difference": float(net_gap.mean()),
                                "path_histogram": np.bincount(lazy_raw["path_id"], minlength=21).tolist()}
                            report["passed"] &= bool(passed)
                        for kind in METHODS:
                            report["methods"][kind]["net_minus_equally_optimized_fixed"] = (
                                report["methods"][kind]["lazy_net"] - report["methods"]["fixed"]["lazy_net"])
                        report["selected_deployment"] = {"method": control_row["selected_method"],
                                                        "metrics": report["methods"][control_row["selected_method"]]}
                        artifact = output / f"evidence_{seed}_{mode}_{arm}_{split}.npz"
                        np.savez_compressed(artifact, **evidence)
                        report.update(evidence_file=artifact.name, evidence_bytes=artifact.stat().st_size, evidence_sha256=sha(artifact))
                        record["evaluation"][split] = report
                        all_passed &= bool(report["passed"])
                        save(output / "result.json", result)
                        del evidence
                        guard()
                    if residual.state_hash(model) != model_hash or any(residual.state_hash(v) != control_row["learned_controller_hashes"][k] for k, v in policies.items()):
                        raise AssertionError("frozen model/controller changed")
                    record["meter_final"], record["head_meter_final"] = meter.snap(), heads.snap()
                    record["gradient_work"] = 0
                    del policies, model, generator, lazy
        result["complete"], result["invariants_passed"] = True, bool(all_passed)
        result["outcome"] = "same_trajectory_final_only_equivalence_passed" if all_passed else "completed_with_equivalence_failure"
    except Exception as exc:
        result["failure"] = type(exc).__name__ + ": " + str(exc)
        result["failure_traceback"] = traceback.format_exc()
    result["elapsed_seconds"] = time.perf_counter() - started
    save(output / "result.json", result)
    files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
             for p in sorted(output.iterdir()) if p.is_file() and p.name != "artifact-manifest.json"]
    save(output / "artifact-manifest.json", {"schema": "hepta-artifact-manifest-v1", "request_id": args.request_id, "files": files})
    print(json.dumps({k: result.get(k) for k in ("complete", "invariants_passed", "outcome", "elapsed_seconds", "failure")}))
    return 0 if result["complete"] and result["invariants_passed"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("base-source", "residual-source", "v2-source", "ridge-source", "base-results",
                 "residual-results", "v2-results", "protocol", "output", "request-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--max-seconds", type=float, default=180)
    raise SystemExit(main(parser.parse_args()))
