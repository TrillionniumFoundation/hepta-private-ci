"""Independent emitted-text counts, not an HIA compiler/interpreter or oracle."""
import hashlib
import json
from pathlib import Path
import re

VISITS = {
    "apply_bias3_with_exact_radius": {"entry":1,"match_loop":5,"match_word":4,"finite_source":4,"pair_loop":4,"pair_word":3,"distance":1,"budget":1,"write_loop":4,"write_word":3,"done":1,"nonfinite":1,"extent":1,"stale":1,"outside":1,"distance_error":1},
    "load_word64": {"entry": 1},
    "distance_load_mut64": {"entry": 1},
    "distance_store_mut64": {"entry": 1},
    "distance_product_add": {"entry": 1, "product": 1, "digits": 133, "digit": 132,
                             "add_digit": 132, "carry_check": 1, "internal": 1, "done": 1},
    "exact_bias3_distance_ball": {"entry": 1, "finite_loop": 8, "finite_word": 7, "radius": 1,
        "clear": 397, "clear_word": 396, "pair_loop": 4, "pair_load": 3,
        "new_square": 3, "cross_term": 3, "radius_square": 1,
        "subtract": 133, "subtract_word": 132, "subtract_digit": 132, "borrow_check": 1,
        "compare": 133, "compare_word": 132, "write_result": 1,
        "extent": 1, "nonfinite": 1, "radius_domain": 1, "internal": 1, "error": 1},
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
                             "ticks_including_calls_per_visit": ticks, "contribution": visits * ticks}
        stack.remove(name)
        computed[name] = {"tick_upper": total, "max_call_depth": depth, "blocks": detail}
        return computed[name]
    top = bound("apply_bias3_with_exact_radius")
    if top["tick_upper"] >= 10000000 or top["max_call_depth"] != 4:
        raise ValueError("default Core budget not proved sufficient")
    return {"schema": "hepta.bias3-patch.source-static-bound.v1",
            "source_bytes": len(raw), "source_sha256": hashlib.sha256(raw).hexdigest(),
            "functions": computed, "single_invocation_tick_upper": top["tick_upper"],
            "default_core_step_limit": 10000000, "maximum_call_depth": 4,
            "external_buffer_bytes": 3296, "internal_owner_allocation_instructions": 0,
            "product_helper_calls_upper": 10, "mantissa_partial_products_upper": 40,
            "nonzero_product_limb_iterations_upper": 1320,
            "subtraction_limb_iterations_upper": 132, "comparison_limb_iterations_upper": 132,
            "semantics": "one call-entry tick, one tick per op, one per block terminator",
            "scope": "entry-reachable loop/integer invariants in PROOF_AND_SCOPE.zh.md",
            "case_oracle_or_vm_executed": False, "wall_time_completion_proved": False}


if __name__ == "__main__":
    root = Path(__file__).parent
    result = static_bound((root / "BIAS3_PATCH.hia").read_bytes())
    with (root / "STATIC_BOUND.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
