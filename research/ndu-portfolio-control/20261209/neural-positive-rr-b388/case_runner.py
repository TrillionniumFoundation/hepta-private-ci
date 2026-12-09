"""One fully retained RR case; controls never enter primary summaries."""

from fractions import Fraction as F

from admission import require, sha, write
from gradients import differentiate
from objective import build
from parity import verify as verify_path
from plan import seed
from rr_tree import RRTree
from values import attach_values, root_interval
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import validate_model


class ScopedLog:
    def __init__(self, log, prefix):
        self.log, self.prefix = log, prefix

    def record(self, operation, event, address=()):
        self.log.record(operation, event, (self.prefix, *address))


def run(model, declared, geometry, protocol, p, inputs, table, out, operations,
        moments, pairs, before, buffers, execution, context):
    mask, role = declared["mask"], declared["role"]
    here = out / (role.lower() + f"-mask-{mask:02d}-rep-{declared['replicate']:02d}")
    here.mkdir()
    write(here / "CASE.json", declared)
    write(here / "SHAPES.json", geometry)
    arrays, public, spec = inputs[mask]
    log = ScopedLog(operations, declared["case_id"])
    first = RRTree(model, {**protocol, "schema": declared["root_namespaces"][0]}, log)
    context.update(stage={"case_id": declared["case_id"], "phase": "case_encoder"}, adapter=first)
    encoded = first.encode_case(public, mask, here)
    items, adapters = [], []
    for index, root_geometry in enumerate(geometry["roots"]):
        adapter = first if index == 0 else RRTree(model, {**protocol, "schema": root_geometry["namespace"]},
                                                 ScopedLog(log, f"root-{index}"))
        context.update(stage={"case_id": declared["case_id"], "root": index, "phase": "complete_RR_tree"}, adapter=adapter)
        tree, leaves = adapter.build_rr(public, mask, here / f"tree-{index:02d}", spec["bindings"],
                                       p, root_geometry["shape"], encoded)
        items.append({"shape": root_geometry["shape"], "tree": tree, "leaves": leaves,
                      "edge_scores": adapter.edge_scores})
        adapters.append(adapter)
    all_leaves = [leaf for item in items for leaf in item["leaves"]]
    outputs = len(all_leaves)
    cores = sum(len(item["edge_scores"]) for item in items)
    intervals = []
    if role == "PARITY":
        require(len(items) == len(all_leaves) == 1 and cores == 3, "Parity must be exactly one complete branch")
        namespace = declared["root_namespaces"][0]
        particle = {"index": 0, "core_seeds": [seed(namespace, mask, "core", (0,) * d) for d in (1, 2, 3)],
                    "emission_seed": seed(namespace, mask, "emission", (0, 0, 0))}
        context["stage"] = {"case_id": declared["case_id"], "phase": "original_whole_path_reference"}
        parity = verify_path(model, public, particle, here / "tree-00", here / "original-reference", log,
                             mask, all_leaves[0])
        row = {"parity_sha256": sha(here / "original-reference" / "PARITY.json"),
               "exact_tensor_comparisons": len(parity["exact_tensor_tree_equalities"]), "autograd_calls": 0}
        outputs += 1
        cores += 3
    else:
        context["stage"] = {"case_id": declared["case_id"], "phase": "post_complete_delivery_full_target_read"}
        if role == "PRIMARY":
            require(len(items) == 4, "Four independent roots are required by the unchanged target guard")
            selected = [next(leaf for leaf in item["leaves"] if leaf["address"] == (0, 0, 0)) for item in items]
        else:
            require(role == "MAXIMUM" and len(items) == 1 and outputs == 125 and cores == 155,
                    "The maximum geometry control is incomplete")
            selected = [next(leaf for leaf in all_leaves if leaf["address"] == (i, 0, 0)) for i in range(4)]
        receipts = [{"particle": i, "status": leaf["receipt"]["status"],
                     "path_sha256": sha(leaf["directory"] / "DELIVERY.json"),
                     "observation_sha256": leaf["receipt"]["observation_sha256"]}
                    for i, leaf in enumerate(selected)]
        log.record("target_readback", "attempt", ())
        targets, weights, sampled, target_receipt = table.full_targets(arrays, mask, declared["target_seeds"], receipts)
        log.record("target_readback", "returned", ())
        write(here / "TARGETS.json", target_receipt)
        valuation = attach_values(all_leaves, targets, weights, protocol["terminal_dyadic_bits"])
        intervals = [root_interval(item["tree"], item["shape"], p, protocol["terminal_dyadic_bits"]) for item in items]
        for i, item in enumerate(items):
            write(here / f"TREE-{i:02d}.json", item["tree"])
        context["stage"] = {"case_id": declared["case_id"], "phase": "whole_RR_native_and_proxy_objectives"}
        forms, direct_coefficients, objective = build(p, items, targets, weights)
        case_interval = tuple(sum(row[k] for row in intervals) / len(items) for k in (0, 1))
        primal = F.from_float(float(forms["raw"].detach()))
        error = max(abs(primal - endpoint) for endpoint in case_interval)
        require(error <= F(1, 10**12), "Observed RR primal failed its outward numerical gate")
        objective.update(root_outward_intervals=[list(map(str, pair)) for pair in intervals],
                         case_mean_outward_interval=list(map(str, case_interval)),
                         observed_binary64_primal_abs_error_upper=str(error))
        write(here / "OBJECTIVE.json", objective)
        context["stage"] = {"case_id": declared["case_id"], "phase": "three_complete_generator_derivatives"}
        gradients, derivative_receipt = differentiate(forms, model, all_leaves, direct_coefficients, here, log, declared["case_id"])
        if role == "PRIMARY":
            increments = {}
            for left, right in pairs:
                receipt, vectors = moments[mask, left, right].add(gradients[left], gradients[right])
                increments[left + "__" + right] = receipt
                del vectors
            write(here / "PAIRED_MOMENTS_INCREMENT.json", increments)
        row = {"objective_sha256": sha(here / "OBJECTIVE.json"), "gradient_sha256": sha(here / "GRADIENTS.json"),
               "valuation": valuation, "autograd_calls": 3, "case_mean_inverse": float(primal),
               "root_inverse_intervals": [list(map(str, pair)) for pair in intervals],
               "included_in_primary_statistics": role == "PRIMARY"}
    require(tensor_digest(model.state_dict()) == before and tensor_digest(dict(model.named_buffers())) == buffers
            and validate_model(model) == execution and all(param.grad is None for param in model.parameters()),
            "A qualification case changed model/buffers/execution or accumulated gradients")
    row.update(case_id=declared["case_id"], role=role, mask=mask, replicate=declared["replicate"],
               status="complete_registered_case", actual_complete_outputs=outputs, actual_core_transitions=cores,
               actual_encoders=2 if role == "PARITY" else 1, optimizer_updates=0)
    write(here / "RESULTS.json", row)
    for adapter in adapters:
        adapter.leaves.clear()
        adapter.edge_scores.clear()
    context["adapter"] = None
    return row, intervals
