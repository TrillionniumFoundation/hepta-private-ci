"""Strict native value objects. Parsing is not evidence that a binary was run."""
from dataclasses import dataclass
from fractions import Fraction
import math
import re
import struct

from .conditional_graph import FrozenGroup
from .conditional_law import SCALE
from .portfolio_catalog import PRICE_SPEC
from .return_contract import digest

NUMBER = re.compile(r"-?[0-9]\.[0-9]{17}e[+-]?[0-9]{1,3}")


def require(value, message):
    if not value:
        raise ValueError(message)


def integer(word):
    require(re.fullmatch(r"0|[1-9][0-9]*", word) is not None, "canonical output integer")
    return int(word)


def number(word):
    require(NUMBER.fullmatch(word) is not None, "qualified native endpoint spelling")
    value = float(word)
    require(math.isfinite(value), "finite native endpoint")
    return value


def fraction(value):
    return Fraction.from_float(value)


def outward(value, upper):
    result = float(value)
    if (fraction(result) < value) if upper else (fraction(result) > value):
        result = math.nextafter(result, math.inf if upper else -math.inf)
    return result


def bits(value):
    return struct.pack(">d", value).hex()


@dataclass(frozen=True)
class GroupValue:
    input_sha256: str
    output_sha256: str
    plan_intervals: tuple
    states: tuple
    native_work: int
    native_root_gap: float


def parse_group(raw, group):
    import hashlib
    require(type(group) is FrozenGroup and type(raw) is bytes, "bounded result types")
    require(0 < len(raw) <= 8_388_608 and raw.endswith(b"\n")
            and not raw.endswith(b"\n\n"), "complete result framing")
    rows = iter(line.split("\t") for line in raw.decode("ascii")[:-1].split("\n"))

    def take(tag, size):
        row = next(rows)
        require(len(row) == size and row[0] == tag, "record " + tag)
        return row[1:]

    take("HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1", 1)
    require(take("BIND", 5) == list(group.bindings), "all four real binding fields")
    require(take("INPUT", 2) == [group.input_sha256], "actual native input SHA")
    require(take("PROFILE", 7) == list(group.profile_words), "exact profile F64 words")
    counts = [max(group.layers) + 1, len(group.layers), sum(map(len, group.actions)),
              sum(len(law) for row in group.actions for _, law in row)]
    require(list(map(integer, take("COUNTS", 5))) == counts, "full graph counts")
    root_row = take("ROOT", 8)
    require(integer(root_row[0]) == 0, "initial state zero")
    root = tuple(map(number, root_row[1:5]))
    gap, work = number(root_row[5]), integer(root_row[6])
    require(0 <= gap <= 4 and 0 < work <= 10_000_000, "unchanged native hard work bound")
    require(take("AUTHORITY", 2) == ["DENY_ALL"], "no native execution authority")
    states, root_actions = [], []
    for state, edges in enumerate(group.actions):
        row = take("STATE", 8)
        require([integer(row[0]), integer(row[1])] == [state, group.layers[state]], "state order")
        choice = None if row[2] == "-" else integer(row[2])
        interval = tuple(map(number, row[3:]))
        require(all(-4 <= interval[k] <= interval[k+1] <= 0 for k in (0, 2))
                and interval[1] >= interval[2], "ordered optimal/policy value intervals")
        current = []
        for action in range(len(edges)):
            row = take("ACTION", 5)
            require([integer(row[0]), integer(row[1])] == [state, action], "action order")
            pair = tuple(map(number, row[2:]))
            require(-4 <= pair[0] <= pair[1] <= 0, "bounded action interval")
            current.append(pair)
        if edges:
            best = max(range(len(edges)), key=lambda a: current[a][0])
            require(choice == best and interval[:2] == (current[best][0], max(x[1] for x in current)),
                    "maximum lower and first tie; both optimal endpoints")
        else:
            true = Fraction(group.terminal[state], SCALE)
            require(choice is None and interval[:2] == interval[2:]
                    and fraction(interval[0]) <= true <= fraction(interval[1]), "exact leaf ticks enclosed")
        if state == 0:
            root_actions = current
        states.append(interval)
    require(next(rows, None) is None and states[0] == root, "no missing/trailing states")
    require(fraction(gap) >= max(Fraction(0), fraction(root[1]) - fraction(root[2])),
            "root gap covers exact difference of decoded F64 endpoints")
    return GroupValue(group.input_sha256, hashlib.sha256(raw).hexdigest(),
                      tuple(zip(group.plan_keys, root_actions)), tuple(states), work, gap)


def select_values(plans, groups):
    """Catalog-optimal only for this estimated law, not true unknown dynamics."""
    all_values = {key: pair for group in groups for key, pair in group.plan_intervals}
    if len(all_values) != len(plans) or set(all_values) != {p["key"] for p in plans}:
        raise ValueError("every feasible plan evaluated exactly once")
    chosen = max(plans, key=lambda p: all_values[p["key"]][0])
    lower, upper = all_values[chosen["key"]]
    gap = max(fraction(pair[1]) for pair in all_values.values()) - fraction(lower)
    # Downward terminal quantization is one-sided; true model values add at most 1/SCALE.
    estimated_model_gap = max(Fraction(0), gap) + Fraction(1, SCALE)
    if estimated_model_gap > fraction(1e-8):
        raise ValueError("catalog precision gate, including terminal quantization")
    work = sum(group.native_work for group in groups)
    setup_ticks = (PRICE_SPEC["selector_fixed_ticks"] + work * PRICE_SPEC["native_tick_price"] +
                   (PRICE_SPEC["selector_reservations"] + PRICE_SPEC["setup_coordinator_operations"]) *
                   PRICE_SPEC["owner_operation_ticks"])
    fee = Fraction(setup_ticks, SCALE)
    generation = (fraction(lower), fraction(upper) + Fraction(1, SCALE))
    argument = (generation[0] - fee, generation[1] - fee)
    return {
        "schema": "hepta.conditional-catalog-value.v1", "authority": "DENY_ALL",
        "selected_key": chosen["key"], "selected_plan": chosen,
        "catalog_generation_intervals_f64_bits": {
            key: [bits(pair[0]), bits(pair[1])] for key, pair in all_values.items()},
        "selected_generation_interval_f64_bits": [
            bits(outward(generation[0], False)), bits(outward(generation[1], True))],
        "estimated_catalog_regret_upper_f64_bits": bits(outward(estimated_model_gap, True)),
        "native_completed_work": work, "native_successful_calls": len(groups),
        "setup_fee_ticks": setup_ticks,
        "pre_common_outer_h_argument_interval_f64_bits": [
            bits(outward(argument[0], False)), bits(outward(argument[1], True))],
        "full_setup_ndu_value": None,
        "outer_h_is_strictly_increasing": True,
        "true_conditional_model_error_bound": None,
        "statistical_or_natural_global_optimality_claim": False,
        "native_evidence": [{"input_sha256": g.input_sha256, "output_sha256": g.output_sha256,
                             "work": g.native_work} for g in groups],
    }
