"""Bounded structural fixtures, separate from the one real frozen-generator tree."""
import copy
import struct
from fractions import Fraction as F


def fixture(api, equal=False, incomplete=False):
    requested, raw_mask = (True, False, False, False), struct.pack("<4f", 1, 0, 0, 0)
    root = (b"\0"*64, struct.pack("<4f", 1, 1, 1, 1), raw_mask)
    payloads, nodes, leaves, branches = [], [], [], []
    count = [16, 0, 0, 0, 0] if incomplete else [8, 0, 0, 0, 8]

    def emit(mode, sign=0):
        raw = ((b"x" if equal or sign != 1 else b"y") if mode == 0
               else bytes(api.PAYLOAD_BYTES[mode]))
        payloads.append({"mode": mode, "raw": raw, "decoded": (not incomplete if mode == 0 else True, (), "fixture"),
                         "complete": not incomplete if mode == 0 else True,
                         "feedback": [0.0]*15+[1.0], "sha256": api.sha(raw),
                         "head_sha256": "0"*64, "quality": F(0)})
        return len(payloads)-1

    def node(key, remaining, current):
        complete = [payloads[i]["complete"] for i in current]
        legal = list(api.menu(requested, complete))
        nodes.append({"public_history_sha256": api.digest_key(key),
                      "state_f32_hex": root[0].hex(), "policy_f32_hex": struct.pack("<5f", *([0.2]*5)).hex(),
                      "integer_counts": list(count), "remaining_refines": remaining,
                      "legal_actions": legal, "completed_modalities": complete})
        return legal

    def leaf(ids, depth, path, mass):
        complete = payloads[ids[0]]["complete"]
        fee = F(8+5*depth+1+(depth < 2), 64)
        reward = -fee if complete else F(-1)
        leaves.append({"payload_ids": list(ids), "count": mass, "depth": depth, "path": path,
                       "structural_complete": complete,
                       "terminal_status": "complete" if complete else
                                          ("horizon_failure" if depth == 2 else "illegal_stop"),
                       "quality": F(0), "fee": fee, "reward": reward,
                       "reward_q32_raw": round(reward*(1 << 32))})
        return len(leaves)-1

    initial = [emit(m) for m in range(4)]
    root_legal = tuple(node(root, 2, initial))
    leaf(initial, 0, ["STOP"], 64*count[4])
    for a in range(4):
        for s in (-1, 1):
            first = emit(a, s)
            current = list(initial)
            current[a] = first
            key = root + (a, payloads[first]["raw"])
            legal = node(key, 1, current)
            stop = leaf(current, 1, [a, s, "STOP"], 2*count[a]*count[4])
            refinement = []
            for b in range(4):
                indices = []
                for t in (-1, 1):
                    last = emit(b, t)
                    ids = list(current)
                    ids[b] = last
                    indices.append(leaf(ids, 2, [a, s, b, t], count[a]*count[b]))
                refinement.append(indices)
            branches.append({"first_action": a, "public_key": key, "legal_actions": legal,
                             "stop_leaf": stop, "refine_leaves": refinement})
    return {"root_key": root, "root_legal_actions": root_legal,
            "requested_modalities": requested, "payloads": payloads, "nodes": nodes,
            "leaves": leaves, "branches": branches,
            "input_available_modalities": (True, True, True, True),
            "public_root_layout": "h0-input-available-requested-v2"}


def run(api, floor, budget):
    binding = {name: "0"*64 for name in (
        "query_sha256", "generator_sha256", "objective_sha256", "history_contract_sha256")}
    binding["kind"] = "fixed_generator_trace"
    results = []

    def accepted(name, tree, groups, nodes, failures):
        raw, witness = api.export_live(tree, binding, (F(0),)*4)
        data, _, _, compiled, public, _ = floor.compile_input(raw, budget)
        assert len(public) == groups and len(data["nodes"]) == nodes
        assert sum(x.get("failure", False) for x in compiled.values()) == failures
        assert len(witness["canonical_leaves"]) == 73 and len(witness["payloads"]) == 76
        results.append({"name": name, "passed": True})

    def rejected(name, tree, message):
        try:
            api.export_live(tree, binding, (F(0),)*4)
        except ValueError as exc:
            assert message in str(exc)
            results.append({"name": name, "passed": True})
        else:
            raise AssertionError("expected rejection: "+name)

    base = fixture(api)
    accepted("different complete bytes remain distinct despite equal compressed feedback", base, 3, 10, 0)
    accepted("identical observed bytes share actor policy but keep both chance outcomes",
             fixture(api, equal=True), 2, 10, 0)
    accepted("incomplete STOP is excluded, all four positive horizon failures retained",
             fixture(api, incomplete=True), 3, 7, 4)
    bad = copy.deepcopy(base)
    del bad["payloads"][0]["raw"]
    rejected("hash-only payload cannot replace original bytes", bad, "full live payload")
    bad = copy.deepcopy(base)
    bad["payloads"][4]["raw"] = b"z"
    rejected("changed byte under old identity", bad, "payload full-byte identity")
    bad = fixture(api, equal=True)
    bad["nodes"][2]["integer_counts"] = [7, 0, 0, 0, 9]
    rejected("equal full history cannot carry different actor counts", bad, "same full history")
    bad = copy.deepcopy(base)
    bad["leaves"].pop()
    rejected("omitted canonical branch is not normalized away", bad, "complete canonical sizes")
    bad = copy.deepcopy(base)
    bad["leaves"][0]["reward_q32_raw"] += 1
    rejected("terminal numerical reward cannot drift", bad, "canonical leaf/reward")
    bad = copy.deepcopy(base)
    bad["root_key"] = (bad["root_key"][0], bad["root_key"][2])
    rejected("legacy coupled root cannot omit input-availability words", bad, "initial key components")
    bad = copy.deepcopy(base)
    bad["input_available_modalities"] = (True, False, False, False)
    rejected("availability bools cannot replace different raw mask words", bad, "initial mask words")
    return {"schema": "hepta.live-public-floor-fixtures.v2", "fixture_kind": "structural_only",
            "passed": True, "cases": results, "real_generator_or_quality_evidence": False}
