"""Count emitted source only. This is not a HIA parser, compiler, or interpreter."""
import hashlib
import json
from pathlib import Path
import re

VISITS = {
    "load_word64": {"entry": 1},
    "norm_load_mut64": {"entry": 1},
    "norm_store_mut64": {"entry": 1},
    "norm_square_add": {"entry": 1, "product": 1, "digits": 133,
                        "digit": 132, "add_digit": 132, "carry_check": 1,
                        "internal": 1, "done": 1},
    "exact_norm159_ball": {"entry": 1, "finite_loop": 161, "finite_word": 160,
                           "radius": 1, "clear": 265, "clear_word": 264,
                           "sum": 161, "square": 160, "compare": 133,
                           "compare_word": 132, "write_result": 1,
                           "extent": 1, "nonfinite": 1, "radius_domain": 1,
                           "error": 1},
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
                raise ValueError("unsupported source line")
    if set(functions) != set(VISITS):
        raise ValueError("fixed function menu changed")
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
        total, detail, depth = 1, {}, 1  # _Machine.invoke call-entry tick.
        for label, row in functions[name].items():
            callees = [bound(callee) for callee in row["calls"]]
            ticks = row["ops"] + row["terms"] + sum(x["tick_upper"] for x in callees)
            visits = VISITS[name][label]
            total += visits * ticks
            depth = max([depth] + [1 + x["max_call_depth"] for x in callees])
            detail[label] = {**row, "maximum_visits": visits,
                             "ticks_including_calls_per_visit": ticks,
                             "contribution": visits * ticks}
        stack.remove(name)
        computed[name] = {"tick_upper": total, "max_call_depth": depth, "blocks": detail}
        return computed[name]
    top = bound("exact_norm159_ball")
    if top["tick_upper"] >= 10000000 or top["max_call_depth"] != 3:
        raise ValueError("default Core profile is not proved sufficient")
    return {"schema": "hepta.norm159.source-static-bound.v1",
            "source_bytes": len(raw), "source_sha256": hashlib.sha256(raw).hexdigest(),
            "functions": computed, "single_invocation_tick_upper": top["tick_upper"],
            "default_core_step_limit": 10000000, "maximum_call_depth": 3,
            "external_buffer_bytes": 3400, "internal_owner_allocation_instructions": 0,
            "data_dependent_square_calls_upper": 160,
            "nonzero_square_limb_iterations_upper": 21120,
            "case_oracle_or_vm_executed": False,
            "semantics": "one call-entry tick, one tick per op, one per block terminator",
            "scope": "entry-reachable loop and integer invariants in PROOF_AND_SCOPE.zh.md",
            "wall_time_completion_proved": False}


if __name__ == "__main__":
    root = Path(__file__).parent
    result = static_bound((root / "NORM159.hia").read_bytes())
    with (root / "STATIC_BOUND.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
