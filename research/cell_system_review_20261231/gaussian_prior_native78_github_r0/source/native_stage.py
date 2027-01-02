"""Exactly 78 new native calls, retaining full intents/returns before checks."""
import ctypes
import sys
import time

import hashlib
import json
from pathlib import Path
import sys

_root = Path(sys.argv[1])
with (_root / "PROTOCOL_R1.private.json").open("rb") as _stream:
    _raw = _stream.read((4 << 20) + 1)
if len(_raw) > 4 << 20 or hashlib.sha256(_raw).hexdigest() != sys.argv[2]:
    raise ValueError("pinned protocol before helper import")
_meta = json.loads(_raw)
_helper = (_root / "source/stage_runtime.py").read_bytes()
_pin = _meta["files"]["source/stage_runtime.py"]
if len(_helper) != _pin["bytes"] or hashlib.sha256(_helper).hexdigest() != _pin["sha256"]:
    raise ValueError("pinned stage helper before import")
sys.path.insert(0, str(_root / "source"))

import stage_runtime as S

COUNTS = {"entered": 0, "completed": 0, "success": 0, "core_refusal": 0,
          "abi_extent": 0, "abi_null": 0, "abi_overflow": 0, "abi_alias": 0}
LAST = None


def main():
    global LAST
    assembly, program, native, runner = S.bootstrap("native")
    C, root, protocol, output = S.C, S.ROOT, S.P, S.OUT / "raw"
    from case_io import read_reference
    from call_layout import layout, allocate, snapshot
    standards, calls, unused = read_reference(root, protocol)
    dependency_raw = C.read_regular(sys.argv[3], 4 << 20)
    C.need(C.sha(dependency_raw) == sys.argv[4], "exact compile-to-native handoff")
    dependency = C.strict_json(dependency_raw)
    C.need(dependency["schema"] == "hepta.prior-migration.compile-closure.r1" and
           dependency["original_service_exit_zero"] is True and
           dependency["original_group_closed"] is True and
           dependency["protocol"] == S.PROTO_PIN, "same original completed compile")
    artifact_path = dependency["artifact_path"]
    artifact = C.read_regular(artifact_path, 8 << 20)
    C.need(C.pin(artifact) == dependency["artifact"], "complete compiled ELF identity")
    C.write_new(output / "COMPILE_HANDOFF.private.json", dependency_raw)
    C.write_new(output / "COMPILED_ELF.so", artifact, 8 << 20)
    (output / "calls").mkdir(mode=0o700)
    signatures = {"f0": {"abi": runner.BUFFER_PROFILE,
                         "params": ["readbuf", "mutbuf", "mutbuf"], "returns": ["u32"]}}
    native_ns = 0
    groups = {}
    seen_positive = {}
    with runner._sealed_native_functions(artifact, signatures) as functions:
        fn = functions["f0"]
        C.need(fn.restype is ctypes.c_uint64, "original unsigned64 wrapper return")
        C.save(output / "SEALED_MAPPING.private.json", {
            "artifact": C.pin(artifact), "loader": "official _sealed_native_functions",
            "maps": C.mappings(), "address": str(ctypes.cast(fn, ctypes.c_void_p).value)})
        for call in calls:
            ordinal = call["ordinal"]
            C.need(COUNTS["entered"] == COUNTS["completed"] == ordinal, "single ordered call stream")
            standard = standards[call["standard_index"]]
            before, wanted, ranges, expected = layout(standard, call)
            owned, arguments = allocate(before, ranges)
            intent = {"ordinal": ordinal, "id": call["id"], "group": call["group"],
                      "standard_index": call["standard_index"], "layout": call,
                      "ranges": ranges, "owned_before_hex": [x.hex() for x in before],
                      "expected_return": expected, "artifact": C.pin(artifact),
                      "actual_arguments_decimal": [str(v) for v in arguments]}
            C.save(output / "calls" / (f"{ordinal:03d}.intent.private.json"), intent)
            COUNTS["entered"] += 1
            start = time.monotonic_ns()
            actual = fn(*arguments)
            elapsed = time.monotonic_ns() - start
            COUNTS["completed"] += 1
            after = snapshot(owned, before)
            LAST = {"ordinal": ordinal, "id": call["id"], "return": actual,
                    "native_elapsed_ns": elapsed, "owned_after_hex": [x.hex() for x in after]}
            C.save(output / "calls" / (f"{ordinal:03d}.return.json"), LAST)
            native_ns += elapsed
            if actual == 17648:
                COUNTS["success"] += 1
            elif actual in (0xFFFFFFFF, 0xFFFFFFFD, 0xFFFFFFFC):
                COUNTS["core_refusal"] += 1
            elif actual in (1 << 32, 2 << 32, 3 << 32, 4 << 32):
                COUNTS[{1: "abi_extent", 2: "abi_null", 3: "abi_overflow",
                        4: "abi_alias"}[actual >> 32]] += 1
            C.need(actual == expected and after == wanted,
                   "exact return/all backing/redzones at " + call["id"])
            if actual == 17648:
                r = ranges[1]
                returned = after[r["allocation"]][r["offset"]:r["offset"] + r["length"]]
                if call["group"] == "standard":
                    seen_positive[call["standard_index"]] = returned
                elif call["group"] == "repeat":
                    C.need(returned == seen_positive[call["standard_index"]], "same-input determinism")
            groups[call["group"]] = groups.get(call["group"], 0) + 1
        fn = None
    C.need(COUNTS == {"entered": 78, "completed": 78, "success": 28, "core_refusal": 38,
                     "abi_extent": 3, "abi_null": 3, "abi_overflow": 3, "abi_alias": 3},
           "all 78 actual calls and refusal classes")
    C.need(groups == {"standard": 51, "repeat": 13, "abi": 12, "adjacency": 2},
           "disjoint complete call categories")
    C.need(C.pin(C.read_regular(artifact_path, 8 << 20)) == dependency["artifact"],
           "original compiled ELF after calls")
    C.need("hepta.hia_program_runtime" not in sys.modules, "no VM import or execution")
    S.finish({"native_calls": COUNTS, "groups": groups, "native_elapsed_ns_sum": native_ns,
              "full_backing_bytes_preserved_or_exact_output": True,
              "old_native_calls": 0, "reference_operator_calls": 0,
              "same_input_repeat_not_composition_idempotence": True,
              "formal_B3": False})


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if S.C is not None and S.OUT is not None:
            try:
                S.C.save(S.OUT / "COUNTS_AT_FAILURE.json", {"calls": COUNTS, "last_return": LAST})
            except BaseException:
                pass
        S.fail(error)
        raise SystemExit(1)
