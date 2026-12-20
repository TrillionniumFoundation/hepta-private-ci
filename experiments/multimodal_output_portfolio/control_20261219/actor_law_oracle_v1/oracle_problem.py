"""Bind the published mapping to training records and exact actor-input aliases."""
import hashlib
import json
import math
import struct
from fractions import Fraction as F

from oracle_math import need, pair, primal_check, row


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw, expected):
    need(len(raw) == expected["bytes"] and digest(raw) == expected["sha256"], "input byte identity")
    return raw


def history_key(pieces):
    return b"".join(len(piece).to_bytes(8, "big") + piece for piece in pieces)


def assemble(mapping, assets):
    equalities = [row(r) for r in mapping["equalities"]]
    inequalities = [row(r) for r in mapping["greater_equal_inequalities"]]
    need((len(mapping["variables"]), len(equalities), len(inequalities), len(mapping["leaves"]))
         == (360, 112, 392, 584), "published dimensions")
    need(mapping["Q"] == 2**32 and mapping["center_q32_raw"] == 2662452046
         and mapping["global_context_probability"] == ["1", "8"], "same pooled objective")
    baseline = [pair(v) for v in mapping["baseline_occupancy"]]
    flows, quality_terms, objective_terms = {}, {}, [[] for _ in range(360)]
    for c in range(8):
        for h in range(9):
            terms = {45 * c + 5 * h + a: F(1) for a in range(5)}
            if h:
                terms[45 * c + (h - 1) // 2] = F(-1, 2)
            matches = [i for i, r in enumerate(equalities) if r["kind"] == "flow"
                       and r["terms"] == terms and r["rhs"] == int(h == 0)]
            need(len(matches) == 1, "repair row support and sign")
            flows[c, h] = matches[0]
        for m in range(4):
            quality_terms[c, m] = {}
    public, inputs, reaches, saved_counts, atoms = [], [], [], [], []
    for c in range(8):
        tree = json.loads(assets[f"train/current/tree_{c:02d}.json"])
        bundle = assets[f"train/current/tree_{c:02d}.payloads.bin"]
        need(len(tree["policy_nodes"]) == 9 and len(tree["leaves"]) == 73
             and tree["integer_total"] == 1024, "saved finite tree")
        identity(bundle, tree["payload_storage"]["bundle"])
        payloads = []
        for offset, saved in zip(tree["payload_storage"]["offsets"], tree["payloads"]):
            payloads.append(identity(bundle[offset:offset + saved["bytes"]], saved))
        need(len(payloads) == 76, "complete payload identities")
        memory = bytes.fromhex(tree["encoder_memory"]["f32_hex"])
        mask = struct.pack("<4f", 1, 1, 1, 1)
        root_parts = (memory, mask)
        root_counts = tree["policy_nodes"][0]["integer_counts"]
        for h, node in enumerate(tree["policy_nodes"]):
            state = bytes.fromhex(node["state_f32_hex"])
            remaining = 2 if h == 0 else 1
            need(len(state) == 64 and all(math.isfinite(v) for v in struct.unpack("<16f", state)),
                 "actual finite state words")
            need(node["remaining_refines"] == remaining and node["completed_modalities"] == [True] * 4
                 and node["legal_actions"] == list(range(5)), "actual actor feature layout")
            if h == 0:
                need(state == memory, "root state equals fixed encoder memory")
            pieces = root_parts if h == 0 else (*root_parts, bytes([(h - 1) // 2]), payloads[4 + 9 * (h - 1)])
            public.append(history_key(pieces))
            need(digest(public[-1]) == node["public_history_sha256"], "full lawful history identity")
            inputs.append(state + struct.pack("<2f", remaining / 2, (2 - remaining) / 2) + mask)
            reach = F(1) if h == 0 else F(root_counts[(h - 1) // 2], 32)
            reaches.append(reach)
            saved_counts.append(node["integer_counts"])
            need(all(baseline[45 * c + 5 * h + a] == reach * F(k, 16)
                     for a, k in enumerate(node["integer_counts"])), "baseline conditional law")
        for local, leaf in enumerate(tree["leaves"]):
            index = 73 * c + local
            saved = mapping["leaves"][index]
            h = 0 if local == 0 else 1 + (local - 1) // 9
            tail = 0 if local == 0 else (local - 1) % 9
            action, chance = (4, F(1)) if tail == 0 else ((tail - 1) // 2, F(1, 2))
            column = 45 * c + 5 * h + action
            qualities = [pair(tree["payloads"][j]["quality"]) for j in leaf["payload_ids"]]
            need(saved["index"] == index and saved["context"] == c and saved["leaf"] == local
                 and saved["path"] == leaf["path"] and saved["variable"] == column
                 and pair(saved["chance"]) == chance and [pair(v) for v in saved["quality"]] == qualities
                 and saved["reward_q32_raw"] == leaf["reward_q32_raw"]
                 and saved["shifted_exponent_numerator_q32"] == leaf["reward_q32_raw"] - mapping["center_q32_raw"],
                 "published leaf mapping equals saved training records")
            need(leaf["count"] == 1024 * chance * baseline[column], "actual baseline leaf count")
            atoms.append({"count": leaf["count"], "reward_q32_raw": leaf["reward_q32_raw"],
                          "continuation_f64_bits": "0000000000000000"})
            coefficient = chance / 8
            objective_terms[column].append([index, str(coefficient.numerator), str(coefficient.denominator)])
            for m, quality in enumerate(qualities):
                terms = quality_terms[c, m]
                terms[column] = terms.get(column, F(0)) + chance * quality
    need(objective_terms == mapping["objective_terms_by_variable"], "pooled exponential coefficient identities")
    need(json.loads(assets["train/current/interval_input.json"]) ==
         {"eta_f64_bits": "3ff0000000000000", "atoms": atoms}, "same original strict CE input")
    floors = json.loads(assets["train/floors.json"])["rows"]
    for r in inequalities:
        if r["kind"] == "quality":
            c, m = r["context"], r["modality"]
            need(r["terms"] == quality_terms[c, m]
                 and r["rhs"] == pair(floors[c]["policy_law_quality_floor"][m]), "unchanged original32floor")
    hgroups, xgroups = {}, {}
    for node, (history, features) in enumerate(zip(public, inputs)):
        hgroups.setdefault(history, []).append(node)
        xgroups.setdefault(features, []).append(node)
    need((len(hgroups), len(xgroups)) == (64, 40), "known saved history/input group counts")
    expected_aliases = set()
    for members in hgroups.values():
        need(len({inputs[n] for n in members}) == 1 and len({reaches[n] for n in members}) == 1,
             "lawful history has one actor input and this mapping's equal reach")
        for node in members[1:]:
            expected_aliases.update(tuple(sorted((5 * members[0] + a, 5 * node + a))) for a in range(5))
    actual_aliases = set()
    for r in equalities:
        if r["kind"] == "alias":
            need(sorted(r["terms"].values()) == [-1, 1] and r["rhs"] == 0, "published alias signs")
            actual_aliases.add(tuple(sorted(r["terms"])))
    need(expected_aliases == actual_aliases and len(actual_aliases) == 40, "complete original history aliases")
    fixed = equalities + [{"kind": "fixed_root", "terms": {45 * c + a: F(1)},
                           "rhs": baseline[45 * c + a]} for c in range(8) for a in range(5)]
    aliased, group_report = list(fixed), []
    for features, members in xgroups.items():
        need(len({tuple(saved_counts[n]) for n in members}) == 1, "same actual input has same baseline law")
        representatives = list(dict.fromkeys(public[n] for n in members))
        anchor = members[0]
        for history in representatives[1:]:
            node = next(n for n in members if public[n] == history)
            for a in range(5):
                aliased.append({"kind": "actor_input", "rhs": F(0), "terms": {
                    5 * anchor + a: reaches[node], 5 * node + a: -reaches[anchor]}})
        group_report.append({"features_f32le_hex": features.hex(), "nodes": members,
                             "public_histories": [digest(public[n]) for n in members],
                             "fixed_reaches": [reaches[n] for n in members],
                             "distinct_public_histories": len(representatives)})
    variants = {"free_root_public_history": equalities, "fixed_root_public_history": fixed,
                "fixed_root_actor_input": aliased}
    for rows in variants.values():
        primal_check(rows, inequalities, baseline)
    return variants, inequalities, flows, baseline, group_report
