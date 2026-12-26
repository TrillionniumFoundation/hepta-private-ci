"""Freeze a small functional workload, using a queue/set reachability oracle.

This prepares input data only. It does not import HIA, emit code, execute a
model, perform training, or claim a result from the HIA service.
"""
from collections import deque
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def encode(rows):
    assert len(rows) == 8
    return sum(sum(1 << j for j in set(row)) << (8 * i)
               for i, row in enumerate(rows))


def reference(rows, seeds):
    # A graph traversal, independent of the HIA's repeated bitmap expansion.
    visited = {i for i in range(8) if seeds & (1 << i)}
    pending = deque(sorted(visited))
    while pending:
        vertex = pending.popleft()
        for target in rows[vertex]:
            if target not in visited:
                visited.add(target)
                pending.append(target)
    return sum(1 << i for i in visited)


def main():
    cases, groups = [], []

    def add(group, rows, seeds):
        cases.append({"function": "wsp_dependency_closure",
                      "arguments": [encode(rows), seeds],
                      "expected": {"status": "returned",
                                   "values": [reference(rows, seeds)]}})
        groups.append(group)

    # Explicit example dependency contract, not extracted from Hepta weights.
    example = [[1, 2, 3], [2, 3, 4], [3, 5], [4, 5, 6, 7],
               [5, 6, 7], [6], [7], []]
    for seeds in range(256):
        add("declared_example_all_seed_sets", example, seeds)
    for source in range(8):
        for target in range(8):
            rows = [[] for _ in range(8)]
            rows[source].append(target)
            add("each_single_edge_from_source", rows, 1 << source)
    for shift in range(8):
        order = [(shift + i) % 8 for i in range(8)]
        rows = [[] for _ in range(8)]
        for source, target in zip(order, order[1:]):
            rows[source].append(target)
        for seed in range(8):
            add("rotated_length_seven_paths", rows, 1 << seed)
    cycle = [[(i + 1) % 8] for i in range(8)]
    for seed in range(8):
        add("eight_vertex_cycle", cycle, 1 << seed)
    for seeds in [0, *[1 << i for i in range(8)], 255]:
        add("empty_graph", [[] for _ in range(8)], seeds)
        add("complete_graph", [list(range(8)) for _ in range(8)], seeds)

    assert len(cases) == 412
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    objective = {"schema": "hepta.hia.agent.objective.v1",
                 "metric": "artifact_bytes",
                 "required_claims": ["core_admission", "encoding_check"],
                 "allow_unchanged": True, "min_improvement_ratio": 0,
                 "require_net_benefit": False}
    costs = {"schema": "hepta.hia.agent.cost-policy.v1",
             "external_costs": {"model_tokens": None, "model_wall_ns": None,
                                "discovery_wall_ns": None},
             "external_costs_complete": False, "expected_invocations": "0"}
    for name, value in [("workload.json", workload),
                        ("objective.json", objective),
                        ("cost_policy.json", costs),
                        ("case_groups.json", groups)]:
        data = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
        target = ROOT / name
        if target.exists() and target.read_bytes() != data:
            raise RuntimeError("refusing to overwrite a different frozen input: " + name)
        if not target.exists():
            with target.open("xb") as handle:
                handle.write(data)
    selected = ["semantic_dependencies.hepta", "freeze_workload.py",
                "workload.json", "objective.json", "cost_policy.json",
                "case_groups.json"]
    manifest = {"schema": "hepta.wsp.dependency-functional-input.v1",
                "planned_cases": len(cases),
                "case_groups": {g: groups.count(g) for g in sorted(set(groups))},
                "oracle": "queue/set graph reachability",
                "model_inputs": 0, "training_steps": 0,
                "native_execution_performed_by_this_preparer": False,
                "baseline_policy": "same exact HIA image; functional qualification only",
                "general_machine_proof_claimed": False,
                "inputs": [{"name": name, "bytes": (ROOT / name).stat().st_size,
                            "sha256": sha256((ROOT / name).read_bytes()).hexdigest()}
                           for name in selected]}
    data = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    path = ROOT / "INPUT_MANIFEST.json"
    if path.exists() and path.read_bytes() != data:
        raise RuntimeError("input manifest already belongs to different bytes")
    if not path.exists():
        with path.open("xb") as handle:
            handle.write(data)
    print(data.decode(), end="")


if __name__ == "__main__":
    main()
