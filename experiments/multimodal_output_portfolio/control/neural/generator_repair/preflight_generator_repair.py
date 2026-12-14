#!/usr/bin/env python3
"""Read-only static preflight and independent symbolic Linear accounting.

No dataset, Torch model, training, selection, or heldout is executed here.
Actual backward reachability is checked by the frozen runner on its first
declared training batch and then accumulated throughout the real experiment.
"""
import argparse
import ast
import builtins
import hashlib
import importlib.util
import json
import symtable
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_contract(path):
    spec = importlib.util.spec_from_file_location("repair_preflight_contract", path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def parameter_shapes():
    p = {}
    dims, w = (32, 32, 36, 108), 12
    for m, d in enumerate(dims):
        p[f"enc.{m}.weight"], p[f"enc.{m}.bias"] = (w, d), (w,)
        p[f"refine.{m}.weight"], p[f"refine.{m}.bias"] = (w, w), (w,)
        p[f"heads.{m}.0.weight"], p[f"heads.{m}.0.bias"] = (24, w), (24,)
        p[f"heads.{m}.2.weight"], p[f"heads.{m}.2.bias"] = (d, 24), (d,)
    p["fuse.weight"], p["fuse.bias"] = (w, 4 * w), (w,)
    for name in ("drift", "cs", "out"):
        p[f"core.{name}.weight"] = (w, w)
    p["core.gates.weight"], p["core.gates.bias"] = (2 * w, 2 * w), (2 * w,)
    p["core.cin.weight"], p["core.cin.bias"] = (w, w), (w,)
    p["core.norm.weight"], p["core.norm.bias"] = (w,), (w,)
    for name in ("diffusion", "recovery", "regeneration", "adaptation", "decay",
                 "rate", "boundary", "bias"):
        p["core." + name] = (w,)
    return p


def size(shape):
    value = 1
    for d in shape:
        value *= d
    return value


def symbolic_linears(config, arm):
    full = arm != "decoder_only"
    records = []
    def add(name, inputs, outputs, input_grad, weight_grad, reached):
        fwd = inputs * outputs
        back = fwd * (int(input_grad) + int(weight_grad)) if reached else 0
        records.append({"name": name, "forward_mac": fwd,
                        "input_requires_grad": input_grad, "weight_requires_grad": weight_grad,
                        "output_gradient_expected_reached": reached,
                        "backward_mac": back})
    for m, d in enumerate((32, 32, 36, 108)):
        add(f"enc.{m}", d, 12, False, full, full)
    add("fuse", 48, 12, full, full, full)
    # All five are connected to event/nc/z. Gates have zero upstream values at
    # initial v=e=0 but are graph-connected; actual hook firing is verified live.
    add("core.gates", 24, 24, full, False, full)
    for name in ("drift", "cin", "cs", "out"):
        add("core." + name, 12, 12, full, full, full)
    for m, d in enumerate((32, 32, 36, 108)):
        add(f"heads.{m}.0", 12, 24, full, True, True)
        add(f"heads.{m}.2", 24, d, True, True, True)
    add("auxiliary", 12, 12, full, True, True)
    return records


def analyze(source_dir):
    config_path = source_dir / "contract.py"
    runner_path = source_dir / "run_generator_repair.py"
    protocol_path = source_dir / "PROTOCOL.md"
    config = load_contract(config_path)
    sources = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
               for p in sorted(source_dir.glob("*")) if p.is_file() and p.suffix in (".py", ".md")}
    tree = ast.parse(runner_path.read_text(), filename=str(runner_path))
    constants = {}
    for item in tree.body:
        if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name):
            if isinstance(item.value, ast.Constant):
                constants[item.targets[0].id] = item.value.value
    assert constants["PROTOCOL_SHA"] == sha(protocol_path)
    assert constants["CONTRACT_SOURCE_SHA"] == sha(config_path)
    unresolved = []
    for path in source_dir.glob("*.py"):
        source = path.read_text()
        compile(source, str(path), "exec")
        table = symtable.symtable(source, str(path), "exec")
        module_names = set(table.get_identifiers()) | set(dir(builtins)) | {"__file__", "__name__"}
        def scan(scope):
            for name in scope.get_identifiers():
                symbol = scope.lookup(name)
                if symbol.is_referenced() and symbol.is_global() and name not in module_names:
                    unresolved.append([path.name, scope.get_name(), name])
            for child in scope.get_children():
                scan(child)
        scan(table)
    assert not unresolved, unresolved
    shapes = parameter_shapes()
    assert sum(size(s) for s in shapes.values()) == 11512
    assert sum(size(s) for n, s in shapes.items() if n.startswith("heads.")) == 6448
    per_arm = {}
    for arm in config.ARMS:
        names = [n for n in shapes if config.generator_trainable(n, arm)]
        count = sum(size(shapes[n]) for n in names) + 156
        assert count == config.TRAINABLE_PARAMETERS[arm]
        linears = symbolic_linears(config, arm)
        forward = sum(r["forward_mac"] for r in linears)
        backward = sum(r["backward_mac"] for r in linears)
        assert forward == 10512 and len(linears) == 19
        assert forward + backward == config.TRAIN_REQUEST_MAC[arm]
        per_arm[arm] = {"trainable_parameter_count": count,
                        "trainable_generator_names": sorted(names),
                        "frozen_generator_names": sorted(set(shapes) - set(names)),
                        "per_request_forward_mac": forward,
                        "per_request_backward_mac": backward,
                        "per_request_training_mac": forward + backward,
                        "linears": linears}
    independent = {
        "training_forward_dense_macs": 18 * 20 * 4096 * 10512,
        "training_forward_backward_dense_macs": 6 * 20 * 4096 * (21792 + 28464 + 28464),
        "training_backward_dense_macs": 6 * 20 * 4096 * (21792 + 28464 + 28464 - 3 * 10512),
        "candidate_and_selected_evaluation_forward_macs": 18 * 7 * 1024 * 10512,
        "original_heldout_baseline_forward_macs": 6 * 2 * 1024 * 10368,
        "all_forward_dense_macs": 16984276992,
        "all_forward_backward_dense_macs": 40176156672,
        "training_linear_calls": 18 * 320 * 19,
        "candidate_and_selected_evaluation_linear_calls": 18 * 7 * 4 * 19,
        "original_heldout_baseline_linear_calls": 6 * 2 * 4 * 18,
        "all_linear_calls": 119880,
        "optimizer_steps": 5760,
        "parameter_update_entries": 6 * 320 * (6604 + 10396 + 10396),
        "steps_per_run": 320, "requests_per_run": 81920, "runs": 18}
    assert independent == config.planned_cost()
    fit_nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "fit"]
    assert len(fit_nodes) == 1
    calls_in_fit = [n.func.id for n in ast.walk(fit_nodes[0])
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
    assert not set(calls_in_fit) & {"dictionary", "semantic_scores", "evidence"}
    event_lines = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "event":
            if node.args and isinstance(node.args[0], ast.Constant):
                event_lines[node.args[0].value] = node.lineno
    dictionary_calls = [n.lineno for n in ast.walk(tree)
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "dictionary"]
    heldout_assignments = [n.lineno for n in ast.walk(tree)
                          if isinstance(n, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "heldouts" for t in n.targets)]
    assert len(dictionary_calls) == len(heldout_assignments) == 1
    assert event_lines["all_training_finished"] < dictionary_calls[0]
    assert event_lines["all_selection_frozen"] < heldout_assignments[0]
    return {"complete": True, "scope": "static source/hash/parameter/Linear-algebra preflight; no scientific run",
            "sources": sources, "contract_sha256": config.canonical_hash(config.contract()),
            "original_generator_parameters": 11512, "per_arm": per_arm,
            "planned_cost": independent, "unresolved_globals": unresolved,
            "training_dictionary_call_absent": True,
            "all_training_before_dictionary_and_select": True,
            "all_selection_freeze_before_heldout_construction": True,
            "actual_backward_reachability": "Not asserted by static algebra; live first-batch and full-run hooks must pass."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    report = analyze(Path(args.source_dir).resolve())
    Path(args.output).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": report["complete"], "planned_cost": report["planned_cost"],
                      "output": args.output}))

