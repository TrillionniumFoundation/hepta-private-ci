"""Cold, local ACT0 readback from a pinned paged manifest and its small overlay.

This reader reconstructs only requested F32 spans. It checks the affected
shards against the validated child tree. A trusted full qualification is a
precondition for using the root as a pin. No call activates the model.
"""
import argparse
import base64
from copy import deepcopy
import json
from pathlib import Path

import numpy as np

from pft_paged import SCALES, Store, check, digest, identity, layout_for


def read_act0(folder, shape, record, parent_pin, child_pin, projected):
    width, layers = shape
    store = Store(folder, layout_for(width, layers))
    parent = record["parent"]
    original = store.validate(parent, parent_pin)
    plan = record["patch"]
    header = record["child_header"]
    check(identity(header) == child_pin, "child pin mismatch")
    check(header["predecessor"] == parent_pin and plan["parent"] == parent_pin
          and header["generation"] == parent["root"]["generation"] + 1 == plan["generation"]
          and header["patch"] == identity(plan), "child lineage or patch")
    leaves = original.copy()
    for index, value in record["replacement_shard_digests"].items():
        check(str(int(index)) == index and 0 <= int(index) < len(leaves), "replacement index")
        leaves[int(index)] = value
    candidate = store.manifest(leaves, header["stream"], header["generation"],
                               parent_pin, identity(plan))
    store.validate(candidate, child_pin)
    check(len(projected) == 4*(width+1), "ACT0 payload length")
    target = {"heads.ACT.weight": projected[:-4], "heads.ACT.bias": projected[-4:]}
    # Decode only the named parameter ranges, with all touched leaf bytes checked.
    before = bytearray()
    after = bytearray()
    cached_index, old, updated = -1, None, None
    reads = 0
    for name, replacement in target.items():
        span = store.spans[name]
        start, stop = span.start, span.start + len(replacement)
        check(stop <= span.end, "requested slice out of bounds")
        for i in range(start//store.cap, (stop-1)//store.cap+1):
            base = i*store.cap
            if cached_index != i:
                old = updated = None
                old = store.load_checked(i, original)
                updated = bytearray(old)
                reads += 1
                for item in plan["entries"]:
                    k = item["tensor"]
                    check(k in target and item["element"] == 0
                          and item["count"]*4 == len(target[k])
                          and digest(target[k]) == item["after"], "unsupported or damaged edit")
                    address = store.spans[k].start
                    left = max(base, address)
                    right = min(base + len(old), address + len(target[k]))
                    if left < right:
                        updated[left-base:right-base] = target[k][left-address:right-address]
                check(digest(updated) == leaves[i], "reconstructed child shard mismatch")
                cached_index = i
            region = slice(max(0, start-base), stop-base)
            before.extend(old[region])
            after.extend(updated[region])
    check(after == projected, "cold read differs from projected ACT0")
    for entry in plan["entries"]:
        part = before[:-4] if entry["tensor"].endswith(".weight") else before[-4:]
        check(digest(part) == entry["before"], "prior slice mismatch")
    return bytes(before), bytes(after), reads


def run(folder, record, report, shape):
    """Local experiment obtains pins from a separately generated, trusted report."""
    parent = record["parent_root"]
    child = record["child_root"]
    check(report["ordered_f32_sha256"] == record["parent"]["root"]["stream"],
          "training input mismatch")
    payload = base64.b64decode(report["projected"]["ACT0_weight_then_bias_f32le_b64"],
                              validate=True)
    check(digest(payload) == report["projected"]["row_plus_bias_sha256"], "source patch")
    old, new, reads = read_act0(folder, shape, record, parent, child, payload)
    ref = np.load(folder / "heads.ACT.weight.npy", allow_pickle=False)[0].tobytes()
    ref += np.load(folder / "heads.ACT.bias.npy", allow_pickle=False)[:1].tobytes()
    check(old == ref and old != new, "reference mismatch")
    rejected = []
    for test in ("wrong_parent", "wrong_child", "old_generation", "substitute_leaf", "wrong_patch"):
        bad = deepcopy(record)
        data = payload
        if test == "old_generation":
            bad["patch"]["generation"] = 0
        if test == "substitute_leaf":
            first = str(bad["changed_shards"][0])
            bad["replacement_shard_digests"][first] = "00"*32
        if test == "wrong_patch":
            data = bytes([payload[0] ^ 1]) + payload[1:]
        try:
            read_act0(folder, shape, bad, child if test == "wrong_parent" else parent,
                      parent if test == "wrong_child" else child, data)
        except ValueError:
            rejected.append(test)
        else:
            raise AssertionError("Unexpected acceptance of " + test)
    return dict(shards_read_for_valid_payload=reads, total_shards=record["shards"],
                old_row_sha256=digest(old), new_row_sha256=digest(new),
                changed_f32_words=int(np.count_nonzero(
                    np.frombuffer(old, "<u4") != np.frombuffer(new, "<u4"))),
                rejected=rejected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())["scales"]
    manifest = json.loads(args.manifest.read_bytes())["scales"]
    data = {name: run(args.weights/name, manifest[name], report[name], shape)
            for name, shape in SCALES.items()}
    print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))
