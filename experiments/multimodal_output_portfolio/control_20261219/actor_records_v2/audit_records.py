"""Frozen saved-record actor audit; no Torch, generation, training, or scorer calls."""

import argparse
import ast
from fractions import Fraction as F
import itertools
import json
import math
from pathlib import Path
import platform
import re
import struct
import sys
import time
from types import SimpleNamespace

from archive_inputs import bind_accepted_model, canonical, digest, need, read_archive


ROOT = Path(__file__).resolve().parent
MENU = [0, 1, 2, 3, 4]
MODES = ("text", "image", "audio", "video")


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def rational(value):
    need(type(value) is list and len(value) == 2 and all(type(x) is str for x in value),
         "original rational pair")
    result = F(int(value[0]), int(value[1]))
    need(pair(result) == value, "canonical reduced rational pair")
    return result


def words(value, length):
    need(type(value) is str and re.fullmatch("[0-9a-f]{%d}" % (8 * length), value), "F32 original hex")
    result = struct.unpack("<%df" % length, bytes.fromhex(value))
    need(all(math.isfinite(x) for x in result), "finite original F32 values")
    return result


class SavedWords:
    def __init__(self, values):
        self.values = list(values)

    def detach(self):
        return self

    def tolist(self):
        return list(self.values)


def source_allocator(raw):
    module = ast.parse(raw.decode())
    functions = [node for node in module.body
                 if isinstance(node, ast.FunctionDef) and node.name == "integer_policy"]
    need(len(functions) == 1 and not functions[0].decorator_list, "one fixed pure allocator")
    isolated = ast.Module(body=functions, type_ignores=[])
    scope = {"F": F, "codec": SimpleNamespace(need=need), "pair": pair}
    exec(compile(isolated, "saved_fixed_integer_policy_only", "exec"), scope)
    return scope["integer_policy"]


def audit_node(node, index, tree, allocator):
    need(node["legal_actions"] == MENU and node["completed_modalities"] == [True] * 4,
         "current full five-action completion domain")
    need(node["remaining_refines"] == (2 if index == 0 else 1), "H2 actor depth")
    words(node["state_f32_hex"], 16)
    probability_words = words(node["policy_f32_hex"], 5)
    probabilities = [F.from_float(x) for x in probability_words]
    need(all(x > 0 for x in probabilities), "strict positive represented probabilities")
    ratio = max(probabilities) / min(probabilities)
    need(ratio < 21, "represented-word ratio qualifies strict actor bounds")
    total = sum(probabilities, F(0))
    normalized = [p / total for p in probabilities]
    quota = [11 * p for p in normalized]
    floor = [int(q) for q in quota]
    residual = [q - n for q, n in zip(quota, floor)]
    bonus_count = 11 - sum(floor)
    bonus = min(itertools.combinations(range(5), bonus_count),
                key=lambda subset: (-sum((residual[j] for j in subset), F(0)), subset))
    counts = [1 + floor[j] + int(j in bonus) for j in range(5)]
    expected = (counts, [pair(p) for p in normalized])
    need(allocator(SavedWords(probability_words), tuple(MENU)) == expected, "actual source allocator replay")
    need(all(type(k) is int for k in node["integer_counts"])
         and node["integer_counts"] == counts and node["normalized_represented_probabilities"] == expected[1],
         "saved counts and normalized probabilities match original words")
    need(all(type(k) is int and 1 <= k <= 10 for k in counts) and sum(counts) == 16
         and sorted(counts) != [1, 1, 1, 3, 10], "qualified count bounds and forbidden pattern")
    need(node["encoder_memory_f32_sha256"] == tree["encoder_memory"]["sha256"], "node memory identity")
    outside = [j for j in range(5) if j not in bonus]
    gap = min(residual[j] for j in bonus) - max(residual[j] for j in outside) if bonus and outside else None
    return {"node_index": index, "public_history_sha256": node["public_history_sha256"],
            "state_f32_hex": node["state_f32_hex"], "policy_f32_hex": node["policy_f32_hex"],
            "remaining_refines": node["remaining_refines"], "input_mask": [1, 1, 1, 1],
            "counts": counts, "represented_ratio": pair(ratio),
            "normalized_probabilities": expected[1], "quota_floors": floor,
            "bonus_indices": list(bonus), "selected_unselected_remainder_gap": pair(gap) if gap is not None else None,
            "minimum_floor_lower_margin": pair(min(residual)),
            "minimum_floor_upper_margin": pair(1 - max(residual)),
            "parameter_distance_certificate": None, "model_forward_replayed": False}


def canonical_leaves(counts):
    root = counts[0]
    yield ["STOP"], 0, 64 * root[4], [0, 1, 2, 3], 0
    for action in range(4):
        for si, sign in enumerate((-1, 1)):
            branch = 2 * action + si
            second = counts[1 + branch]
            first_payload = 4 + 9 * branch
            current = [0, 1, 2, 3]
            current[action] = first_payload
            support = si + 1 if action == 0 else 0
            yield [action, sign, "STOP"], 1, 2 * root[action] * second[4], current, support
            for next_action in range(4):
                for ti, next_sign in enumerate((-1, 1)):
                    final = list(current)
                    final[next_action] = first_payload + 1 + 2 * next_action + ti
                    final_support = ti + 1 if next_action == 0 else support
                    yield [action, sign, next_action, next_sign], 2, root[action] * second[next_action], final, final_support


def audit_tree(tree, row, pack, allocator, exports):
    need(tree["schema"] == "neural-media-complete-tree-payload-v1"
         and tree["source_record_schema"] == "neural-media-actual-tree-text-initial-memory-v1"
         and tree["payloads_fully_saved"] is True
         and tree["decoder_route"] == "text-initial-memory-v1"
         and tree["video_id"] == row["video_id"] and tree["targets_sha256"] == row["targets_sha256"],
         "fixed selected context and route")
    need(tree["requested_modalities"] == [True] * 4 and tree["root_legal_actions"] == MENU
         and tree["all_canonical_paths_constructed"] is True and tree["integer_total"] == 1024,
         "full H2 domain")
    nodes, payloads, leaves = tree["policy_nodes"], tree["payloads"], tree["leaves"]
    need(len(nodes) == 9 and len(payloads) == 76 and len(leaves) == 73
         and len(tree["first_branches"]) == 8, "complete actual tree dimensions")
    memory = tree["encoder_memory"]
    words(memory["f32_hex"], 16)
    need(digest(bytes.fromhex(memory["f32_hex"])) == memory["sha256"]
         and memory["policy_reads_memory_as_extra_feature"] is False, "persistent memory bytes")
    node_rows = [audit_node(node, i, tree, allocator) for i, node in enumerate(nodes)]
    need(nodes[0]["public_history_sha256"] == tree["initial_public_sha256"]
         and nodes[0]["state_f32_hex"] == memory["f32_hex"], "root public and persistent-state identity")
    for index, branch in enumerate(tree["first_branches"]):
        need(branch["first_action"] == index // 2 and branch["legal_actions"] == MENU
             and branch["public_key"] == nodes[index + 1]["public_history_sha256"], "branch/node identity")
    storage = tree["payload_storage"]
    need(storage["schema"] == "concatenated-codec-bytes.v1", "complete original payload envelope")
    bundle = pack[storage["bundle"]["name"]]
    need(len(bundle) == storage["bundle"]["bytes"] and digest(bundle) == storage["bundle"]["sha256"]
         and storage["count"] == 76 and storage["deduplicated"] is False, "actual payload bundle identity")
    offset, qualities = 0, []
    for index, payload in enumerate(payloads):
        need(storage["offsets"][index] == offset and payload["bytes"] > 0, "payload occurrence offset")
        raw = bundle[offset:offset + payload["bytes"]]
        need(len(raw) == payload["bytes"] and digest(raw) == payload["sha256"], "serialized occurrence identity")
        offset += len(raw)
        quality = rational(payload["quality"])
        need(0 <= quality <= 1 and payload["mode"] in MODES, "stored component quality range")
        qualities.append(quality)
        node_index = 0 if index < 4 or (index - 4) % 9 == 0 else 1 + (index - 4) // 9
        public_state = nodes[node_index]["state_f32_hex"]
        argument = memory["f32_hex"] if payload["mode"] == "text" else public_state
        need(payload["emission_public_state_f32_hex"] == public_state
             and payload["model_head_argument_state_f32_hex"] == argument, "saved head/actor state alignment")
        if payload["mode"] == "text":
            need(payload["text_uses_encoder_memory"] is True
                 and payload["model_head_argument_state_f32_hex"] == memory["f32_hex"], "actual memory text route")
    need(offset == len(bundle) and len(storage["offsets"]) == 76, "complete payload slicing")
    counts = [node["counts"] for node in node_rows]
    support, retained_mass, component = [0, 0, 0], [0] * 76, [F(0)] * 4
    mass, expected_fee, expected_reward = 0, F(0), F(0)
    text_references = (0, 4, 13)
    for leaf, expected in zip(leaves, canonical_leaves(counts), strict=True):
        path, depth, count, ids, text_support = expected
        need(leaf["path"] == path and type(leaf["depth"]) is int and leaf["depth"] == depth
             and type(leaf["count"]) is int and leaf["count"] == count
             and leaf["payload_ids"] == ids and count > 0, "complete leaf law replay")
        fee = F((10, 15, 19)[depth], 64)
        q = [qualities[i] for i in ids]
        joint = sum(q, F(0)) / 8 + min(q) / 2
        complete = all(payloads[i]["structural_complete"] for i in ids)
        reward = joint - fee if complete else F(-1)
        need(rational(leaf["fee"]) == fee and rational(leaf["quality"]) == joint
             and rational(leaf["reward"]) == reward and leaf["structural_complete"] == complete
             and leaf["reward_q32_raw"] == round(reward * (1 << 32)), "stored reward/fee/rounding identity")
        reference = payloads[text_references[text_support]]
        actual_text = payloads[ids[0]]
        need(actual_text["sha256"] == reference["sha256"]
             and actual_text["head_f32_sha256"] == reference["head_f32_sha256"]
             and q[0] == qualities[text_references[text_support]], "three actual text supports")
        support[text_support] += count
        mass += count
        expected_fee += count * fee / 1024
        expected_reward += count * reward / 1024
        for mode, identifier in enumerate(ids):
            need(payloads[identifier]["mode"] == MODES[mode], "payload modality position")
            retained_mass[identifier] += count
            component[mode] += count * q[mode] / 1024
    root = counts[0]
    x = [[counts[1 + 2 * a + s][0] for s in range(2)] for a in range(4)]
    a0 = 64 * root[4] + sum(2 * root[a] * (16 - x[a][s]) for a in range(1, 4) for s in range(2))
    last = sum(root[a] * x[a][s] for a in range(4) for s in range(2))
    grouped = [a0] + [2 * root[0] * (16 - x[0][s]) + last for s in range(2)]
    need(mass == sum(support) == 1024 and support == grouped
         and support[0] >= 184 and min(support[1:]) >= 33, "qualified text support theorem")
    first_ids = {4 + 9 * branch for branch in range(8)}
    need(min(retained_mass[:4]) >= 184 and min(retained_mass[i] for i in first_ids) >= 12
         and min(retained_mass[i] for i in range(4, 76) if i not in first_ids) >= 1,
         "qualified occurrence-retention theorem")
    need(expected_fee >= F(199, 1024) and expected_reward <= F(825, 1024), "qualified fee and CE ceiling")
    for node in node_rows:
        exports.append({"cohort": row["cohort"], "video_id": row["video_id"], "tree": row["name"],
                        "tree_sha256": row["sha256"], **node})
    return {"cohort": row["cohort"], "video_id": row["video_id"], "tree": row["name"],
            "policy_nodes": 9, "canonical_leaves": 73, "payload_occurrences": 76,
            "text_support_counts": support, "expected_fee": pair(expected_fee),
            "expected_reward": pair(expected_reward), "stored_component_means": [pair(q) for q in component],
            "ce_not_recomputed": True, "eta1_ce_upper_bound": ["825", "1024"]}


def alias_checks(exports):
    aliases = {}
    for node in exports:
        key = (node["state_f32_hex"], node["remaining_refines"], tuple(node["input_mask"]))
        value = (node["policy_f32_hex"], tuple(node["counts"]))
        previous = aliases.setdefault(key, [value, 0])
        need(previous[0] == value, "same saved actor input must have the same saved output")
        previous[1] += 1
    return {"distinct_saved_actor_inputs": len(aliases),
            "repeated_input_groups": sum(v[1] > 1 for v in aliases.values()),
            "global_shared_parameter_feasibility_solved": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "inputs")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    need(re.fullmatch("[0-9a-f]{40}", args.frozen_commit), "declared frozen commit format")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    exports, report = [], {"schema": "hepta-current-actor-record-audit.v2",
                          "declared_frozen_commit": args.frozen_commit,
                          "frozen_commit_locally_verified": False,
                          "model_forward_calls": 0, "training_steps": 0, "target_scorer_calls": 0,
                          "python": platform.python_version(), "platform": platform.platform()}
    contract = None

    def tick():
        budget = contract["execution"]["cooperative_wall_seconds"] if contract else 60
        need(time.monotonic() - started <= budget, "fixed cooperative wall budget exhausted")

    try:
        files = ("archive_inputs.py", "audit_records.py", "CONTRACT.json", "PROTOCOL_ZH.md", "SOURCE_REVIEW_ZH.md")
        report["executed_file_sha256"] = {name: digest((ROOT / name).read_bytes()) for name in files}
        contract = json.loads((ROOT / "CONTRACT.json").read_bytes())
        packs = {item["name"]: read_archive(args.input_dir, item, contract["execution"], tick)
                 for item in contract["archives"]}
        source, identity = bind_accepted_model(packs, contract)
        report["accepted_functional_model"] = identity
        allocator = source_allocator(source)
        report["trees"] = []
        for row in contract["selected_trees"]:
            raw = packs[row["archive"]][row["name"]]
            need(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "selected tree byte pin")
            report["trees"].append(audit_tree(json.loads(raw), row, packs[row["archive"]], allocator, exports))
            tick()
        need(len(report["trees"]) == 16 and len(exports) == 144, "all fixed current records processed")
        report["saved_input_aliases"] = alias_checks(exports)
        report["qualified_represented_ratio_max"] = pair(max(rational(n["represented_ratio"]) for n in exports))
        report["qualified_count_max"] = max(max(n["counts"]) for n in exports)
        report["zero_bonus_boundary_gap_nodes"] = sum(n["selected_unselected_remainder_gap"] == ["0", "1"] for n in exports)
        tick()
        report["status"] = "PASS"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    report["current_node_rows_exported"] = len(exports)
    if contract:
        for node in exports:
            node["checkpoint_sha256"] = contract["accepted_checkpoint_sha256"]
            node["functional_sha256"] = contract["accepted_functional_sha256"]
    records = b"".join(canonical(node) for node in exports)
    (args.output_dir / "CURRENT_NODES_V2.jsonl").write_bytes(records)
    report["node_records_sha256"] = digest(records)
    report["wall_seconds"] = time.monotonic() - started
    report["cpu_seconds"] = time.process_time() - cpu_started
    (args.output_dir / "RESULT_V2.json").write_bytes(canonical(report))
    print(json.dumps({"status": report["status"], "output_dir": str(args.output_dir),
                      "current_node_rows_exported": len(exports), "wall_seconds": report["wall_seconds"]}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
