#!/usr/bin/env python3
"""Frozen-refiner control v2. Separate from v1; never opens its sealed data."""
import argparse
import hashlib
import importlib.util
import itertools
import json
import os
import time
import traceback
from pathlib import Path

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
import numpy as np
import torch
from ridge_controller import Meter, TARGET_SCALE, fit_affine

BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL_SHA = "ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
BASE_RESULT = "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
RESIDUAL_RESULT = "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
RESIDUAL_MANIFEST = "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
INITIAL, BUDGET, ACTIONS, OLD_QUERY = 10368, 25184, (3504, 3504, 3600, 5328), 2080
KAPPA = .01 / 18336
PATHS = [()] + [(m,) for m in range(4)] + list(itertools.product(range(4), repeat=2))
TEXT_IDS = [PATHS.index(p) for p in ((), (0,), (0, 0))]
PATH_COST = np.asarray([sum(ACTIONS[m] for m in p) for p in PATHS], dtype=np.int64)
NEW_METHODS = ("text_open", "all_open", "text_feedback")
METHODS = ("none", "fixed", "old_causal") + NEW_METHODS
SPLITS = {"terminal": (4096, 920101, False), "root": (4096, 920202, False),
          "select": (1024, 920303, False), "gate": (1024, 920404, False),
          "test": (1024, 920505, False), "ood": (1024, 920606, True)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    temporary = Path(path).with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def module(path, expected, name):
    if sha(path) != expected:
        raise ValueError(name + " source SHA mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def frozen_input(root, result_sha, manifest_sha):
    if sha(root / "artifact-manifest.json") != manifest_sha or sha(root / "result.json") != result_sha:
        raise ValueError("frozen result or manifest SHA mismatch")
    report = json.loads((root / "result.json").read_text())
    if not report["complete"]:
        raise ValueError("frozen source run is incomplete")
    bindings = {v["path"]: v for v in json.loads((root / "artifact-manifest.json").read_text())["files"]}
    if bindings["result.json"]["sha256"] != result_sha:
        raise ValueError("result manifest binding mismatch")
    return report, bindings


def checkpoint(root, name, bindings, device):
    path = root / name
    if sha(path) != bindings[name]["sha256"] or path.stat().st_size != bindings[name]["bytes"]:
        raise ValueError("checkpoint manifest binding mismatch: " + name)
    return torch.load(path, map_location=device, weights_only=True)


def root_features(state):
    return torch.cat([state[0][0], *state[1][0]], 1)


def terminal_features(state):
    return torch.cat([state[0][0], *state[1][0], state[4][0]], 1)


def execute(model, xs, kind, policies, fixed_id, residual):
    """No target data is accepted by this deployable policy executor."""
    state = model.initial(xs)
    device, n = xs[0].device, len(xs[0])
    used = torch.full((n,), INITIAL, dtype=torch.int64, device=device)
    query_mac = torch.zeros_like(used)
    active = torch.ones(n, dtype=torch.bool, device=device)
    traces = torch.full((n, 2), -1, dtype=torch.int64, device=device)
    raw, plan = {}, None
    if kind in ("text_open", "all_open"):
        features = root_features(state)
        scores = policies[kind](features)
        if not bool(torch.isfinite(scores).all()):
            raise ArithmeticError("nonfinite open-loop scores")
        ids = scores.argmax(1)
        choices = TEXT_IDS if kind == "text_open" else list(range(len(PATHS)))
        path_ids = torch.as_tensor(choices, device=device)[ids]
        raw.update(scores=scores.cpu().numpy(), root_features=features.cpu().numpy())
        fee = 180 if kind == "text_open" else 1260
        used += fee
        query_mac += fee
        plan = torch.as_tensor([list(PATHS[i]) + [-1] * (2 - len(PATHS[i])) for i in path_ids.cpu().tolist()], device=device)
    elif kind in ("none", "fixed"):
        path = PATHS[0 if kind == "none" else fixed_id]
        plan = torch.as_tensor(list(path) + [-1] * (2 - len(path)), device=device).expand(n, 2)
    for depth in range(2):
        action = torch.full((n,), -1, dtype=torch.int64, device=device)
        if kind in ("old_causal", "text_feedback"):
            ids = torch.where(active)[0]
            width = 5 if kind == "old_causal" else 1
            score_log = np.zeros((n, width), dtype="float32")
            query_log = np.zeros(n, dtype="bool")
            if len(ids):
                small = residual.take(state, ids)
                if kind == "old_causal":
                    x = residual.features(small, (BUDGET - used[ids]).float(), 2 - depth)
                    scores = policies["old_root" if depth == 0 else "old_terminal"](x)
                    fee = OLD_QUERY
                    masked = scores.clone()
                    for m, cost in enumerate(ACTIONS):
                        masked[:, m + 1].masked_fill_(BUDGET - used[ids] - fee < cost, -float("inf"))
                    action[ids] = masked.argmax(1) - 1
                else:
                    x = root_features(small) if depth == 0 else terminal_features(small)
                    scores = policies["feedback_root" if depth == 0 else "feedback_terminal"](x)
                    fee = 60 if depth == 0 else 72
                    action[ids] = torch.where(scores[:, 0] > 0, 0, -1)
                    xlog = np.zeros((n, x.shape[1]), dtype="float32")
                    xlog[ids.cpu().numpy()] = x.cpu().numpy()
                    raw["features_" + str(depth)] = xlog
                score_log[ids.cpu().numpy()] = scores.cpu().numpy()
                if not bool(torch.isfinite(scores).all()):
                    raise ArithmeticError("nonfinite feedback scores")
                query_log[ids.cpu().numpy()] = True
                used[ids] += fee
                query_mac[ids] += fee
            raw["scores_" + str(depth)], raw["queried_" + str(depth)] = score_log, query_log
        else:
            action = plan[:, depth].clone()
            action[~active] = -1
        active &= action >= 0
        for m, cost in enumerate(ACTIONS):
            ids = torch.where(active & (action == m))[0]
            if len(ids):
                if bool((used[ids] + cost > BUDGET).any()):
                    raise AssertionError("budget violation before refinement")
                residual.scatter(state, model.advance(residual.take(state, ids), m)[0], ids)
                used[ids] += cost
                traces[ids, depth] = m
    if bool((used > BUDGET).any()):
        raise AssertionError("budget violation")
    ids = np.asarray([PATHS.index(tuple(v for v in row if v >= 0)) for row in traces.cpu().tolist()], dtype="int64")
    raw.update(path_id=ids, traces=traces.cpu().numpy(), mac=used.cpu().numpy(), query_mac=query_mac.cpu().numpy())
    return state, raw


def main(args):
    output, prior, residual_root = Path(args.output).resolve(), Path(args.base_results).resolve(), Path(args.residual_results).resolve()
    for parent in (prior, residual_root):
        if output == parent or output.is_relative_to(parent) or parent.is_relative_to(output):
            raise ValueError("output must not overlap frozen inputs")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("output must be empty or absent")
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    result = {"protocol": "frozen-refiner-control-v2", "complete": False, "runs": [], "config": vars(args),
              "source_sha256": sha(__file__), "ridge_source_sha256": sha(Path(__file__).with_name("ridge_controller.py")),
              "protocol_sha256": sha(args.protocol), "test_evaluated": False,
              "kappa": KAPPA, "budget": BUDGET, "initial_mac": INITIAL, "action_macs": ACTIONS,
              "paths": PATHS, "splits": SPLITS, "old_sealed_data_opened": False}
    try:
        if not 0 < args.max_seconds <= 480:
            raise ValueError("work bound must be positive and <=480 seconds")
        base = module(args.base_source, BASE_SHA, "frozen_original_v2")
        residual = module(args.residual_source, RESIDUAL_SHA, "frozen_residual_v2")
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA required but unavailable")
        device = torch.device("cuda")
        torch.set_num_threads(1)
        torch.set_grad_enabled(False)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32 = False
        result.update(torch=torch.__version__, device="cuda", cuda_available=True, device_name=torch.cuda.get_device_name(device))
        original, base_bindings = frozen_input(prior, BASE_RESULT, BASE_MANIFEST)
        residual_report, residual_bindings = frozen_input(residual_root, RESIDUAL_RESULT, RESIDUAL_MANIFEST)
        old_records = {(r["seed"], r["mode"], r["arm"]): r for r in residual_report["runs"]}
        result["bindings"] = {"base_source": BASE_SHA, "residual_source": RESIDUAL_SHA,
                              "base_result": BASE_RESULT, "residual_result": RESIDUAL_RESULT,
                              "base_manifest": BASE_MANIFEST, "residual_manifest": RESIDUAL_MANIFEST}
        result["scope"] = {"utility": "risk-neutral synthetic terminal U minus dense-MAC cost; not recursive NDU",
                           "data": "fresh noise over original60 IID/four OOD clean factors",
                           "cost": "actual Linear forward MAC plus separately counted CPU ridge contractions; scalar/special/memory excluded",
                           "oracle": "target-aware hindsight path bounds; actual enumeration costs recorded, not deployment"}
        data = {k: base.dataset(*SPLITS[k], device) for k in ("terminal", "root", "select", "gate")}

        def guard():
            if time.perf_counter() - started > args.max_seconds:
                raise TimeoutError("cooperative source work bound reached")

        def phase(fn, meter):
            guard()
            before = meter.snap()
            base.sync(device)
            tick = time.perf_counter()
            value = fn()
            base.sync(device)
            elapsed = time.perf_counter() - tick
            guard()
            return value, {"seconds": elapsed, **base.difference(before, meter.snap())}

        fitted = []
        for seed in (11, 23, 37):
            for mode in ("hepta", "ordinary"):
                for arm in ("latest", "initial_only"):
                    guard()
                    old_record = old_records[(seed, mode, arm)]
                    cp = checkpoint(prior, f"checkpoint_{seed}_{mode}.pt", base_bindings, device)
                    if cp["width"] != 12 or cp["mode"] != mode:
                        raise ValueError("base checkpoint geometry mismatch")
                    generator = base.Generator(12, mode).to(device)
                    generator.load_state_dict(cp["generator"])
                    model = residual.ResidualGenerator(generator, arm).to(device)
                    adapter = checkpoint(residual_root, f"residual_{seed}_{mode}_{arm}.pt", residual_bindings, device)
                    if (adapter["seed"], adapter["mode"], adapter["arm"], adapter["selected_step"]) != (seed, mode, arm, old_record["selected_step"]):
                        raise ValueError("adapter identity mismatch")
                    model.drive.load_state_dict(adapter["drive"])
                    model.delta.load_state_dict(adapter["delta"])
                    residual.freeze(model)
                    if residual.state_hash(model) != old_record["frozen_generator_sha256"]:
                        raise ValueError("frozen generator tensor hash mismatch")
                    old_cp = checkpoint(residual_root, f"controllers_{seed}_{mode}_{arm}.pt", residual_bindings, device)
                    policies = {"old_root": residual.critic(device), "old_terminal": residual.critic(device)}
                    for key in ("root", "terminal"):
                        policies["old_" + key].load_state_dict(old_cp[key])
                        residual.freeze(policies["old_" + key])
                    meter = Meter()
                    for item in (model, *policies.values()):
                        meter.add(item)
                    record = {"seed": seed, "mode": mode, "arm": arm, "frozen_generator_sha256": residual.state_hash(model),
                              "old_controller_hashes": {k: residual.state_hash(v) for k, v in policies.items()},
                              "fit": {}, "phases": {}, "evaluation": {}, "successful_fit_stages": 0}
                    result["runs"].append(record)

                    def terminal_data():
                        states = [model.initial(data["terminal"][0])]
                        states.append(model.advance(states[-1], 0)[0])
                        states.append(model.advance(states[-1], 0)[0])
                        target = TARGET_SCALE * (base.utility(states[2][2], data["terminal"][1]) -
                                                 base.utility(states[1][2], data["terminal"][1]) - KAPPA * ACTIONS[0])
                        return terminal_features(states[1]), target
                    xy, record["phases"]["terminal_labels"] = phase(terminal_data, meter)
                    assert record["phases"]["terminal_labels"]["forward_dense_macs"] == SPLITS["terminal"][0] * (INITIAL + 2 * ACTIONS[0])
                    (net, stats), record["phases"]["terminal_fit"] = phase(lambda: fit_affine(*xy, device, guard), meter)
                    policies["feedback_terminal"], record["fit"]["feedback_terminal"] = net, stats
                    meter.add(net)
                    record["successful_fit_stages"] += 1
                    del xy

                    def root_data():
                        states = residual.tree(model, data["root"][0])
                        u = torch.stack([base.utility(states[p][2], data["root"][1]) for p in PATHS], 1)
                        x = root_features(states[()])
                        for m in range(1, 4):
                            assert torch.equal(states[()][0][m], states[()][0][0])
                            assert all(torch.equal(a, b) for a, b in zip(states[()][1][m], states[()][1][0]))
                        repeated = policies["feedback_terminal"](terminal_features(states[(0,)]))[:, 0] > 0
                        chosen = torch.where(repeated, u[:, TEXT_IDS[2]], u[:, TEXT_IDS[1]])
                        root_target = TARGET_SCALE * (chosen - u[:, 0] - KAPPA * (ACTIONS[0] + 72 + repeated * ACTIONS[0]))
                        path_target = TARGET_SCALE * (u - u[:, :1] - KAPPA * torch.as_tensor(PATH_COST, device=device))
                        return x, path_target, root_target
                    (x, all_y, root_y), record["phases"]["root_labels"] = phase(root_data, meter)
                    assert record["phases"]["root_labels"]["forward_dense_macs"] == SPLITS["root"][0] * (INITIAL + 5 * sum(ACTIONS) + 72)
                    for name, target in (("text_open", all_y[:, TEXT_IDS]), ("all_open", all_y), ("feedback_root", root_y)):
                        (net, stats), record["phases"][name + "_fit"] = phase(lambda: fit_affine(x, target, device, guard), meter)
                        policies[name], record["fit"][name] = net, stats
                        meter.add(net)
                        record["successful_fit_stages"] += 1
                    del x, all_y, root_y
                    record["learned_controller_hashes"] = {k: residual.state_hash(v) for k, v in policies.items() if not k.startswith("old_")}
                    record["ridge_dense_contractions"] = sum(v["explicit_dense_contractions"] for v in record["fit"].values())
                    name = f"controllers_{seed}_{mode}_{arm}.pt"
                    torch.save({"protocol": result["protocol"], "seed": seed, "mode": mode, "arm": arm,
                                "policies": {k: v.state_dict() for k, v in policies.items() if not k.startswith("old_")}}, output / name)
                    record["controller_file"] = name
                    fitted.append((model, policies, meter, record))
                    save(output / "result.json", result)

        def assess(model, policies, meter, record, split, values, fixed_id=None):
            xs, targets = values
            n = len(xs[0])
            states, enumeration = phase(lambda: residual.tree(model, xs), meter)
            assert enumeration["forward_dense_macs"] == n * (INITIAL + 5 * sum(ACTIONS))
            losses = torch.stack([base.losses(states[p][2], targets) for p in PATHS], 1).cpu().numpy()
            utility = torch.stack([base.utility(states[p][2], targets) for p in PATHS], 1).cpu().numpy()
            path_net = utility.astype("float64") - KAPPA * (INITIAL + PATH_COST)
            if fixed_id is None:
                fixed_id = int(path_net.mean(0).argmax())
            evidence = {"path_utility": utility, "path_losses": losses, "path_mac": INITIAL + PATH_COST}
            report = {"tree_enumeration": enumeration, "fixed_path_id": fixed_id, "fixed_path": list(PATHS[fixed_id]),
                      "fixed_selection_scores": path_net.mean(0).tolist() if split == "select" else None, "methods": {}}
            del states
            for kind in METHODS:
                (state, raw), execution = phase(lambda: execute(model, xs, kind, policies, fixed_id, residual), meter)
                actual_u = base.utility(state[2], targets).cpu().numpy()
                actual_losses = base.losses(state[2], targets).cpu().numpy()
                table_u = utility[np.arange(n), raw["path_id"]]
                error = float(np.max(np.abs(actual_u - table_u)))
                if error > 3e-6:
                    raise AssertionError("selected-path utility disagrees with exhaustive table")
                if execution["forward_dense_macs"] != int(raw["mac"].sum()):
                    raise AssertionError("inference hook/charged MAC mismatch")
                net = actual_u.astype("float64") - KAPPA * raw["mac"]
                raw.update(utility=actual_u, losses=actual_losses, net=net)
                report["methods"][kind] = {"utility": float(actual_u.astype("float64").mean()),
                    "net": float(net.mean()), "dense_macs": float(raw["mac"].mean()),
                    "query_macs": float(raw["query_mac"].mean()), "max_dense_macs": int(raw["mac"].max()),
                    "path_histogram": np.bincount(raw["path_id"], minlength=len(PATHS)).tolist(),
                    "execution": execution, "maximum_tree_utility_error": error}
                evidence.update({kind + "__" + k: v for k, v in raw.items()})
            fixed_net = evidence["fixed__net"]
            fees = {"free": np.zeros(len(PATHS), dtype="int64"),
                    "old_paid": np.asarray([OLD_QUERY * (1 if not p else 2) for p in PATHS]),
                    "all_open_paid": np.full(len(PATHS), 1260)}
            for name, fee in fees.items():
                scores = path_net - KAPPA * fee
                evidence["oracle_" + name + "__net"] = scores.max(1)
                evidence["oracle_" + name + "__path_id"] = scores.argmax(1)
            for name, fee in (("text_open_paid", np.asarray([180, 180, 180])),
                              ("text_feedback_paid", np.asarray([60, 132, 132]))):
                scores = path_net[:, TEXT_IDS] - KAPPA * fee
                evidence["oracle_" + name + "__net"] = scores.max(1)
                evidence["oracle_" + name + "__path_id"] = np.asarray(TEXT_IDS)[scores.argmax(1)]
            report["oracle"] = {name: {"net": float(evidence["oracle_" + name + "__net"].mean()),
                "minus_fixed": float((evidence["oracle_" + name + "__net"] - fixed_net).mean())}
                for name in ("free", "old_paid", "all_open_paid", "text_open_paid", "text_feedback_paid")}
            for kind, bound in (("old_causal", "old_paid"), ("all_open", "all_open_paid"),
                                ("text_open", "text_open_paid"), ("text_feedback", "text_feedback_paid")):
                actual = evidence[kind + "__net"]
                if float((actual - evidence["oracle_" + bound + "__net"]).max()) > 3e-6:
                    raise AssertionError("executed policy exceeds its hindsight upper bound")
                query_price = KAPPA * evidence[kind + "__query_mac"]
                report["methods"][kind]["decomposition"] = {
                    "trace_gain_before_query_fee": float((actual + query_price - fixed_net).mean()),
                    "query_price": float(query_price.mean()), "net_minus_fixed": float((actual - fixed_net).mean())}
            if split == "select":
                candidates = ("fixed",) + NEW_METHODS
                record["selected_method"] = max(candidates, key=lambda k: report["methods"][k]["net"])
            report["selected_deployment"] = {"method": record["selected_method"],
                                            "metrics": report["methods"][record["selected_method"]]}
            artifact = f"evidence_{record['seed']}_{record['mode']}_{record['arm']}_{split}.npz"
            np.savez_compressed(output / artifact, **evidence)
            report["evidence_file"] = artifact
            report["evidence_sha256"] = sha(output / artifact)
            report["evidence_bytes"] = (output / artifact).stat().st_size
            record["evaluation"][split] = report
            return fixed_id

        for model, policies, meter, record in fitted:
            fixed_id = assess(model, policies, meter, record, "select", data["select"])
            record["fixed_path_id"] = fixed_id
            record["fixed_path"] = list(PATHS[fixed_id])
            assess(model, policies, meter, record, "gate", data["gate"], fixed_id)
            save(output / "result.json", result)
        groups = []
        for kind in NEW_METHODS:
            for mode in ("hepta", "ordinary"):
                for arm in ("latest", "initial_only"):
                    rows = [r for r in result["runs"] if r["mode"] == mode and r["arm"] == arm]
                    gaps = {base_name: [r["evaluation"]["gate"]["methods"][kind]["net"] -
                                       r["evaluation"]["gate"]["methods"][base_name]["net"] for r in rows]
                            for base_name in ("none", "fixed")}
                    passed = all(sum(v) / 3 > 0 and sum(t > 0 for t in v) >= 2 for v in gaps.values())
                    groups.append({"method": kind, "mode": mode, "arm": arm, "seeds": [r["seed"] for r in rows],
                                   "gaps": gaps, "passed": passed})
        result["controller_gate"] = {"groups": groups, "passed": any(v["passed"] for v in groups),
                                     "scope": "predeclared engineering gate, not a significance test"}
        if result["controller_gate"]["passed"]:
            for split in ("test", "ood"):
                values = base.dataset(*SPLITS[split], device)
                for model, policies, meter, record in fitted:
                    assess(model, policies, meter, record, split, values, record["fixed_path_id"])
                    save(output / "result.json", result)
            result["test_evaluated"] = True
            result["outcome"] = "completed_full_test_package"
        else:
            result["outcome"] = "controller_gate_failed_test_not_opened"
        for model, policies, meter, record in fitted:
            if residual.state_hash(model) != record["frozen_generator_sha256"]:
                raise AssertionError("generator mutated")
            for k, v in policies.items():
                expected = record["old_controller_hashes"].get(k, record["learned_controller_hashes"].get(k))
                if residual.state_hash(v) != expected:
                    raise AssertionError("controller mutated")
            record["meter_final"] = meter.snap()
        result["complete"] = True
    except Exception as exc:
        result["failure"] = type(exc).__name__ + ": " + str(exc)
        result["failure_traceback"] = traceback.format_exc()
    result["elapsed_seconds"] = time.perf_counter() - started
    save(output / "result.json", result)
    files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
             for p in sorted(output.iterdir()) if p.is_file() and p.name != "artifact-manifest.json"]
    save(output / "artifact-manifest.json", {"schema": "hepta-artifact-manifest-v1", "request_id": args.request_id, "files": files})
    print(json.dumps({k: result.get(k) for k in ("complete", "outcome", "test_evaluated", "elapsed_seconds", "failure")}))
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("base-source", "residual-source", "base-results", "residual-results", "protocol", "output", "request-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--max-seconds", type=float, default=480)
    raise SystemExit(main(parser.parse_args()))
