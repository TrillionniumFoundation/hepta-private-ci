#!/usr/bin/env python3
"""Extract the existing H42 post-shape body for an internal same-call continuation.

This author only transforms exact source text. It does not assemble or run HIA,
load native code, run Rust, or claim performance/capacity qualification.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
from pathlib import Path

BEFORE_BYTES = 347940
BEFORE_SHA256 = "683fe6749a92771a882659bfd8048a4519841278cc119d5d3bdb47613b64a6f4"
CANONICAL_SHA256 = "e604f60aeb7681fb282455caa79e914f6577ac64d57d56d6b68fefc0e14055fa"
WHOLE_SHA256 = "e33b28b5e34b833bbdb19cc16f54a0acb27645ed3aa74106f0b895a9c1cad950"
PRIVATE_NAME = "canonical_graph_after_shape"
LEGACY_INIT = "block initialize(v177:readbuf,v178:mutbuf,v179:mutbuf)\n"
OLD_CALL = 'v262:u32 = call(v246,v247,v248) {"function":"canonical_graph"}'
NEW_CALL = 'v262:u32 = call(v246,v247,v248) {"function":"canonical_graph_after_shape"}'
WRAPPER = (
    LEGACY_INIT
    + '  v180:u32 = call(v177,v178,v179) {"function":"canonical_graph_after_shape"}\n'
    + "  ret(v180)\n"
)
PRIVATE_HEADER = (
    "fn canonical_graph_after_shape(v0:readbuf,v1:mutbuf,v2:mutbuf) -> (u32) "
    "effects(read,write,trap) entry(initialize)\n"
)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def functions(text: str) -> dict[str, str]:
    matches = list(re.finditer(r"^fn ([A-Za-z0-9_]+)\(", text, re.M))
    names = [m.group(1) for m in matches]
    if len(names) != len(set(names)):
        raise ValueError("duplicate function")
    return {
        m.group(1): text[m.start():matches[i + 1].start() if i + 1 < len(matches) else len(text)]
        for i, m in enumerate(matches)
    }


def shift_values(text: str, delta: int, low: int, high: int) -> str:
    def one(match: re.Match[str]) -> str:
        value = int(match.group(1))
        if not low <= value <= high:
            raise ValueError(f"value outside extraction closure: {value}")
        return "v" + str(value + delta)
    return re.sub(r"\bv([0-9]+)\b", one, text)


def parse_blocks(text: str) -> tuple[dict[str, str], dict[str, list[str]], dict[str, set[str]]]:
    matches = list(re.finditer(r"^block ([A-Za-z0-9_]+)\(", text, re.M))
    blocks = {
        m.group(1): text[m.start():matches[i + 1].start() if i + 1 < len(matches) else text.rfind("\nend")]
        for i, m in enumerate(matches)
    }
    edges: dict[str, list[str]] = {}
    for name, body in blocks.items():
        terms = [line.strip() for line in body.splitlines()
                 if line.strip().startswith(("branch ", "jump ", "ret("))]
        if len(terms) != 1:
            raise ValueError(f"ambiguous terminator: {name}")
        term = terms[0]
        if term.startswith("branch "):
            found = re.fullmatch(r"branch v[0-9]+ ([A-Za-z0-9_]+)\([^)]*\) ([A-Za-z0-9_]+)\([^)]*\)", term)
            if found is None:
                raise ValueError("unsupported branch")
            edges[name] = [found[1], found[2]]
        elif term.startswith("jump "):
            found = re.fullmatch(r"jump ([A-Za-z0-9_]+)\([^)]*\)", term)
            if found is None:
                raise ValueError("unsupported jump")
            edges[name] = [found[1]]
        else:
            edges[name] = []
        if any(target not in blocks for target in edges[name]):
            raise ValueError("missing target block")
    entry_match = re.search(r" entry\(([A-Za-z0-9_]+)\)\n", text)
    if entry_match is None:
        raise ValueError("missing entry")
    entry = entry_match[1]
    reachable = {entry}
    pending = [entry]
    while pending:
        for nxt in edges[pending.pop()]:
            if nxt not in reachable:
                reachable.add(nxt)
                pending.append(nxt)
    if reachable != set(blocks):
        raise ValueError("unreachable block in audited function")
    preds = {name: set() for name in reachable}
    for name, targets in edges.items():
        for target in targets:
            preds[target].add(name)
    dominators = {name: {entry} if name == entry else set(reachable) for name in reachable}
    changed = True
    while changed:
        changed = False
        for name in sorted(reachable - {entry}):
            updated = {name} | set.intersection(*(dominators[p] for p in preds[name]))
            if updated != dominators[name]:
                dominators[name] = updated
                changed = True
    return blocks, edges, dominators


def create(before: bytes) -> tuple[bytes, dict[str, object], dict[str, bytes]]:
    if len(before) != BEFORE_BYTES or sha256(before) != BEFORE_SHA256:
        raise ValueError("the complete H42 source is not the fixed original")
    text = before.decode("utf-8")
    original = functions(text)
    if len(original) != 60 or PRIVATE_NAME in original:
        raise ValueError("unexpected original function set")
    canonical = original["canonical_graph"]
    whole = original["whole_graph"]
    if sha256(canonical.encode()) != CANONICAL_SHA256 or sha256(whole.encode()) != WHOLE_SHA256:
        raise ValueError("original function identity mismatch")
    if canonical.count(LEGACY_INIT) != 1 or canonical.count("block invalid()\n") != 1:
        raise ValueError("ambiguous extraction markers")
    start = canonical.index(LEGACY_INIT)
    stop = canonical.index("block invalid()\n")
    prefix, body, error_tail = canonical[:start], canonical[start:stop], canonical[stop:]
    expected_tail = (
        'block invalid()\n  v314:u32 = const() {"value":4294967295}\n  ret(v314)\n'
        'block short()\n  v315:u32 = const() {"value":4294967294}\n  ret(v315)\nend\n'
    )
    if error_tail.rstrip("\n") != expected_tail.rstrip("\n"):
        raise ValueError("unexpected original error tail")
    normalized_body = shift_values(body, -177, 177, 313)
    if shift_values(normalized_body, 177, 0, 136) != body:
        raise ValueError("post-shape body does not reverse exactly")
    private_function = PRIVATE_HEADER + normalized_body + "end\n\n"
    private_blocks, _, _ = parse_blocks(private_function)
    if list(private_blocks) != ["initialize", "occurrences", "edge_order", "semantic"]:
        raise ValueError("extraction changed the original continuation blocks")
    new_tail = re.sub(r"\bv314\b", "v181", error_tail)
    new_tail = re.sub(r"\bv315\b", "v182", new_tail)
    new_canonical = prefix + WRAPPER + new_tail
    if whole.count(OLD_CALL) != 1:
        raise ValueError("expected one complete-graph miss call")
    new_whole = whole.replace(OLD_CALL, NEW_CALL, 1)
    candidate = text.replace(canonical, new_canonical + private_function, 1)
    candidate = candidate.replace(whole, new_whole, 1)
    current = functions(candidate)
    if len(current) != 61 or set(current) != set(original) | {PRIVATE_NAME}:
        raise ValueError("unexpected candidate function set")
    changed = [name for name in original if original[name] != current[name]]
    if changed != ["canonical_graph", "whole_graph"]:
        raise ValueError(f"unexpected modified functions: {changed}")
    if current["whole_shape"] != original["whole_shape"]:
        raise ValueError("whole-shape validation was modified")
    if current["canonical_graph"].split(LEGACY_INIT, 1)[0] != prefix:
        raise ValueError("legacy validation prefix changed")

    # Reconstruct the complete original from the actual generated candidate,
    # reversing the extraction and the single cold-miss callsite change.
    actual_private = current[PRIVATE_NAME]
    if not actual_private.startswith(PRIVATE_HEADER) or not actual_private.endswith("end\n\n"):
        raise ValueError("private continuation framing changed")
    restored_body = shift_values(actual_private[len(PRIVATE_HEADER):-len("end\n\n")], 177, 0, 136)
    actual_canonical = current["canonical_graph"]
    if actual_canonical.count(WRAPPER) != 1:
        raise ValueError("wrapper is not unique")
    actual_prefix, actual_error_tail = actual_canonical.split(WRAPPER, 1)
    restored_error_tail = re.sub(r"\bv181\b", "v314", actual_error_tail)
    restored_error_tail = re.sub(r"\bv182\b", "v315", restored_error_tail)
    if restored_error_tail != error_tail:
        raise ValueError("complete error-tail inverse differs")
    restored_canonical = actual_prefix + restored_body + restored_error_tail
    if restored_canonical != canonical:
        raise ValueError("complete canonical inverse differs")
    inverse = candidate.replace(actual_canonical + actual_private, restored_canonical, 1)
    inverse = inverse.replace(current["whole_graph"], current["whole_graph"].replace(NEW_CALL, OLD_CALL, 1), 1)
    if inverse.encode() != before:
        raise ValueError("complete source inverse differs")

    blocks, edges, dominators = parse_blocks(new_whole)
    if edges["shape"] != ["begin", "return"] or edges["return"]:
        raise ValueError("shape rejection does not return directly")
    if not {"shape", "begin"} <= dominators["miss"]:
        raise ValueError("successful shape validation does not dominate miss")
    if blocks["miss"].count(NEW_CALL) != 1:
        raise ValueError("continuation moved outside miss")
    for name, block in blocks.items():
        if name != "miss" and PRIVATE_NAME in block:
            raise ValueError("another whole-graph continuation caller appeared")
    private_calls = []
    for name, function in current.items():
        count = function.count('{"function":"' + PRIVATE_NAME + '"}')
        if count:
            private_calls.append({"function": name, "call_sites": count})
    if private_calls != [
        {"function": "canonical_graph", "call_sites": 1},
        {"function": "whole_graph", "call_sites": 1},
    ]:
        raise ValueError("private continuation callers changed")
    for name in ("whole_shape", "record_shape", "whole_key_equal"):
        if re.search(r"buffer\.(?:store|fill|copy|move)", current[name]):
            raise ValueError(f"read-only function gained mutable access: {name}")
    if re.findall(r'{"function":"([^"]+)"}', current["whole_shape"]) != ["record_shape", "record_shape"]:
        raise ValueError("shape call closure changed")
    if ' = call(' in current["record_shape"]:
        raise ValueError("record-shape gained a callee")
    if ' = call(' in current["whole_key_equal"]:
        raise ValueError("key comparison gained a callee")

    generated = candidate.encode()
    report = {
        "schema": "MemoryCanonicalSameCallShapeContinuationSourceV1",
        "before": {"bytes": len(before), "sha256": sha256(before)},
        "candidate": {"bytes": len(generated), "sha256": sha256(generated)},
        "source_only": True,
        "original_function_count": 60,
        "candidate_function_count": 61,
        "changed_original_functions": changed,
        "unchanged_original_functions": [name for name in original if name not in changed],
        "added_private_function": PRIVATE_NAME,
        "complete_inverse_equal": True,
        "legacy_validation_prefix_bytes": len(prefix.encode()),
        "legacy_validation_prefix_exact": True,
        "post_shape_body_original_bytes": len(body.encode()),
        "post_shape_body_reverse_value_renaming_exact": True,
        "private_continuation_callers": private_calls,
        "whole_miss_dominators": sorted(dominators["miss"]),
        "source_contract": (
            "The original Rust synchronous carrier retains a live immutable source slice and "
            "two disjoint mutable slices for the whole call. No arbitrary overlapping foreign "
            "pointer or concurrently mutated input equivalence is asserted."
        ),
        "public_route_preservation": [
            "f0 and canonical_legacy_entry are byte-identical",
            "legacy stateless and row-memo routes retain every original shape/capacity guard",
            "whole_admit and whole_shape are byte-identical and remain before cache lookup",
            "shape failure returns directly before miss-counter mutation",
            "whole miss counter remains before the post-shape continuation",
            "all original initialize/prepare/order/hash/reply instructions remain in the original order",
            "whole hit/restore/key/counter/store and all cache-arena instructions are unchanged",
        ],
        "scope_limitations": [
            "Text and control-flow consistency are not assembler, VM or native qualification",
            "No performance improvement or capacity completion is inferred",
            "The original 8192-opcode, B3 20wall/10CPU/256MiB, full frame/arena/refusal controls, "
            "55CPU/60wall matched frames and original end-to-end capacity workload remain required",
            "Original H42 source/gate identities and 3f7c resource HOLD remain separate",
        ],
        "assembly_executed": False,
        "vm_executed": False,
        "native_calls": 0,
        "rust_tests": 0,
        "performance_qualified": False,
        "capacity_qualified": False,
        "function_inventory": {
            name: {"bytes": len(function.encode()), "sha256": sha256(function.encode())}
            for name, function in current.items()
        },
    }
    originals = {
        "before.hepta": before,
        "before-canonical_graph.hepta": canonical.encode(),
        "before-whole_graph.hepta": whole.encode(),
        "after-canonical_graph.hepta": current["canonical_graph"].encode(),
        "after-whole_graph.hepta": current["whole_graph"].encode(),
        "canonical_graph_after_shape.hepta": private_function.encode(),
        "original-post-shape-body.hepta": body.encode(),
        "full-inverse.hepta": inverse.encode(),
    }
    return generated, report, originals


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    candidate, report, originals = create(args.input.read_bytes())
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "source.hepta").write_bytes(candidate)
    (args.output / "source.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    for name, content in originals.items():
        (args.output / name).write_bytes(content)
    patch = "".join(difflib.unified_diff(
        originals["before.hepta"].decode().splitlines(keepends=True),
        candidate.decode().splitlines(keepends=True),
        fromfile="before/source.hepta",
        tofile="candidate/source.hepta",
    ))
    (args.output / "source.patch").write_text(patch)
    print(json.dumps({
        "before": report["before"],
        "candidate": report["candidate"],
        "complete_inverse_equal": report["complete_inverse_equal"],
        "changed_original_functions": report["changed_original_functions"],
        "added_private_function": PRIVATE_NAME,
        "assembly_executed": False, "native_calls": 0,
    }, sort_keys=True))


if __name__ == "__main__":
    main()

