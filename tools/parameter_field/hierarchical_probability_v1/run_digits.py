"""Execute the frozen public-digits protocol; report every stopping outcome."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import time
import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from .arithmetic import Budget, Refusal
from .model import Tree, Model
from .statistics import Dataset, count_shard
from .solver import step
from .saving import quantize, encode, decode
from .interval_statistics import interval_count_shard, merge_interval_summaries, interval_global_gap
from .acceptance import assess


def binary_tree(tokens, floor, budget):
    children, deltas, mapping = [], [], []

    def visit(ids):
        node = len(children)
        children.append(())
        deltas.append(None)
        mapping.append(ids[0] if len(ids) == 1 else None)
        if len(ids) > 1:
            middle = len(ids) // 2
            left, right = visit(ids[:middle]), visit(ids[middle:])
            children[node], deltas[node] = (left, right), floor
        return node

    visit(tuple(range(tokens)))
    return Tree.build(children, deltas, mapping, budget)


def frozen_gates(train, test, width, components, bits):
    chosen, closest = [0], np.full(len(train), np.inf)
    for _ in range(1, components):
        distance = np.square(train - train[chosen[-1]]).sum(axis=1)
        closest = np.minimum(closest, distance)
        chosen.append(int(np.argmax(closest)))
    centers = train[chosen]

    def evaluate(data):
        distance = np.square(data[:, None, :] - centers[None, :, :]).sum(axis=2)
        logits = -distance / (2 * width)
        raw = np.exp(logits - logits.max(axis=1, keepdims=True))
        raw /= raw.sum(axis=1, keepdims=True)
        scaled = raw * (1 << bits)
        integers = np.floor(scaled).astype(np.int64)
        for row in range(len(integers)):
            remaining = (1 << bits) - int(integers[row].sum())
            order = np.argsort(-(scaled[row] - integers[row]), kind="stable")
            if not 0 <= remaining <= components:
                raise RuntimeError("floating gate apportionment failed")
            integers[row, order[:remaining]] += 1
        return integers

    return evaluate(train), evaluate(test), centers, chosen


def metrics(model, gates, labels, gate_bits):
    leaf = np.ones((len(model.rows), len(model.tree.leaves)))
    for token in range(leaf.shape[1]):
        for node, edge in model.tree.token_path(token):
            leaf[:, token] *= [float(block[model.tree.slots[node]][edge]) for block in model.rows]
    output = (gates.astype(np.float64) / (1 << gate_bits)) @ leaf
    return {"mean_nll_float64": float(-np.log(output[np.arange(len(labels)), labels]).mean()),
            "accuracy": float((output.argmax(axis=1) == labels).mean()),
            "rows": len(labels)}


def saved_roundtrip(model, precision, directory, stem, budget):
    manifest, parameters = encode(model, precision, budget)
    manifest_path, parameter_path = directory / (stem + ".json"), directory / (stem + ".f64")
    manifest_path.write_bytes(manifest)
    parameter_path.write_bytes(parameters)
    loaded = decode(manifest_path.read_bytes(), parameter_path.read_bytes(), budget)
    return loaded, {"manifest_bytes": len(manifest), "parameter_bytes": len(parameters),
                    "payload_sha256": hashlib.sha256(parameters).hexdigest()}


def run(directory):
    started, cpu_started = time.perf_counter(), time.process_time()
    directory.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).parent
    protocol_bytes = (here / "DIGITS_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    report = {"protocol": protocol, "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
              "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in sorted(here.glob("*.py"))}, "trace": []}
    budget = Budget(protocol["total_budgeted_rational_operations"])
    digits = load_digits()
    train_ids, test_ids = train_test_split(np.arange(len(digits.target)), test_size=0.25,
                                         random_state=20270102, stratify=digits.target)
    train, test = digits.data[train_ids] / 16.0, digits.data[test_ids] / 16.0
    train_labels, test_labels = digits.target[train_ids], digits.target[test_ids]
    train_gates, test_gates, centers, chosen = frozen_gates(train, test, 2.0, 8, 24)
    np.savez_compressed(directory / "frozen_data.npz", train_ids=train_ids, test_ids=test_ids,
                        train_gates=train_gates, test_gates=test_gates, centers=centers,
                        train_labels=train_labels, test_labels=test_labels)
    report["frozen_data_sha256"] = hashlib.sha256((directory / "frozen_data.npz").read_bytes()).hexdigest()
    report["train_center_indices"] = chosen
    tree = binary_tree(10, F(1, 16), budget)
    current = Model.build(tree, [[(F(1, 2), F(1, 2)) for _ in tree.internal] for _ in range(8)], budget)
    data = Dataset.build(current, [(tuple(F(int(v), 1 << 24) for v in gates), int(label), 1)
                                  for gates, label in zip(train_gates, train_labels)], budget)
    current, initial_bytes = saved_roundtrip(current, 53, directory, "initial", budget)
    last_saved = "initial"
    report["initial"] = {"identity": current.identity, "saved": initial_bytes,
                         "train": metrics(current, train_gates, train_labels, 24),
                         "test": metrics(current, test_gates, test_labels, 24)}
    baseline_started, baseline_ops = time.perf_counter(), budget.operations
    initial_counts = count_shard(current, data, tuple(range(len(data.rows))), budget)
    baseline, _ = step(current, initial_counts, F(1, 8), F(0), budget)
    baseline = quantize(current, baseline, F(1, 8), 53, budget)
    baseline, baseline_bytes = saved_roundtrip(baseline, 53, directory, "direct_counts_baseline", budget)
    report["direct_counts_baseline"] = {
        "identity": baseline.identity, "saved": baseline_bytes,
        "train": metrics(baseline, train_gates, train_labels, 24),
        "test": metrics(baseline, test_gates, test_labels, 24),
        "driver_wall_seconds": time.perf_counter() - baseline_started,
        "budgeted_operations": budget.operations - baseline_ops}
    report["status"] = "not_started"
    c, kappa, epsilon = F(1, 2), F(1), F(1, 10)
    try:
        for index in range(13):
            tick, before = time.perf_counter(), budget.operations
            pieces = tuple(interval_count_shard(current, data, tuple(range(s, len(data.rows), 4)),
                                                96, budget) for s in range(4))
            counts = merge_interval_summaries(current, data, pieces, budget)
            gap = interval_global_gap(current, counts, budget)
            event = {"iteration": index, "parent": current.identity, "gap": gap}
            if gap["raw_upper"] <= counts.weight * epsilon:
                event["decision"] = assess(current, counts.producer, current, gap["raw_lower"],
                                            gap["raw_upper"], gap["raw_count_l1_error"],
                                            c, kappa, epsilon, 96, budget)
                report["status"] = "epsilon_optimal"
                event.update(driver_wall_seconds=time.perf_counter()-tick,
                             budgeted_operations=budget.operations-before)
                report["trace"].append(event)
                break
            if index == 12:
                event["decision"] = {"status": "update_budget"}
                report["status"] = "update_budget"
                event.update(driver_wall_seconds=time.perf_counter()-tick,
                             budgeted_operations=budget.operations-before)
                report["trace"].append(event)
                break
            candidate, update = step(current, counts.producer, c, kappa, budget)
            candidate = quantize(current, candidate, c, 53, budget)
            stem = f"candidate_{index:03d}"
            candidate, saved = saved_roundtrip(candidate, 53, directory, stem, budget)
            decision = assess(current, counts.producer, candidate, gap["raw_lower"], gap["raw_upper"],
                              gap["raw_count_l1_error"], c, kappa, epsilon, 96, budget)
            event.update(update=update, saved=saved, decision=decision,
                         driver_wall_seconds=time.perf_counter()-tick,
                         budgeted_operations=budget.operations-before)
            if decision["candidate_adopted"]:
                current, last_saved = candidate, stem
                event["train"] = metrics(current, train_gates, train_labels, 24)
            report["trace"].append(event)
            (directory / "trace_checkpoint.json").write_text(json.dumps(report, indent=2, default=str))
            if not decision["candidate_adopted"]:
                report["status"] = "inconclusive"
                break
    except Refusal as error:
        report["status"] = "budget_or_validity_refusal"
        report["refusal"] = str(error)
    report["final"] = {"identity": current.identity, "saved_stem": last_saved,
                       "train": metrics(current, train_gates, train_labels, 24),
                       "test": metrics(current, test_gates, test_labels, 24)}
    for extension in ("json", "f64"):
        (directory / ("final." + extension)).write_bytes((directory / (last_saved + "." + extension)).read_bytes())
    report["accepted_updates"] = sum(event["decision"].get("candidate_adopted", False)
                                     for event in report["trace"])
    report["budget"] = budget.receipt()
    report["cost"] = {"driver_wall_seconds_after_imports": time.perf_counter()-started,
                      "cpu_seconds_after_imports": time.process_time()-cpu_started,
                      "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "artifact_bytes_before_result": sum(p.stat().st_size for p in directory.iterdir() if p.is_file())}
    report["semantic_scope"] = "exact rational objective on frozen dyadic gates; float64 displayed metrics; no decoder or model-body training"
    (directory / "result.json").write_text(json.dumps(report, indent=2, default=str) + "\n")
    print(json.dumps({"status": report["status"], "accepted_updates": report["accepted_updates"],
                      "initial": report["initial"]["test"], "baseline": report["direct_counts_baseline"]["test"],
                      "final": report["final"]["test"], "budget": report["budget"], "cost": report["cost"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)
