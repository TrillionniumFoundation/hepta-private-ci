"""Recompute every issued native interval and both capital paths, without NN."""

from fractions import Fraction as F
import gzip
import json

import numpy as np

from gate_io import read, require, sha
from gate_streams import validate_case
from joint_gate import (Block, CAP_BIAS, Capital, DIFFERENCE_WIDTH, PROFILE, RootRecord,
                        decision_receipt, digest, evaluate_block, root_id)
from proper_kernel import Interval, parent_native_kernel
from proper_joint_data_v1.contract import array_key, array_sha
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from proper_joint_data_v1.kernel_intervals import pair_record


def outward(lo, hi, lower, upper):
    scale = 1 << 64
    left = (lo.numerator * scale) // lo.denominator
    right = -((-hi.numerator * scale) // hi.denominator)
    return max(F(left, scale), lower), min(F(right, scale), upper)


def native_root(directory, stream, targets, weights):
    shape = stream["shape"]
    tree, receipt = read(directory / "TREE.json"), read(directory / "ROOT.json")
    require(sha(directory / "TREE.json") == receipt["tree_sha256"]
            and digest(shape) == receipt["shape_sha256"], "A full original root or shape changed")
    upper, _, _, lower, _ = PROFILE.constants()
    observations, deliveries, counters = {}, [], {"outputs": 0, "core": 0, "native_pairs": 0}

    def visit(node, geometry, here):
        depth = geometry["depth"]
        address = tuple(geometry["address"])
        key = ".".join(map(str, address))
        require(node["depth"] == depth and tuple(node["address"]) == address, "Original root lost an address")
        if depth:
            edge = read(here / "EDGE.json")
            require(tuple(edge["address"]) == address and edge["seed"] == stream["core_seeds"][key]
                    and sha(here / "CORE.pt") == edge["raw_packet_sha256"],
                    "An original complete core packet changed")
            counters["core"] += 1
        if depth == PROFILE.horizon:
            require(node["status"] == "delivered", "An unfinished path entered the native gate")
            observed, media = read_observation(here / "media")
            delivered, valued = read(here / "DELIVERY.json"), read(here / "VALUE.json")
            require(array_sha(observed) == delivered["observation_sha256"] and media == delivered["media_sha256"]
                    == node["complete_media_sha256"] and delivered["emission_seed"] == stream["emission_seeds"][key],
                    "A complete actually decoded native output or its issued emission seed changed")
            with gzip.open(here / "TARGET_KERNELS.json.gz", "rt") as kernel_stream:
                pairs = json.load(kernel_stream)
            require(len(pairs) == len(targets) == valued["target_pairs"]
                    and sha(here / "TARGET_KERNELS.json.gz") == valued["kernel_records_sha256"],
                    "A terminal omitted a full-Q atom")
            lo, hi = F(), F()
            for i, (target, weight) in enumerate(zip(targets, weights, strict=True)):
                record = pair_record(observed, target)
                require(pairs[i] == {"target_index": i, "weight": str(weight), "joint_kernel": record},
                        "The retained kernel differs from actual native-media recomputation")
                left = F(*map(int, record["lower"]))
                right = F(*map(int, record["upper"]))
                lo += weight / (1 + right)
                hi += weight / (1 + left)
                counters["native_pairs"] += 1
            interval = outward(lo, hi, F(1, 2), F(1))
            require(tuple(map(F, valued["inverse_interval"])) == tuple(map(F, node["inverse_interval"])) == interval,
                    "An original native terminal inverse interval changed")
            observations[address] = observed
            deliveries.append({"address": list(address), "receipt_sha256": sha(here / "DELIVERY.json"),
                               "value_sha256": sha(here / "VALUE.json"), "observation_sha256": array_sha(observed)})
            counters["outputs"] += 1
        else:
            require(node["status"] == "complete_prefix" and len(node["children"]) == len(geometry["children"]),
                    "An original root lost a complete child")
            children = [visit(child, child_shape, here / f"child-{index:02d}")
                        for index, (child, child_shape) in enumerate(zip(node["children"], geometry["children"], strict=True))]
            endpoints = []
            for side in (0, 1):
                product = F(1)
                for pair in children:
                    product *= 1 - pair[side] / upper[depth + 1]
                endpoints.append(upper[depth] * (1 - product))
            interval = outward(*endpoints, lower[depth], upper[depth])
        require(tuple(map(F, node["rr_inverse_interval"])) == interval, "Original monotone RR interval differs")
        return interval

    interval = visit(tree, shape, directory)
    require(receipt["complete_deliveries"] == deliveries and tuple(map(F, receipt["inverse_interval"])) == interval,
            "Complete actual deliveries or original root interval differ")
    require(counters["outputs"] == stream["counts"]["leaf_callbacks"]
            and counters["core"] == stream["counts"]["core_callbacks"], "Original complete shape counts changed")
    return interval, observations[(0, 0, 0)], counters


def analyze(directory, plan, proposal, table):
    freeze, decision = read(directory / "FREEZE.json"), read(directory / "DECISION.json")
    require(freeze["proposal"] == {"candidate_index": proposal.candidate_index,
            "bindings": proposal.bindings.__dict__, "proposer_history_sha256": proposal.proposer_history_sha256}
            and freeze["plan"] == plan.json(), "The complete gate freeze changed")
    freeze_sha, alpha = digest(freeze), plan.alpha(proposal.candidate_index)
    require(freeze["alpha_candidate_ndu_risk"] == list(map(str, alpha)), "Original alpha allocation changed")
    ndu = Capital(DIFFERENCE_WIDTH + CAP_BIAS + plan.minimum_ndu_improvement, plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    risk = Capital(1 + plan.uniform_QQ_upper - plan.risk_cap, plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    ndu_crossed = risk_crossed = False
    complete, totals = [], {"outputs": 0, "core": 0, "native_pairs": 0}
    count = decision["completed_input_blocks"]
    require(1 <= count <= plan.maximum_blocks and not (directory / "FAILURE.json").exists()
            and {p.name for p in directory.glob("block-*")} == {f"block-{i:07d}" for i in range(1, count + 1)},
            "Original complete statistical prefix differs")
    for index in range(1, count + 1):
        here = directory / f"block-{index:07d}"
        case = read(here / "ISSUED.json")
        validate_case(case, freeze_sha, index, require_fresh=True)
        with np.load(here / "PUBLIC.npz", allow_pickle=False) as payload:
            public = {name: payload[name].copy() for name in payload.files}
        expected, provenance = table.public(case["mask"], case["public_seed"])
        require(array_key(public) == array_key(expected) and provenance == read(here / "INPUT.json"),
                "Original complete public data differ from the frozen seed pushforward")
        selected_paths = [here / "candidate" / f"root-{i:02d}" / "child-00/child-00/child-00" for i in range(4)]
        deliveries = [{"particle": i, "status": read(path / "DELIVERY.json")["status"],
                       "path_sha256": sha(path / "DELIVERY.json"),
                       "observation_sha256": read(path / "DELIVERY.json")["observation_sha256"]}
                      for i, path in enumerate(selected_paths)]
        targets, weights, sampled, receipt = table.full_targets(public, case["mask"], case["target_seeds"], deliveries)
        require(receipt == read(here / "TARGETS.json") and len(sampled) == 2, "Original complete fixed Q differs")
        records = {}
        actual = read(here / "ACTUAL_BLOCK.json")
        require(actual["issued_case_sha256"] == digest(case) and actual["public_sha256"] == array_sha(public)
                and actual["target_receipt_sha256"] == sha(here / "TARGETS.json"), "Original block context changed")
        for arm in ("incumbent", "candidate"):
            records[arm] = []
            for stream in case["root_streams"]:
                i = stream["index"]
                root = here / arm / f"root-{i:02d}"
                interval, observed, counts = native_root(root, stream, targets, weights)
                require(sha(root / "ROOT.json") == actual["root_receipts"][arm][i], "Original root receipt changed")
                for key, value in counts.items():
                    totals[key] += value
                binding = proposal.bindings
                records[arm].append(RootRecord(root_id(case, arm, i), getattr(binding, arm + "_model_sha256"),
                    array_sha(public), binding.target_law_sha256, binding.ndu_objective_sha256,
                    binding.generation_contract_sha256, binding.rr_profile_sha256, stream["shape"], Interval(*interval),
                    observed, (0, 0, 0), sha(root / "child-00/child-00/child-00/DELIVERY.json"), sha(root / "ROOT.json")))
        block = Block(proposal.bindings, digest(case), array_sha(public), tuple(records["incumbent"]),
                      tuple(records["candidate"]), tuple(targets), tuple(weights))
        difference, bound, arithmetic = evaluate_block(plan, proposal, case, block, parent_native_kernel)
        if not ndu_crossed:
            ndu.advance(difference.upper + CAP_BIAS + plan.minimum_ndu_improvement)
            ndu_crossed = ndu.crossed(alpha[1])
        if not risk_crossed:
            risk.advance(bound.upper - plan.risk_cap)
            risk_crossed = risk.crossed(alpha[2])
        retained = read(here / "OBSERVATION.json")
        require(retained["issued_case_sha256"] == digest(case) and retained["issued_file_sha256"] == sha(here / "ISSUED.json")
                and retained["arithmetic"] == arithmetic and retained["ndu_capital"] == ndu.json()
                and retained["risk_capital"] == risk.json() and retained["ndu_crossed"] == ndu_crossed
                and retained["risk_crossed"] == risk_crossed, "A complete native capital observation differs")
        stopped = (ndu_crossed and risk_crossed) or (not ndu_crossed and not any(ndu.values)) or (not risk_crossed and not any(risk.values))
        require(index == count or not stopped, "The gate continued after its frozen stopping rule")
        complete.append({"index": index, "actual_block_sha256": sha(here / "ACTUAL_BLOCK.json"),
                         "observation_sha256": sha(here / "OBSERVATION.json")})
    status = "admitted_both_conditions" if ndu_crossed and risk_crossed else (
        "retained_irrecoverable_zero_capital" if (not ndu_crossed and not any(ndu.values))
        or (not risk_crossed and not any(risk.values)) else "retained_budget_exhausted")
    require(status != "retained_budget_exhausted" or count == plan.maximum_blocks, "Original gate stopped outside its rule")
    expected = decision_receipt(proposal, status, count, ndu, risk, alpha, freeze_sha)
    require(all(decision[key] == value for key, value in expected.items()), "Final two-condition decision differs")
    return {"status": "complete_original_native_intervals_and_both_capital_paths_recomputed", "blocks": complete,
            "totals": totals, "complete_input_blocks": count, "decision_sha256": sha(directory / "DECISION.json"),
            "actual_native_media_readbacks": 4 * totals["outputs"], "new_forward_paths": 0, "new_autograd_calls": 0,
            "new_optimizer_updates": 0, "outward_leaf_and_RR_values_independently_recomputed": True,
            "original_certified_kernel_and_capital_algebra_reused": True,
            "not_a_numeric_forward_totality_or_OS_independence_proof": True}
