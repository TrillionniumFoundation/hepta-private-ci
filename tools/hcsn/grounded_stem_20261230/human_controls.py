"""Aggregate-only comparison against the first human control in frozen MiniWoB++ data.

Run with the local release directory as the argument. No network, browser,
per-record output, metadata identifiers or training. All four cohorts are pinned.
"""
import argparse
from collections import Counter
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MODEL = HERE if (HERE/"policy.py").is_file() else HERE/"tools/hcsn/grounded_stem_20261230"
sys.path.insert(0, str(MODEL))
import propose_probe

REF = "6506e1a444f32af99c487bd59be5b925476d9108"
COHORTS = {
    "click-button": (30, "50eecf609b7575220409e312c92b41b5f0f3b3915b7fe09328fb62f78dbfec2c"),
    "click-checkboxes": (32, "ab3ddbceb0df291481ae02c25449f496cb374123b2cc8141012efab62e402ec5"),
    "click-collapsible": (30, "430a0342cdbb12b61bb2e1577d6d62077fd1bf6dbafaed33b99b86051293a367"),
    "click-link": (36, "6fb135365073a557b42efbe4406b40f2be7a0a50f8c8b25cd3570c29d00b2bc4"),
}


def cohort(folder, expected):
    blobs = [p.read_bytes() for p in folder.iterdir() if p.is_file() and
             (p.name.endswith(".json.gz") or p.name.isdecimal())]
    digests = sorted(sha256(b).digest() for b in blobs)
    if (len(blobs), sha256(b"".join(digests)).hexdigest()) != expected:
        raise ValueError("cohort size or bytes changed")
    for blob in blobs:
        yield json.loads(gzip.decompress(blob))


def box(n):
    # The recorded task occupies the top-left 160 x 210 area, with a 50 px query.
    x, y = n["left"], n["top"]
    l, t, r, b = max(0,x), max(50,y), min(160,x+n["width"]), min(210,y+n["height"])
    return (l,t,r,b) if l < r and t < b else None


def screen(query, dom):
    nodes, areas = [], []
    def visit(n, parent=None):
        tag = n["tag"]
        kind = {"BUTTON":"button", "H3":"section", "INPUT_text":"text",
                "INPUT_checkbox":"checkbox"}.get(tag)
        # The task stylesheet renders interactive text blue. No class, ID or ref used.
        if tag == "SPAN" and n["fgColor"] == "rgb(0, 0, 255)":
            kind = "link"
        rect = box(n)
        if kind and rect:
            label = parent if kind == "checkbox" and parent["tag"] == "LABEL" else n
            text = label.get("text", "") + "".join(
                child.get("text", "") for child in label["children"] if child["tag"] == "t")
            l,t,r,b = rect
            nodes.append(dict(kind=kind, text=" ".join(text.split()),
                              xy=[int((l+r)/2), int((t+b)/2)],
                              active=False, checked=(kind == "checkbox" and n.get("value") is True),
                              value=""))
            area = [rect]
            if label is not n and box(label):
                area.append(box(label))
            areas.append(area)
        for child in n["children"]:
            visit(child, n)
    visit(dom)
    return dict(q=" ".join(query.split()), p=[], nodes=nodes), areas


def hits(point, areas):
    x,y = point
    return [i for i, boxes in enumerate(areas)
            if any(l <= x < r and t <= y < b for l,t,r,b in boxes)]


def score(demo, kernel):
    from policy import Policy, text_program
    obs, areas = screen(demo["utterance"], demo["states"][0]["dom"])
    # Freeze the decision BEFORE consulting any event, reward or task name.
    model = Policy("full", kernel)
    action = model.propose(obs)
    predicted = [] if action is None else hits(action.point, areas)
    c = Counter(records=1, proposal=int(action is not None), vm_calls=model.vmcalls,
                terminal_raw_one=int(demo.get("rawReward") == 1))
    # Post-decision diagnostics only. Never feed these tokenizations back to the policy.
    role, args, _ = text_program(obs["q"], obs["nodes"], obs["p"])
    shown = [n["text"] for n in obs["nodes"] if n["kind"] == "checkbox"]
    if role == "mark" and action is None and any(item not in shown for item in args):
        c["unmatched_checkbox_operand"] += 1
        if any("," in item for item in args) and all(
                part.strip() in shown for item in args for part in item.split(",")):
            c["recoverable_tokenization_only"] += 1
    clicks = [a for state in demo["states"] if (a := state["action"])
              and a["type"] == "click" and a["timing"] == 1]
    target = []
    for k, a in enumerate(clicks):
        target = hits((a["x"], a["y"]), areas)
        if target:
            break  # Never skip an ambiguous control or an inconvenient mismatch.
    if len(target) != 1:
        c["human_ambiguous" if target else "human_unmapped"] += 1
        return c, Fraction(0)
    c["human_mapped"] += 1
    c["earlier_unmapped_click"] += int(k > 0)
    c["first_control_baseline"] += int(target[0] == 0)
    if role == "point" and args:
        matches = [j for j,n in enumerate(obs["nodes"])
                   if n["kind"] == "button" and n["text"] == args[0]]
        c["duplicate_button_label"] += int(len(matches) > 1)
        c["human_other_label"] += int(bool(matches) and target[0] not in matches)
    if action is None:
        c["policy_abstained"] += 1
    elif len(predicted) != 1:
        c["policy_unmapped_or_ambiguous"] += 1
    else:
        c["comparable"] += 1
        c["same_control" if predicted == target else "different_control"] += 1
    c["strict_first_comparable"] += int(k == 0 and len(predicted) == 1)
    c["strict_first_same"] += int(k == 0 and predicted == target)
    return c, Fraction(1, len(areas))


def summary(counts, chance):
    keys = ("records", "terminal_raw_one", "proposal", "vm_calls", "human_mapped",
            "human_unmapped", "human_ambiguous", "earlier_unmapped_click", "policy_abstained",
            "policy_unmapped_or_ambiguous", "comparable", "same_control", "different_control",
            "first_control_baseline", "strict_first_comparable", "strict_first_same",
            "unmatched_checkbox_operand", "recoverable_tokenization_only",
            "duplicate_button_label", "human_other_label")
    c = {key: counts[key] for key in keys}
    if (c["human_mapped"] + c["human_unmapped"] + c["human_ambiguous"] != c["records"]
            or c["same_control"] + c["different_control"] != c["comparable"]
            or c["comparable"] + c["policy_abstained"] + c["policy_unmapped_or_ambiguous"]
            != c["human_mapped"]):
        raise ValueError("broken coverage accounting")
    c["uniform_control_expected_matches"] = round(float(chance), 6)
    return c


def run(folder):
    for name, pin in propose_probe.FROZEN.items():
        if sha256((MODEL/name).read_bytes()).hexdigest() != pin:
            raise ValueError("frozen model mismatch")
    from policy import ThetaMemory
    kernel = ThetaMemory(backend="hia")
    all_counts, all_chance = Counter(), Fraction()
    groups = {}
    for task, expected in COHORTS.items():
        counts, chance = Counter(), Fraction()
        for demo in cohort(folder/task, expected):
            increment, expected_random = score(demo, kernel)
            counts.update(increment)
            chance += expected_random
        groups[task] = summary(counts, chance)
        all_counts.update(counts)
        all_chance += chance
    return {"source_commit": REF, "schema": "research.hcsn.human-controls.v1",
            "strategy_sha256": propose_probe.FROZEN["policy.py"], "device_actions": 0,
            "by_task": groups, "aggregate": summary(all_counts, all_chance)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    try:
        result = run(parser.parse_args().release)
    except Exception as exc:
        raise SystemExit("aggregate evaluation failed (" + type(exc).__name__ + ")") from None
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
