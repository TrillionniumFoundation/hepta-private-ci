# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Retrospective 2^3 model-component ablation on the already exposed first64."""
import argparse
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import numpy as np

PARENT_FAMILY = "0ed0c6306b2bdb1335d1d0b55ce99f297dc3354af2bacfa835ac3fe27ea67c4b"
BP = "adam_lr1e3_step5000"
NAMES = ("e6", "representation", "continuation", "representation_continuation",
         "belief", "representation_belief", "continuation_belief", "full_bp")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def save(path, value):
    raw = value if isinstance(value, bytes) else encode(value)
    with path.open("xb") as f:
        f.write(raw)
    if path.read_bytes() != raw:
        raise RuntimeError("readback mismatch")
    return pin(raw)


def load_context(root):
    sys.path.insert(0, str(root.resolve()))
    import benchmark_common as bc
    from apply_fresh import generation_inputs
    family, models, nets = bc.family_inputs(PARENT_FAMILY)
    generation, cases = generation_inputs(root/"fresh_generation", PARENT_FAMILY)
    applied = root/"fresh_applied"
    output_manifest_raw = (applied/"OUTPUT_MANIFEST.json").read_bytes()
    pins = {p["name"]: p for p in json.loads(output_manifest_raw)}
    seal_raw = bc.checked(applied/"ACTION_SEAL.json", pins["ACTION_SEAL.json"])
    seal = json.loads(seal_raw)
    if seal["family_sha256"] != PARENT_FAMILY or not bc.mc.load(applied/"RESULT.json")["completed"]:
        raise ValueError("initial prospective application incomplete")
    return bc, family, models, generation, cases, applied, pins, seal


def freeze(args):
    bc, family, originals, generation, cases, applied, pins, seal = load_context(args.source)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    models = {}
    for code, name in enumerate(NAMES):
        model = copy.deepcopy(originals["e6"])
        target, trained = model["network"], originals[BP]["network"]
        if code & 1:
            target["w1"], target["b1"] = copy.deepcopy(trained["w1"]), copy.deepcopy(trained["b1"])
        if code & 2:
            target["w2"][:3], target["b2"][:3] = copy.deepcopy(trained["w2"][:3]), copy.deepcopy(trained["b2"][:3])
        if code & 4:
            target["w2"][3], target["b2"][3] = copy.deepcopy(trained["w2"][3]), trained["b2"][3]
        path = output/(name+"_MODEL.json")
        models[name] = {"file": path.name, "factor_mask": code, **save(path, model)}
    protocol = {"schema": "hepta.retrospective-mlp-factorial.v1", "parent_family_sha256": PARENT_FAMILY,
       "source_study": str(args.source.resolve()), "source_code": pin(Path(__file__).read_bytes()),
       "source_family": pin((args.source/"FAMILY.json").read_bytes()),
       "applied_manifest": pin((applied/"OUTPUT_MANIFEST.json").read_bytes()),
       "generation_seal": pin((generation/"ALL_GRAPHS_BEFORE_ACTOR.json").read_bytes()),
       "original_action_seal": pin((applied/"ACTION_SEAL.json").read_bytes()),
       "original_value_manifest": pin((args.source/"fresh_evaluation/OUTPUT_MANIFEST.json").read_bytes()),
       "models": models, "arms": list(NAMES), "worlds": 64,
       "components": {"1": "representation W1/b1", "2": "continuation rows0:3 W2/b2", "4": "belief row3 W2/b2 and coupled Call/Put"},
       "selection_scope": "Post-result attribution of fixed lr1e-3 step5000 on already exposed first64; not independent confirmation",
       "analysis": "All eight counterfactual combinations, exact per-world Shapley decomposition for utility/calls/CVaR; retain every negative result",
       "new_fit_steps": 0, "new_worlds": 0, "production_adoption": False,
       "phase_CPU_cap_seconds": 300, "phase_wall_cap_seconds": 360}
    save(output/"PROTOCOL.json", protocol)
    print(json.dumps(pin((output/"PROTOCOL.json").read_bytes())), flush=True)


def open_run(args):
    raw = (args.output/"PROTOCOL.json").read_bytes()
    if pin(raw)["sha256"] != args.protocol_sha256:
        raise ValueError("protocol changed")
    protocol = json.loads(raw)
    if protocol["source_code"] != pin(Path(__file__).read_bytes()):
        raise ValueError("source changed after freeze")
    context = load_context(args.source)
    bc = context[0]
    for path, key in ((args.source/"FAMILY.json", "source_family"),
                      (args.source/"fresh_applied/OUTPUT_MANIFEST.json", "applied_manifest"),
                      (context[3]/"ALL_GRAPHS_BEFORE_ACTOR.json", "generation_seal"),
                      (args.source/"fresh_applied/ACTION_SEAL.json", "original_action_seal"),
                      (args.source/"fresh_evaluation/OUTPUT_MANIFEST.json", "original_value_manifest")):
        if pin(path.read_bytes()) != protocol[key]:
            raise ValueError("bound source evidence changed: "+key)
    bc.mc.bounds(300, 360)
    nets = {}
    for arm, item in protocol["models"].items():
        raw = bc.checked(args.output/item["file"], item)
        nets[arm] = {k: np.asarray(v, dtype=np.float64) for k, v in json.loads(raw)["network"].items()}
    return protocol, context, nets


def apply(args):
    start, cpu = time.monotonic(), time.process_time()
    protocol, context, nets = open_run(args)
    bc, family, originals, generation, cases, applied, pins, old_seal = context
    interface = bc.mc.head_programs.load(bc.DEP/"pinned_source/pinned", np)
    writer = bc.mc.Writer(args.output/"applied")
    seals = {}
    counts = {"worlds": 0, "states": 0, "full_MLP_forward_rows": 0, "anchor_output_word_differences": 0,
              "anchor_action_differences": 0, "new_analytic_core_forward_rows": 0}
    for case in cases["cases"]:
        name, n = case["output_name"], case["states"]
        world = json.loads(gzip.decompress(bc.checked(generation/case["allowed_world"], case["allowed_pin"])))
        core_key = name+"/CORE42.f64le.gz"
        core = np.frombuffer(gzip.decompress(bc.checked(applied/core_key, pins[core_key])), dtype="<f8").reshape(n, 42)
        old_scores = np.frombuffer(gzip.decompress(bc.checked(applied/old_seal["worlds"][name]["scores"]["name"],
                    old_seal["worlds"][name]["scores"])), dtype="<f8").reshape(n, len(old_seal["arms"]), 8)
        old_actions = np.frombuffer(bc.checked(applied/old_seal["worlds"][name]["actions"]["name"],
                     old_seal["worlds"][name]["actions"]), dtype="u1").reshape(n, len(old_seal["arms"]))
        scores = np.empty((n, len(NAMES), 8))
        actions = np.empty((n, len(NAMES)), dtype="u1")
        for i, (state, mask) in enumerate(zip(world["states"], world["masks"])):
            x = bc.x85(world["public"], state, core[i])
            for j, arm in enumerate(NAMES):
                q = bc.full_forward(nets[arm], x, interface)
                scores[i, j], actions[i, j] = q, bc.mc.first(q, mask)
                counts["full_MLP_forward_rows"] += 1
                if arm in ("e6", "full_bp"):
                    old_column = old_seal["arms"].index("e6" if arm == "e6" else BP)
                    counts["anchor_output_word_differences"] += int(np.count_nonzero(q.view("<u8") != old_scores[i, old_column].view("<u8")))
                    counts["anchor_action_differences"] += int(actions[i, j] != old_actions[i, old_column])
        if counts["anchor_output_word_differences"] or counts["anchor_action_differences"]:
            raise RuntimeError("factorial anchors differ from evaluated original models")
        ap = writer.save(name+"/ACTIONS.u8", actions.tobytes())
        sp = writer.save(name+"/OUT8.f64le.gz", gzip.compress(scores.astype("<f8").tobytes(), mtime=0))
        seals[name] = {"actions": ap, "scores": sp, "states": n}
        counts["worlds"] += 1
        counts["states"] += n
    writer.json("ACTION_SEAL.json", {"arms": list(NAMES), "worlds": seals,
                "all_actions_frozen_before_value_evaluation": True, "protocol_sha256": args.protocol_sha256})
    result = {"completed": True, "counts": counts, "CPU_seconds": time.process_time()-cpu,
              "wall_seconds": time.monotonic()-start, "retrospective_only": True, "new_fit_steps": 0}
    writer.json("RESULT.json", result)
    writer.finish()
    print(json.dumps(result), flush=True)


def evaluate(args):
    start, cpu = time.monotonic(), time.process_time()
    sys.set_int_max_str_digits(50000)
    protocol, context, nets = open_run(args)
    bc, family, originals, generation, cases, applied, pins, old_seal = context
    source = args.output/"applied"
    if not bc.mc.load(source/"RESULT.json")["completed"]:
        raise ValueError("factorial action generation incomplete")
    seal = bc.mc.load(source/"ACTION_SEAL.json")
    if seal["protocol_sha256"] != args.protocol_sha256:
        raise ValueError("wrong action generation")
    old_root = args.source/"fresh_evaluation"
    old_pins = {x["name"]: x for x in bc.mc.load(old_root/"OUTPUT_MANIFEST.json")}
    writer = bc.mc.Writer(args.output/"evaluation")
    rows, decomposition, counts = [], [], {}
    metrics = {"utility": ("canonical_vs_e6", "root", "exact"),
               "calls": ("calls_vs_e6", "root", "exact"), "CVaR95": ("cvar95_delta", "exact")}
    components = ("representation", "continuation", "belief")
    anchors = 0
    for case in cases["cases"]:
        name, n = case["output_name"], case["states"]
        world = json.loads(gzip.decompress(bc.checked(generation/case["world"], case["world_pin"])))
        ident = seal["worlds"][name]["actions"]
        matrix = np.frombuffer(bc.checked(source/ident["name"], ident), dtype="u1").reshape(n, len(NAMES))
        actions = {arm: matrix[:, j].tobytes() for j, arm in enumerate(NAMES)}
        report, detail, observed_counts = bc.eval_world(world, actions)
        original = json.loads(bc.checked(old_root/(name+"/SUMMARY.json"), old_pins[name+"/SUMMARY.json"]))
        dec = {"world": name, "laws": {}}
        for law in bc.mc.LAWS:
            dec["laws"][law] = {}
            for metric, path in metrics.items():
                values = []
                for arm in NAMES:
                    value = report[law][arm]
                    for key in path:
                        value = value[key]
                    values.append(F(value))
                for arm, original_arm in (("e6", "e6"), ("full_bp", BP)):
                    old = original["laws"][law][original_arm]
                    for key in path:
                        old = old[key]
                    if values[NAMES.index(arm)] != F(old):
                        raise ArithmeticError("value anchor mismatch")
                    anchors += 1
                shapley = []
                for i in range(3):
                    total = F(0)
                    for subset in range(8):
                        if subset & (1 << i):
                            continue
                        k = subset.bit_count()
                        weight = F(math.factorial(k)*math.factorial(2-k), 6)
                        total += weight*(values[subset | (1 << i)]-values[subset])
                    shapley.append(total)
                if sum(shapley, F(0)) != values[7]-values[0]:
                    raise ArithmeticError("exact Shapley efficiency identity failed")
                dec["laws"][law][metric] = {component: bc.mc.scalar(value) for component, value in zip(components, shapley)}
        row = {"world": name, "group": case["group"], "split": case["split"], "states": n, "laws": report}
        writer.json(name+"/SUMMARY.json", row)
        writer.json(name+"/EXACT_DETAILS.json.gz", detail)
        rows.append(row)
        decomposition.append(dec)
        for key, value in observed_counts.items():
            counts[key] = counts.get(key, 0)+value
        if len(rows) % 16 == 0:
            print(json.dumps({"phase": "factorial_evaluate", "worlds": len(rows)}), flush=True)
    attribution = {law: {metric: {component: bc.mean_record([F(d["laws"][law][metric][component]["exact"]) for d in decomposition])
                                  for component in components} for metric in metrics} for law in bc.mc.LAWS}
    writer.json("AGGREGATES.json", bc.aggregates(rows, list(NAMES)))
    writer.json("SHAPLEY.json", {"means": attribution, "per_world_exact": decomposition,
       "scope": "Exact fixed-world model-component counterfactual decomposition; retrospective; not independent confirmation or real-market causality"})
    result = {"completed": True, "worlds": len(rows), "arms": len(NAMES), "counts": counts,
              "exact_anchor_value_checks": anchors, "exact_Shapley_efficiency_checks": 64*2*3,
              "CPU_seconds": time.process_time()-cpu, "wall_seconds": time.monotonic()-start,
              "new_fit_steps": 0, "new_worlds": 0, "retrospective_only": True, "production_adoption": False}
    writer.json("RESULT.json", result)
    writer.finish()
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("freeze", "apply", "evaluate"))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol-sha256")
    args = parser.parse_args()
    {"freeze": freeze, "apply": apply, "evaluate": evaluate}[args.phase](args)
