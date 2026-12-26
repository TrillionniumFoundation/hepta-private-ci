"""Count emitted blocks and proved loop maxima; not a compiler or numeric run."""
import hashlib
import json
from pathlib import Path
import re

VISITS = {
    "shr_jam64": {"entry": 1, "unchanged": 1, "nonzero": 1, "small": 1, "large": 1},
    "round_pack64": {"entry": 1, "check_zero": 1, "zero": 1, "large": 1, "right": 1,
                     "left": 56, "left_step": 55, "under": 1, "subnormal": 1,
                     "round": 1, "carry": 1, "assemble": 1, "encode": 1,
                     "invalid": 1, "overflow": 1},
    "f64_add_word": {"entry": 1, "finite": 1, "invalid": 1},
    "load_word64": {"entry": 1},
    "stopping_predicate_word": {"entry": 1, "outer": 1, "compare": 1, "internal": 1},
    "first_stopping_threshold_rn64": {
        "entry": 1, "load": 1, "integer_domain": 1, "magnitude_domain": 1, "endpoint": 1,
        "loop": 64, "query_guard": 63, "middle": 63, "update": 63,
        "success": 1, "extent": 1, "nonfinite": 1, "domain": 1, "internal": 1,
    },
}


def source_blocks(raw):
    functions = {}
    function = block = None
    for line in raw.decode("utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("hia-asm."):
            continue
        if text.startswith("fn "):
            name = text.split("(", 1)[0][3:]
            if name in functions:
                raise ValueError("duplicate function")
            functions[name] = {}
            function, block = name, None
        elif text.startswith("block "):
            name = text.split("(", 1)[0][6:]
            if function is None or name in functions[function]:
                raise ValueError("block identity")
            functions[function][name] = {"ops": 0, "terms": 0, "calls": []}
            block = name
        elif text == "end":
            function = block = None
        else:
            if function is None or block is None:
                raise ValueError("instruction outside block")
            row = functions[function][block]
            if text.startswith(("branch ", "jump ", "ret(")):
                row["terms"] += 1
            elif " = " in text:
                row["ops"] += 1
                if " = call(" in text:
                    match = re.search(r"\{.*\}$", text)
                    if match is None:
                        raise ValueError("call attributes")
                    row["calls"].append(json.loads(match.group())["function"])
            else:
                raise ValueError("unrecognized source line")
    if set(functions) != set(VISITS):
        raise ValueError("fixed function graph changed")
    for name, blocks in functions.items():
        if set(blocks) != set(VISITS[name]) or any(row["terms"] != 1 for row in blocks.values()):
            raise ValueError("fixed block graph changed")
    return functions


def static_bound(raw):
    functions = source_blocks(raw)
    computed, stack = {}, set()
    def bound(name):
        if name in computed:
            return computed[name]
        if name in stack or name not in functions:
            raise ValueError("recursive or unknown callee")
        stack.add(name)
        total, detail, depth = 1, {}, 1
        for label, row in functions[name].items():
            callees = [bound(callee) for callee in row["calls"]]
            ticks = row["ops"] + row["terms"] + sum(c["tick_upper"] for c in callees)
            visits = VISITS[name][label]
            total += visits * ticks
            depth = max([depth] + [1 + c["max_call_depth"] for c in callees])
            detail[label] = {**row, "maximum_visits": visits,
                             "ticks_including_calls_per_visit": ticks,
                             "contribution": visits * ticks}
        stack.remove(name)
        computed[name] = {"tick_upper": total, "max_call_depth": depth, "blocks": detail}
        return computed[name]
    top = bound("first_stopping_threshold_rn64")
    if top["tick_upper"] >= 10000000 or top["max_call_depth"] != 5:
        raise ValueError("default Core limit not proved sufficient")
    return {
        "schema": "hepta.stopping-threshold.source-static-bound.v1",
        "source_bytes": len(raw), "source_sha256": hashlib.sha256(raw).hexdigest(),
        "functions": computed,
        "single_invocation_tick_upper": top["tick_upper"],
        "default_core_step_limit": 10000000, "maximum_call_depth": 5,
        "outer_midpoint_iterations_upper": 63, "predicate_queries_upper": 64,
        "rn_additions_upper": 128, "round_pack_left_steps_per_call_upper": 55,
        "input_word_loads_upper": 5, "output_byte_stores_upper": 16,
        "valid_external_buffer_bytes": 56, "maximum_menu_external_buffer_bytes": 57,
        "internal_owner_allocation_instructions": 0,
        "semantics": "one call-entry tick, one per op, one per block terminator",
        "scope": "entry-reachable domain and loop invariants in PROOF_AND_SCOPE.zh.md",
        "case_oracle_or_vm_executed": False, "wall_time_completion_proved": False,
    }


if __name__ == "__main__":
    root = Path(__file__).parent
    value = static_bound((root / "STOPPING_THRESHOLD.hia").read_bytes())
    with (root / "STATIC_BOUND.json").open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
