"""Static bound over the frozen official canonical CFG; no Core execution."""
import hashlib
import json

CANONICAL_SHA256 = "59e09865013b15fe42b765cde50be47c23dc26b307be45e21040069d86b3cde4"
CANONICAL_BYTES = 171076
# Each unlisted block has at most one visit per function invocation. These
# finite bounds are justified individually in PANEL_AND_COST_PROOF_R0_ZH.md.
MULTIPLE_VISITS = {
    "act_zero_test": {"scan": 13, "word": 12},
    "act_from_small": {"loop": 9, "word": 8},
    "act_increment": {"loop": 13, "word": 12},
    "act_shift_left": {"loop": 9, "word": 8},
    "act_divide_small": {"loop": 14, "word": 13},
    "act_product": {"columns": 25, "range": 24, "diagonal": 168, "term": 144,
                    "store": 24, "checked_41": 24},
    "act_log_magnitude": {
        "loop": 10, "checked_38": 10, "checked_47": 10, "checked_52": 10,
        "checked_61": 10, "round_term": 10, "checked_66": 10, "add_terms": 10,
        "checked_71": 10, "checked_76": 10, "powers": 9,
        "checked_83": 9, "checked_88": 9},
    "act_bracket": {"divide": 17, "trial": 16, "checked_73": 16,
                    "subtract": 16, "checked_84": 16},
    "act_round_endpoint": {"dropped": 8, "drop_word": 7,
                           "copy": 9, "copy_word": 8},
    "d5_copy": {"loop": 17, "digit": 16},
    "d5_compare": {"loop": 17, "digit": 16},
    "d5_multiply_small": {"loop": 15, "column": 14, "store": 12,
                          "overflow_column": 2},
    "d5_add": {"loop": 13, "digit": 12},
    "d5_subtract": {"loop": 17, "digit": 16},
}
EXPECTED_ORDER = (
    "f0", "act_core", "act_zero_test", "act_from_small", "act_increment",
    "act_shift_left", "act_divide_small", "act_product", "act_qproduct",
    "act_initial_ratio", "act_log_magnitude", "act_bracket", "act_difference",
    "act_round_endpoint", "act_ordered", "act_publish", "d5_zero", "d5_copy",
    "d5_get", "d5_compare", "d5_multiply_small", "d5_add", "d5_subtract")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def analyze(raw):
    need(type(raw) is bytes and len(raw) == CANONICAL_BYTES
         and hashlib.sha256(raw).hexdigest() == CANONICAL_SHA256,
         "actual official canonical identity")
    program = json.loads(raw)
    need(program["schema"] == "hepta.hia.program.v9"
         and program["module"] == "fee_aware_act_r1", "canonical module")
    functions = program["functions"]
    need(tuple(f["name"] for f in functions) == EXPECTED_ORDER,
         "all 23 functions in frozen order")
    table = {}
    all_blocks, all_ops = 0, 0
    for fn in functions:
        name = fn["name"]
        ids = [b["id"] for b in fn["blocks"]]
        need(len(ids) == len(set(ids)), "unique canonical block ids")
        overrides = MULTIPLE_VISITS.get(name, {})
        need(set(overrides) <= set(ids), "every hand-proved bound maps to an actual block")
        blocks, calls = [], {}
        for block in fn["blocks"]:
            bid = block["id"]
            visits = overrides.get(bid, 1)
            local_cost = len(block["ops"])+1
            callee_list = []
            for op in block["ops"]:
                if op["op"] == "call":
                    callee = op["attrs"]["function"]
                    need(callee in EXPECTED_ORDER, "closed call graph")
                    callee_list.append(callee)
                    calls[callee] = calls.get(callee, 0)+visits
            blocks.append({"id": bid, "visits_per_invocation_upper": visits,
                           "operations_and_terminator": local_cost,
                           "primitive_visit_upper": visits*local_cost,
                           "callee_sites": callee_list})
        table[name] = {"blocks": blocks, "callee_invocations_upper": calls,
                       "local_primitive_visits_upper": sum(b["primitive_visit_upper"] for b in blocks)}
        all_blocks += len(fn["blocks"])
        all_ops += sum(len(b["ops"])+1 for b in fn["blocks"])
    need((len(functions), all_blocks, all_ops) == (23, 173, 1253),
         "complete canonical graph count")
    active, memo = set(), {}
    def expand(name):
        need(name not in active, "no recursive calls in candidate")
        if name in memo:
            return memo[name]
        active.add(name)
        own = table[name]
        counts = {name: 1}
        total = own["local_primitive_visits_upper"]
        depth = 1
        for callee, multiplicity in own["callee_invocations_upper"].items():
            child = expand(callee)
            total += multiplicity*child["primitive_visits_upper"]
            depth = max(depth, 1+child["call_depth_upper"])
            for key, count in child["function_invocations_upper"].items():
                counts[key] = counts.get(key, 0)+multiplicity*count
        answer = {"primitive_visits_upper": total, "call_depth_upper": depth,
                  "function_invocations_upper": counts}
        active.remove(name)
        memo[name] = answer
        return answer
    root = expand("f0")
    need(set(root["function_invocations_upper"]) == set(EXPECTED_ORDER),
         "all internal helpers covered from the sole public entry")
    total_blocks = sum(root["function_invocations_upper"][name]
                       * sum(b["visits_per_invocation_upper"] for b in table[name]["blocks"])
                       for name in table)
    return {"schema": "fee-act.static-cfg-cost-bound.r0",
            "canonical_sha256": CANONICAL_SHA256,
            "graph": {"functions": 23, "blocks": 173, "ops_and_terminators": 1253},
            "per_function": table, "entry_bound": root,
            "all_basic_block_visits_upper": total_blocks,
            "limb_scalar_products_tighter_bound": 7782,
            "limb_scalar_products_formula": "40*144 + 4*48 + 5*30 + 40*42",
            "private_owned_heap_bytes_per_Core_call": 4096,
            "dynamic_Core_executions": 0, "VM_calls": 0, "native_calls": 0,
            "scope": "Conservative source-CFG primitive-visit bound, not x86 steps, runtime latency or backend proof."}
