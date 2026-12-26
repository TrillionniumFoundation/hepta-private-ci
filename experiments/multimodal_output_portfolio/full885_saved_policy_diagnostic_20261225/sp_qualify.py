"""Sixteen fixed pure groups, one mock return, zero original model/data calls."""
import math
from pathlib import Path
import struct
import time
from sp_contract import INTERNAL, ALL_PATHS
from sp_evaluate import ce, aggregate
from sp_io import write
from sp_journal import Journal, read_journal, typed
from sp_tables import (corner_tables, deterministic_tables, policy_for, rational_corner,
                       collision_groups, conflicts, current_conflicts, select, admit_table)
from sp_words import history, numerical_key, raw_words, scalar

def qualify(journal, output):
    cases = []
    def case(name, operation, predicate):
        journal.event("before_pure_case", {"name": name})
        result = operation()
        journal.event("returned_pure_case", {"name": name, "return": result})
        if not predicate(result):
            raise AssertionError("Pure qualification failed: " + name)
        cases.append({"name": name, "passed": True})
    def refusal(operation):
        try:
            result = operation()
        except (ValueError, TypeError) as error:
            return {"refused": True, "error": repr(error)}
        return {"refused": False, "unexpected_return": result}
    case("deterministic19", lambda: deterministic_tables(),
         lambda x: len(x) == len(set(x)) == 19 and x[0] == (0, 0, 0, 0, 0)
                   and all(sum(t[0] == a for t in x) == 9 for a in (1, 2)))
    case("corner243_ordinals", lambda: corner_tables(),
         lambda x: len(x) == len(set(x)) == 243 and x[0] == (0,) * 5 and x[-1] == (2,) * 5
                   and x[81] == (1, 0, 0, 0, 0))
    case("exact_floor_rows", lambda: [tuple(str(x) for x in rational_corner(a)) for a in range(3)],
         lambda x: x == [("7/8", "1/16", "1/16"), ("1/16", "7/8", "1/16"),
                          ("1/16", "1/16", "7/8")])
    def signature(table):
        if table[0] == 0:
            return (0,)
        start = 1 if table[0] == 1 else 3
        return (table[0], table[start], table[start + 1])
    case("nofloor_reachable_quotient", lambda: {
        "all_signatures": sorted(set(signature(x) for x in corner_tables())),
        "nineteen": sorted(signature(x) for x in deterministic_tables())},
         lambda x: x["all_signatures"] == x["nineteen"] and len(x["all_signatures"]) == 19)
    case("full_paths_and_costs", lambda: {"nodes": len(ALL_PATHS), "internal": len(INTERNAL),
        "static": 3, "dynamic": [4 + 18 * d for d in range(3)]},
         lambda x: x == {"nodes": 21, "internal": 5, "static": 3, "dynamic": [4, 22, 40]})
    def contexts():
        result = []
        for c in range(2):
            internal = [{"history": p, "actor_key": f"{c * 5 + i + 1:0240x}",
                         "state_key": f"{c * 5 + i + 1:06400x}"}
                        for i, p in enumerate(INTERNAL)]
            result.append({"context": c, "internal": internal,
                "nodes": {p: {"policy_words": "original"} for p in INTERNAL}})
        return result
    def actor_conflict():
        x = contexts()
        x[1]["internal"][1]["actor_key"] = x[0]["internal"][0]["actor_key"]
        return conflicts((0, 1, 0, 0, 0), collision_groups(x))
    case("same_actor_information", actor_conflict,
         lambda x: len(x) == 1 and x[0]["kind"] == "actor15")
    def physical_only():
        x = contexts()
        x[1]["internal"][1]["state_key"] = x[0]["internal"][0]["state_key"]
        groups = collision_groups(x)
        return {"raw_groups": len(groups["full400_only"]), "rejected": conflicts((0, 1, 0, 0, 0), groups)}
    case("public_clock_or_encoded_information", physical_only,
         lambda x: x == {"raw_groups": 1, "rejected": []})
    def current_conflict():
        x = contexts()
        x[1]["internal"][1]["actor_key"] = x[0]["internal"][0]["actor_key"]
        x[1]["nodes"][INTERNAL[1]]["policy_words"] = "different"
        return current_conflicts(x, collision_groups(x))
    case("current_actor_conflict", current_conflict, lambda x: len(x) == 1)
    case("signed_zero_information", lambda: {
        "same": numerical_key((0., -0.)) == numerical_key((-0., 0.)),
        "originals_differ": struct.pack("<d", 0.) != struct.pack("<d", -0.)},
         lambda x: x == {"same": True, "originals_differ": True})
    menu = [{"index": 0, "ndu": .5, "ce": .5, "information_valid": True},
            {"index": 1, "ndu": .8, "ce": .4999999999999, "information_valid": True},
            {"index": 2, "ndu": .6, "ce": .5, "information_valid": False},
            {"index": 3, "ndu": .55, "ce": .5, "information_valid": True},
            {"index": 4, "ndu": .55, "ce": .51, "information_valid": True}]
    case("strict_CE_gate_and_NDU_ordinal", lambda: select(menu, .5), lambda x: x["index"] == 3)
    case("baseline_tie", lambda: select([menu[0], dict(menu[0], index=1)], .5),
         lambda x: x["index"] == 0)
    case("constant_CE", lambda: ce((-math.log(2),) * 2, (.5, .5)),
         lambda x: abs(x - .5) < 1e-15)
    case("zero_mass_is_absent", lambda: ce((0., -math.inf, -math.inf), (.25, 100., -100.)),
         lambda x: x == .25)
    invalid = [
        lambda: admit_table((True, 0, 0, 0, 0)), lambda: admit_table((0,) * 4),
        lambda: policy_for((0,) * 5, 1), lambda: history([[0, 1]]),
        lambda: history([[1, True]]), lambda: raw_words("00", 1),
        lambda: raw_words(struct.pack("<d", math.nan).hex(), 1),
        lambda: scalar({"ieee754_le_hex": struct.pack("<d", .5).hex(), "float_hex": "0x0.0p+0", "display": .5}),
        lambda: ce((-math.inf,), (0.,)), lambda: select([], .5)]
    case("ten_input_refusals", lambda: [refusal(x) for x in invalid],
         lambda x: len(x) == 10 and all(y["refused"] for y in x))
    def retained_nonfinite():
        fixture = Journal(Path(output) / "mock_return" / "journal",
                          {"fixture_only": True}, 4 << 20, time.monotonic() + 10)
        value = fixture.call("pure_callback", {"mock_not_kernel": True}, lambda: math.nan)
        rejected = not math.isfinite(value)
        errors = fixture.close("MOCK_EXPECTED_NONFINITE")
        records, last = read_journal(fixture.root)
        returned = [x for x in records if x["tag"] == "returned_call"]
        return {"rejected_after_retention": rejected, "close_errors": errors,
                "complete_returns": len(returned), "last_sha256": last,
                "raw_return": returned[0]["data"]["return"],
                "actual_weighted_kernel_calls": 0}
    case("mock_return_before_finite_check", retained_nonfinite,
         lambda x: x["rejected_after_retention"] and not x["close_errors"] and x["complete_returns"] == 1
                   and x["raw_return"]["hex"] == "nan" and x["actual_weighted_kernel_calls"] == 0)
    def malformed_prefix():
        root = Path(output) / "malformed_journal"
        root.mkdir()
        write(root / "events_0000.jsonl", b'{"sequence":1')
        return refusal(lambda: read_journal(root))
    case("partial_prefix_refusal", malformed_prefix, lambda x: x["refused"])
    return {"passed": True, "role": "qualify", "pure_case_groups": 16, "cases": cases,
            "input_refusals": 10, "synthetic_callback_returns": 1, "actual_coefficient_map_calls": 0,
            "actual_implicit_bernoulli_calls": 0, "model_calls": 0, "original_data_reads": 0}
