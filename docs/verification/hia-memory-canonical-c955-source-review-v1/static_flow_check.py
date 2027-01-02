#!/usr/bin/env python3
"""Static buffer-flow inspection only; neither HIA program is executed."""
from pathlib import Path
import hashlib
import json
import platform
import re
import sys

ROOT = Path(__file__).parent
OUT = ROOT / "generated-v1"
before = (OUT / "before.hepta").read_bytes()
after = (OUT / "source.hepta").read_bytes()
assert len(before) == 347940
assert hashlib.sha256(before).hexdigest() == "683fe6749a92771a882659bfd8048a4519841278cc119d5d3bdb47613b64a6f4"
assert len(after) == 347926
assert hashlib.sha256(after).hexdigest() == "c95539f2adbf1c26098d056f1cf0aeea17208037372ce044fcbb13cda78d421a"

def parts(source):
    answer = {}
    for piece in re.split(r"(?m)(?=^fn )", source.decode())[1:]:
        name = re.match(r"fn (\w+)\(", piece)[1]
        assert name not in answer
        answer[name] = piece
    return answer

old, new = parts(before), parts(after)
assert len(old) == 60 and len(new) == 61
changed = [key for key in old if old[key] != new[key]]
assert changed == ["canonical_graph", "whole_graph"]
assert set(new) - set(old) == {"canonical_graph_after_shape"}
assert all(old[key] == new[key] for key in set(old) - set(changed))
blocks, parameters, edges = {}, {}, {}
for raw in re.split(r"(?m)(?=^block )", new["whole_graph"])[1:]:
    match = re.match(r"block (\w+)\(([^)]*)\)\n", raw)
    name = match[1]
    parameters[name] = [tuple(x.split(":")) for x in match[2].split(",") if x]
    body = raw[:raw.rfind("\nend")] if "\nend" in raw else raw
    blocks[name] = body
    terminals = [line.strip() for line in body.splitlines()
                 if line.strip().startswith(("branch ", "jump ", "ret("))]
    assert len(terminals) == 1
    term = terminals[0]
    if term.startswith("ret("):
        edges[name] = []
    else:
        destinations = re.findall(r"(\w+)\(([^)]*)\)", term)
        edges[name] = [(target, args.split(",") if args else []) for target, args in destinations]
        assert len(edges[name]) == (2 if term.startswith("branch ") else 1)
origins = {"v0": {"SOURCE"}, "v1": {"OUTPUT"}, "v2": {"WORKSPACE"}}
for _ in range(len(blocks) * 3):
    changed_origins = False
    for targets in edges.values():
        for target, args in targets:
            assert target in parameters
            assert len(parameters[target]) == len(args)
            for (parameter, type_name), arg in zip(parameters[target], args):
                if type_name not in ("readbuf", "mutbuf"):
                    continue
                current = origins.setdefault(parameter, set())
                addition = origins.get(arg, set()) - current
                if addition:
                    current.update(addition)
                    changed_origins = True
    if not changed_origins:
        break
else:
    raise AssertionError("buffer argument dataflow did not converge")
for name, params in parameters.items():
    for parameter, type_name in params:
        if type_name in ("readbuf", "mutbuf"):
            assert len(origins[parameter]) == 1, (name, parameter, origins[parameter])
for parameter, expected in [
    ("v41", "SOURCE"), ("v42", "OUTPUT"), ("v43", "WORKSPACE"),
    ("v48", "SOURCE"), ("v49", "OUTPUT"), ("v50", "WORKSPACE"),
    ("v246", "SOURCE"), ("v247", "OUTPUT"), ("v248", "WORKSPACE"),
]:
    assert origins[parameter] == {expected}
can_reach_miss = {"miss"}
while True:
    added = {name for name, targets in edges.items()
             if any(target in can_reach_miss for target, _ in targets)} - can_reach_miss
    if not added:
        break
    can_reach_miss.update(added)
mutable_sites, calls = [], []
for name in sorted(can_reach_miss):
    for line in blocks[name].splitlines():
        operation = re.search(r"buffer\.(store[.\w]*|fill_range|copy_range|move_within)\(([^,)]*)", line)
        if operation:
            target = operation[2]
            assert origins[target] != {"SOURCE"}
            mutable_sites.append({"block": name, "line": line.strip(), "target_origin": sorted(origins[target])})
        call = re.search(r'call\(([^)]*)\) \{"function":"([^"]+)"\}', line)
        if call:
            calls.append({"block": name, "callee": call[2], "arguments": call[1].split(",")})
assert len(mutable_sites) == 1
assert mutable_sites[0]["block"] == "miss"
assert mutable_sites[0]["target_origin"] == ["WORKSPACE"]
assert [row["callee"] for row in calls] == [
    "whole_admit", "whole_key_equal", "canonical_graph_after_shape", "whole_shape"
]
for name in ("whole_admit", "whole_shape", "record_shape", "whole_key_equal"):
    assert not re.search(r"buffer\.(?:store|fill|copy|move)", new[name])
for name in ("whole_admit", "record_shape", "whole_key_equal"):
    assert re.findall(r'\{"function":"([^"]+)"\}', new[name]) == []
assert re.findall(r'\{"function":"([^"]+)"\}', new["whole_shape"]) == ["record_shape", "record_shape"]

def instruction_lines(raw):
    return sum(line.startswith(("  v", "  _", "  branch ", "  jump ", "  ret("))
               for line in raw.decode().splitlines())

old_count, new_count = instruction_lines(before), instruction_lines(after)
assert new_count == old_count + 2
report = {
    "schema": "H43SameCallShapeContinuationStaticFlowCheckV1",
    "source_before": {"bytes": len(before), "sha256": hashlib.sha256(before).hexdigest()},
    "source_after": {"bytes": len(after), "sha256": hashlib.sha256(after).hexdigest()},
    "python": {"version": platform.python_version(), "executable": sys.executable},
    "unchanged_original_functions": 58,
    "changed_original_functions": changed,
    "all_buffer_argument_origins_single_valued": True,
    "shape_begin_miss_use_same_source_output_workspace": True,
    "blocks_that_can_reach_miss": sorted(can_reach_miss),
    "mutable_intrinsics_on_paths_to_miss": mutable_sites,
    "callee_transitive_read_only_closure_before_continuation": [
        "whole_admit", "whole_shape", "record_shape", "whole_key_equal"
    ],
    "textual_instruction_lines": {
        "before": old_count, "candidate": new_count, "delta": 2,
        "is_original_assembler_result": False
    },
    "source_immutability_condition": (
        "The original Rust carrier keeps the same immutable source borrow alive alongside two "
        "disjoint mutable borrows for one synchronous ABI invocation. This is not an equivalence "
        "claim for unsupported aliasing or concurrent writes by a foreign caller."
    ),
    "executed_hia": False, "assembly_executed": False, "native_calls": 0,
    "rust_tests": 0, "performance_qualified": False, "capacity_qualified": False
}
(OUT / "static-flow-check.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
print(json.dumps({
    "source": report["source_after"], "buffer_origin_check": True,
    "textual_instruction_lines": report["textual_instruction_lines"], "native_calls": 0
}, sort_keys=True))

