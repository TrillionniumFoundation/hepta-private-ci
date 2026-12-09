"""Complete actual RR cases, fixed 000 risk paths, and full finite derivative records."""

from fractions import Fraction as F
import gzip
import json
import time

import numpy as np
import torch

from admission import require, sha, write
from objective import build as ndu_forms
from plan import identity
from risk_bridge import forms as risk_forms, select
from rr_tree import RRTree
from values import attach_values, root_interval
from proper_joint_data_v1.contract import array_sha


class Prefix:
    def __init__(self, log, prefix):
        self.log, self.prefix = log, prefix

    def record(self, operation, event, address=()):
        self.log.record(operation, event, (self.prefix, *address))


def generate(experiment, model, declared, geometry, protocol, p, directory, operations, context):
    directory.mkdir()
    require(torch.is_grad_enabled() and all(param.grad is None for param in model.parameters()),
            "All phases require the qualified gradient-enabled forward law and cleared gradients")
    write(directory / "CASE.json", declared)
    write(directory / "SHAPES.json", geometry)
    arrays, provenance = experiment.table.public(declared["mask"], declared["input_seed"])
    require(set(arrays) == {"image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens"},
            "Only the original seven public input fields may enter the generator")
    write(directory / "INPUT.json", provenance)
    with (directory / "PUBLIC.npz").open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
    bindings = {"input": array_sha(arrays), "model": experiment.digest(model.state_dict()),
                "profile": identity(p.specification()), "policy": protocol["schedule"],
                "generation_source": protocol["parent_source_manifest_sha256"],
                "full_target_data": protocol["data_result_sha256"]}
    first = RRTree(model, {**protocol, "schema": declared["root_namespaces"][0]}, operations)
    context.update(phase="encode", adapter=first)
    encoded = first.encode_case(public, declared["mask"], directory)
    items, adapters = [], []
    for index, shape in enumerate(geometry["roots"]):
        adapter = first if index == 0 else RRTree(model, {**protocol, "schema": shape["namespace"]}, Prefix(operations, index))
        context.update(phase="complete_RR_root", root=index, adapter=adapter)
        tree, leaves = adapter.build_rr(public, declared["mask"], directory / f"tree-{index:02d}", bindings, p, shape["shape"], encoded)
        items.append({"shape": shape["shape"], "tree": tree, "leaves": leaves, "edge_scores": adapter.edge_scores})
        adapters.append(adapter)
    return {"arrays": arrays, "public": public, "items": items, "adapters": adapters,
            "leaves": [leaf for item in items for leaf in item["leaves"]], "bindings": bindings}


def evaluate(experiment, bundle, declared, protocol, p, directory, operations, context):
    selected, _ = select(bundle["items"])
    receipts = [{"particle": i, "status": leaf["receipt"]["status"],
                 "path_sha256": sha(leaf["directory"] / "DELIVERY.json"),
                 "observation_sha256": leaf["receipt"]["observation_sha256"]} for i, leaf in enumerate(selected)]
    context["phase"] = "full_target_after_all_actual_deliveries"
    operations.record("target_readback", "attempt")
    targets, weights, sampled, receipt = experiment.table.full_targets(bundle["arrays"], declared["mask"], declared["target_seeds"], receipts)
    operations.record("target_readback", "returned")
    write(directory / "TARGETS.json", receipt)
    valuation = attach_values(bundle["leaves"], targets, weights, protocol["terminal_dyadic_bits"])
    intervals = [root_interval(item["tree"], item["shape"], p, protocol["terminal_dyadic_bits"]) for item in bundle["items"]]
    for index, item in enumerate(bundle["items"]):
        write(directory / f"TREE-{index:02d}.json", item["tree"])
    ndu, coefficients, ndu_receipt = ndu_forms(p, bundle["items"], targets, weights)
    interval = tuple(sum(row[k] for row in intervals) / 4 for k in (0, 1))
    observed = F.from_float(float(ndu["raw"].detach()))
    require(max(abs(observed - value) for value in interval) <= F(1, 10**12), "RR primal failed its native outward interval gate")
    operations.record("kernel_loss", "attempt")
    bridge = risk_forms(experiment, bundle["items"], targets, weights, sampled)
    operations.record("kernel_loss", "returned")
    with gzip.open(directory / "RISK_LOSS.json.gz", "xt") as handle:
        json.dump(bridge["receipt"], handle, sort_keys=True, allow_nan=False)
    write(directory / "NDU_OBJECTIVE.json", {**ndu_receipt, "root_inverse_intervals": [list(map(str, row)) for row in intervals],
          "case_mean_inverse_interval": list(map(str, interval)), "valuation": valuation})
    write(directory / "RISK_CV.json", bridge["cv_receipt"])
    return {**bundle, "targets": targets, "weights": weights, "sampled": sampled, "ndu": ndu,
            "ndu_coefficients": coefficients, "bridge": bridge, "root_intervals": intervals,
            "summary": {"case_id": declared["case_id"], "index": declared["index"], "mask": declared["mask"],
                "role": declared["role"], "ndu_J": float(ndu["raw"].detach()), "root_inverse_intervals": [list(map(str, row)) for row in intervals],
                "joint": bridge["joint"].risk, "marginal": bridge["forms"]["marginal", "target_text_rb"].risk,
                "joint_sampled_text": bridge["forms"]["joint", "target_rb"].risk,
                "actual_outputs": len(bundle["leaves"]), "actual_core_transitions": sum(len(item["edge_scores"]) for item in bundle["items"]),
                "ndu_receipt_sha256": sha(directory / "NDU_OBJECTIVE.json"), "risk_loss_sha256": sha(directory / "RISK_LOSS.json.gz"),
                "target_receipt_sha256": sha(directory / "TARGETS.json")}}


def derivative(experiment, model, objective, leaves, directory, label, operations, retain=False, allow_absent_heads=False):
    named = experiment.parameters(model)
    heads = tuple(head for leaf in leaves for head in leaf["head_logits"])
    operations.record("autograd", "attempt", (label,))
    values = torch.autograd.grad(objective, (*[param for _, param in named], *heads), allow_unused=True, retain_graph=retain)
    operations.record("autograd", "returned", (label,))
    # Preserve the actual derivative, including absent coordinates, before validating it.
    with (directory / (label + ".npz")).open("xb") as handle:
        np.savez_compressed(handle, **{f"p{i:02d}": value.detach().numpy() for i, value in enumerate(values[:55]) if value is not None},
                            **{f"text_head_{i:03d}": value.detach().numpy() for i, value in enumerate(values[55:]) if value is not None})
    require(all(value is not None and value.shape == param.shape and value.dtype == torch.float64
                and bool(torch.isfinite(value).all()) for (_, param), value in zip(named, values[:55], strict=True)),
            "A complete original generator derivative is missing, nonfinite or misshaped")
    require(all((value is None and allow_absent_heads) or (value is not None and value.shape == head.shape
                and bool(torch.isfinite(value).all())) for head, value in zip(heads, values[55:], strict=True)),
            "Invalid terminal-head derivative")
    receipt = {"parameter_order": [name for name, _ in named], "scalars": 589968,
               "file_sha256": sha(directory / (label + ".npz")), "absent_text_heads": [i for i, v in enumerate(values[55:]) if v is None],
               "generator_squared_norm": sum(float(v.square().sum()) for v in values[:55]),
               "tensor_tree_sha256": experiment.digest({name: value for (name, _), value in zip(named, values[:55], strict=True)})}
    write(directory / (label + ".json"), receipt)
    return values, receipt


def combined_head_check(case, gradients, arm, multiplier):
    label = "raw" if arm == "raw_ndu" else "whole_tree_gaussian_cv"
    selected = {id(leaf): i for i, leaf in enumerate(case["bridge"]["selected"])}
    maximum = 0.0
    for index, leaf in enumerate(case["leaves"]):
        for h, (probability, token) in enumerate(zip(leaf["head_probabilities"], leaf["observation"]["text"], strict=True)):
            basis = -probability.detach().clone()
            basis[int(token)] += 1
            expected = case["ndu_coefficients"][index][label] * basis
            if id(leaf) in selected:
                reference = case["bridge"]["joint"].logit_reference[selected[id(leaf)]][h]
                expected += multiplier * torch.tensor([float(v) for v in reference], dtype=torch.float64)
            maximum = max(maximum, float((gradients[55 + 2*index + h][0] - expected).abs().max()))
    require(maximum <= 1e-9, "Combined objective changed its analytic direct categorical partials")
    return maximum


def release(case, context):
    for adapter in case["adapters"]:
        adapter.leaves.clear()
        adapter.edge_scores.clear()
    context["adapter"] = None
