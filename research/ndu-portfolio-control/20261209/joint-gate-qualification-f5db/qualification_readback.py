"""Independent complete-media/interval readback of one noncapital block."""

from copy import deepcopy
from dataclasses import asdict, replace
from fractions import Fraction as F

import numpy as np

from gate_io import read, require, sha
from native_readback_fork import native_root
from gate_streams import validate_case
from joint_gate import Block, RootRecord, digest, evaluate_block, root_id
from proper_kernel import Interval, parent_native_kernel
from proper_joint_data_v1.contract import array_key, array_sha


def require_population(case, block):
    counts = validate_case(case, require_fresh=True)
    for roots in (block.incumbent_roots, block.candidate_roots):
        require(len(roots) == 4 and all(record.shape == case["root_streams"][i]["shape"]
                for i, record in enumerate(roots)), "Complete callback substituted an issued root/shape")
    return counts


def target_order(rows, case):
    """Read original operation order; do not infer timing from receipt prose."""
    counts = validate_case(case, require_fresh=True)
    deliveries = {(arm, i): 0 for arm in ("incumbent", "candidate") for i in range(4)}
    cores = dict(deliveries)
    attempts = returns = 0
    for ordinal, row in enumerate(rows):
        operation, event, address = row["operation"], row["event"], row["address"]
        if operation in ("delivery", "shared") and event == "returned":
            require(len(address) >= 3 and address[0] == case["block_index"]
                    and (address[1], address[2]) in deliveries, "Unidentified real root operation")
            require(attempts == 0, "An actual generation completed after private target access")
            target = deliveries if operation == "delivery" else cores
            target[(address[1], address[2])] += 1
        if operation == "target_readback" and event == "attempt":
            require(attempts == 0 and returns == 0, "Unexpected prior target access")
            for arm, i in deliveries:
                expected = case["root_streams"][i]["counts"]
                require(deliveries[(arm, i)] == expected["leaf_callbacks"]
                        and cores[(arm, i)] == expected["core_callbacks"],
                        "Private targets were accessed before all eight complete roots")
            attempts += 1
            position = ordinal
        if operation == "target_readback" and event == "returned":
            require(attempts == 1 and returns == 0, "Unmatched target operation")
            returns += 1
    require(attempts == returns == 1 and sum(deliveries.values()) == counts["two_model_actual_outputs"],
            "Incomplete first target access or actual output population")
    return {"original_target_attempt_row": position, "original_operation_rows": len(rows),
            "all_eight_complete_roots_precede_targets": True,
            "root_deliveries": {f"{arm}/{i}": value for (arm, i), value in deliveries.items()},
            "root_core_calls": {f"{arm}/{i}": value for (arm, i), value in cores.items()}}


def block_summary(block):
    return {"bindings": asdict(block.bindings), "issued_case_sha256": block.issued_case_sha256,
            "public_sha256": block.public_sha256, "role": block.role,
            "roots": {arm: [{**{name: value for name, value in asdict(record).items()
                                 if name not in ("designated_first_output", "inverse_interval")},
                              "inverse_interval": record.inverse_interval.json(),
                              "designated_observation_sha256": array_sha(record.designated_first_output)}
                             for record in getattr(block, arm + "_roots")]
                      for arm in ("incumbent", "candidate")},
            "target_sha256": [array_sha(value) for value in block.targets],
            "target_weights": list(map(str, block.target_weights))}


def readback_block(directory, case, proposal, plan, table, expected_arithmetic):
    validate_case(case, require_fresh=True)
    require(read(directory / "ISSUED.json") == case, "The retained issue changed")
    with np.load(directory / "PUBLIC.npz", allow_pickle=False) as stored:
        public = {name: stored[name].copy() for name in stored.files}
    regenerated, provenance = table.public(case["mask"], case["public_seed"])
    require(array_key(public) == array_key(regenerated) and provenance == read(directory / "INPUT.json"),
            "Retained public input differs from the original renderer")
    selected = [directory / "candidate" / f"root-{i:02d}" / "child-00/child-00/child-00" for i in range(4)]
    deliveries = [{"particle": i, "status": read(path / "DELIVERY.json")["status"],
                   "path_sha256": sha(path / "DELIVERY.json"),
                   "observation_sha256": read(path / "DELIVERY.json")["observation_sha256"]}
                  for i, path in enumerate(selected)]
    targets, weights, sampled, receipt = table.full_targets(public, case["mask"], case["target_seeds"], deliveries)
    require(receipt == read(directory / "TARGETS.json") and len(sampled) == 2
            and min(weights) > 0 and sum(weights, F()) == 1, "Complete original conditional Q changed")
    actual = read(directory / "ACTUAL_BLOCK.json")
    totals = {"outputs": 0, "core": 0, "native_pairs": 0}
    records = {}
    for arm in ("incumbent", "candidate"):
        records[arm] = []
        for stream in case["root_streams"]:
            index = stream["index"]
            root = directory / arm / f"root-{index:02d}"
            interval, observed, counts = native_root(root, stream, targets, weights)
            require(sha(root / "ROOT.json") == actual["root_receipts"][arm][index], "Actual root receipt changed")
            for key, value in counts.items():
                totals[key] += value
            binding = proposal.bindings
            records[arm].append(RootRecord(root_id(case, arm, index), getattr(binding, arm + "_model_sha256"),
                array_sha(public), binding.target_law_sha256, binding.ndu_objective_sha256,
                binding.generation_contract_sha256, binding.rr_profile_sha256, stream["shape"], Interval(*interval),
                observed, (0, 0, 0), sha(root / "child-00/child-00/child-00/DELIVERY.json"), sha(root / "ROOT.json")))
    restored = Block(proposal.bindings, digest(case), array_sha(public), tuple(records["incumbent"]),
                     tuple(records["candidate"]), tuple(targets), tuple(weights))
    require_population(case, restored)
    _, _, arithmetic = evaluate_block(plan, proposal, case, restored, parent_native_kernel)
    require(arithmetic == expected_arithmetic, "Actual full-Q/QQ or complete RR intervals changed on readback")
    support = len(targets)
    require(arithmetic["risk_arithmetic"]["QQ_was_retained"] is True
            and arithmetic["risk_arithmetic"]["kernel_interval_calls"] == 6 + 4 * support + support * support,
            "The complete PP, PQ and QQ population differs")
    return restored, {"complete_actual_roots": 8, "totals": totals,
                      "full_target_support": support, "full_QQ_pairs_each_evaluation": support * support,
                      "full_PQ_pairs_each_evaluation": 4 * support, "full_PP_pairs_each_evaluation": 6,
                      "original_full_Q_target_reconstructions": 1, "new_neural_forwards": 0,
                      "actual_media_file_readbacks": 4 * totals["outputs"],
                      "full_native_RR_and_QQ_arithmetic_exactly_reproduced": True}


def negative_controls(case, block, plan, proposal, operation_rows):
    rows = []

    def rejects(name, call):
        try:
            call()
        except ValueError as error:
            rows.append({"case": name, "exception": type(error).__name__, "message": str(error),
                         "new_neural_forwards": 0, "new_OS_issues": 0, "alpha_reserved": False})
            return
        raise ValueError("Invalid negative control was accepted: " + name)

    for name in ("missing_core_seed", "extra_emission_seed", "wrong_shape_hash", "wrong_freshness_label"):
        altered = deepcopy(case)
        if name == "missing_core_seed":
            altered["root_streams"][0]["core_seeds"].pop(next(iter(altered["root_streams"][0]["core_seeds"])))
        elif name == "extra_emission_seed":
            altered["root_streams"][0]["emission_seeds"]["9.9.9"] = 0
        elif name == "wrong_shape_hash":
            altered["root_streams"][0]["shape_sha256"] = "0" * 64
        else:
            altered["draw_mode"] = "deterministic_component_control_not_scientific"
        rejects(name, lambda: validate_case(altered, case["freeze_sha256"], case["block_index"], require_fresh=True))
    wrong = replace(block, issued_case_sha256="0" * 64)
    rejects("wrong_issue_binding", lambda: evaluate_block(plan, proposal, case, wrong, parent_native_kernel))
    wrong_bindings = replace(block.bindings, generation_contract_sha256="0" * 64)
    wrong = replace(block, bindings=wrong_bindings)
    rejects("wrong_generation_source_binding", lambda: evaluate_block(plan, proposal, case, wrong, parent_native_kernel))
    roots = list(block.candidate_roots)
    geometry = deepcopy(roots[0].shape)
    geometry["address"] = [0]
    roots[0] = replace(roots[0], shape=geometry)
    wrong = replace(block, candidate_roots=tuple(roots))
    rejects("callback_replaced_shape", lambda: require_population(case, wrong))
    early = [{"operation": "target_readback", "event": "attempt", "address": [case["block_index"]]}]
    rejects("targets_before_roots", lambda: target_order(early + operation_rows, case))
    return rows
