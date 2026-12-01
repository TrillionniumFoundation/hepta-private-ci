"""DRAFT independent exact recursion for two frozen public six-tick laws.
No imports from the native math, fixture encoder, Oracle, or NumPy.
Not executed. A future ordinary owner supplies bounded checkpoint/emit hooks.
"""
from copy import deepcopy
from fractions import Fraction

A = "grid_complete_33"
B = "nongrid_weighted_alias_complete"
EPSILON = Fraction(1, 1 << 60)
POSITIVE = frozenset(tuple(range(16, 31)) + (32,))


def packed(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): packed(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [packed(v) for v in value]
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError("REFERENCE_UNSERIALIZABLE_TYPE")


def public_parameters(name):
    """Independently stated constants, not imported from the byte generator."""
    if name == A:
        return {
            "duration_half_units": (1, 2, 3, 1, 2, 3),
            "delay": (1, 2, 1, 2, 1, 1),
            "reliability": tuple(map(Fraction, ("1/2", "3/4", "1", "3/4", "1/2", "1"))),
            "read_grid_units": (1, 2, 1, 3, 2, 1),
            "confusion": ((Fraction(3, 4), Fraction(1, 4)),
                          (Fraction(1, 4), Fraction(3, 4))),
            "root_mass": [Fraction(1, 64)] * 32 + [Fraction(1, 2)],
        }
    if name == B:
        return {
            "duration_half_units": (2, 2, 2, 2, 2, 2),
            "delay": (1, 2, 1, 2, 1, 2),
            "reliability": tuple(map(Fraction, ("1", "1/2", "1", "1/2", "1", "1"))),
            "read_kind": ("large2", "tiny", "zero", "tiny", "large1", "tiny"),
            "confusion": ((Fraction(1), Fraction(0)), (Fraction(0), Fraction(1))),
            "root_mass": [Fraction(1, 2)] + [Fraction(0)] * 31 + [Fraction(1, 4)],
        }
    raise ValueError("UNDECLARED_REFERENCE_CASE")


def initial_controller(name):
    return {
        "tick": 0, "budget": 3, "broken": False, "pending": None,
        "last_symbol": 0, "last_reliability": Fraction(1, 2),
        "elapsed": Fraction(0), "charges": Fraction(0),
        "terminal": False, "submitted": None, "history": [],
        # An independent finite fee automaton, not a native fee word.
        "fee_state": ("grid", 0) if name == A else ("small", 0),
    }


def legal(c, params):
    t = c["tick"]
    return (
        True, t < 6,
        t < 6 and c["budget"] > 0 and not c["broken"]
        and c["pending"] is None and t + params["delay"][t] <= 6,
        t < 6 and c["broken"], True, True,
    )


class ReferenceRun:
    """One invocation; prefix remains externally readable on every exception.

    checkpoint(stage, small_record) must observe the future owner's budget.
    emit(tag, packed_record) must retain its exact bytes before returning.
    Neither hook may inspect candidate values to choose reference work.
    """

    def __init__(self, case_name, *, checkpoint, emit, operation_cap=5_000_000,
                 node_cap=1317, fraction_component_bits=512):
        if operation_cap <= 0 or node_cap <= 0 or fraction_component_bits <= 0:
            raise ValueError("REFERENCE_LIMITS")
        self.name = case_name
        self.params = public_parameters(case_name)
        self.checkpoint = checkpoint
        self.emit = emit
        self.operation_cap = operation_cap
        self.node_cap = node_cap
        self.fraction_component_bits = fraction_component_bits
        self.prefix = {
            "started": False, "complete": False, "rejected_reentry": False,
            "case": case_name, "phase": "AUTHORED", "nodes": [],
            "current_node": None, "last_operation": None, "pending_event": None,
            "error": None, "secondary_emit_error": None,
            "work": {
                "exact_attempted": 0, "exact_returned": 0,
                "nodes_attempted": 0, "nodes_returned": 0,
                "branches_attempted": 0, "branches_returned": 0,
                "fee_recipes": 0, "sparse_advances": 0, "terminal_forecast_advances": 0,
                "checkpoints_attempted": 0, "checkpoints_returned": 0,
                "events_attempted": 0, "events_returned": 0,
            },
        }

    def check(self, stage):
        w = self.prefix["work"]
        w["checkpoints_attempted"] += 1
        self.prefix["phase"] = stage
        self.checkpoint(stage, {
            "case": self.name, "current_node": self.prefix["current_node"],
            "work": dict(w), "pending_operation": packed(self.prefix["last_operation"]),
        })
        w["checkpoints_returned"] += 1

    def event(self, tag, value):
        w = self.prefix["work"]
        w["events_attempted"] += 1
        self.prefix["pending_event"] = {"tag": tag, "value": packed(value)}
        self.emit(tag, self.prefix["pending_event"]["value"])
        w["events_returned"] += 1
        self.prefix["pending_event"] = None

    def op(self, operator, left, right):
        w = self.prefix["work"]
        w["exact_attempted"] += 1
        record = {"index": w["exact_attempted"], "operator": operator,
                  "left": left, "right": right, "returned": None}
        self.prefix["last_operation"] = record
        if w["exact_attempted"] > self.operation_cap:
            raise RuntimeError("REFERENCE_OPERATION_CAP")
        if operator == "add":
            result = left + right
        elif operator == "subtract":
            result = left - right
        elif operator == "multiply":
            result = left * right
        elif operator == "compare":
            result = (left > right) - (left < right)
        else:
            raise ValueError("REFERENCE_OPERATOR")
        record["returned"] = result
        # The arithmetic already returned, even if its post-return size gate fails.
        # Preserve that cost and actual result in the failure prefix.
        w["exact_returned"] += 1
        if isinstance(result, Fraction):
            if (abs(result.numerator).bit_length() > self.fraction_component_bits
                    or result.denominator.bit_length() > self.fraction_component_bits):
                raise RuntimeError("REFERENCE_RETURNED_FRACTION_CAP")
        if w["exact_attempted"] % 64 == 0:
            self.check("REFERENCE_EXACT_BLOCK")
        return result

    def advance(self, mass, tick, *, forecast=False, retained=None):
        """Source rows distribute into destination bins; no native matrix read."""
        w = self.prefix["work"]
        w["sparse_advances"] += 1
        if forecast:
            w["terminal_forecast_advances"] += 1
        result = [Fraction(0) for _ in range(33)]
        if retained is not None:
            retained["current_sparse_output"] = result
            retained["current_sparse_tick"] = tick
        for source in range(33):
            if retained is not None:
                retained["current_sparse_source"] = source
            if self.name == A:
                shift = (1, 2, 3, 1, 2, 3)[tick]
                destinations = (((source + shift) % 33, Fraction(1, 2)),
                                ((source + shift + 1) % 33, Fraction(1, 2)))
            else:
                dest = 32 - source if tick in (1, 3) and source in (0, 32) else source
                factor = Fraction((1 << 40) - 1, 1 << 40) if tick == 0 and source == 0 else Fraction(1)
                destinations = ((dest, factor),)
            for dest, factor in destinations:
                product = self.op("multiply", mass[source], factor)
                if retained is not None:
                    retained["current_sparse_product"] = product
                    retained["current_sparse_destination"] = dest
                result[dest] = self.op("add", result[dest], product)
        self.check("REFERENCE_ADVANCE_RETURNED")
        return result

    def fee(self, c, action):
        """Independent closed integer fee table; no RN oracle or host floats."""
        self.prefix["work"]["fee_recipes"] += 1
        t = c["tick"]
        if self.name == A:
            tag, count = c["fee_state"]
            if tag != "grid":
                raise ValueError("REFERENCE_GRID_FEE_STATE")
            extra_units = (self.params["read_grid_units"][t] if action == 2
                           else 2 if action == 3 else 0)
            latency_units = self.params["duration_half_units"][t]
            after_extra = Fraction(count + extra_units, 64)
            new_count = count + extra_units + latency_units
            fee_value = Fraction(extra_units + latency_units, 64)
            after_charges = Fraction(new_count, 64)
            new_code = ("grid", new_count)
            latency_product = Fraction(latency_units, 64)
            extra_value = Fraction(extra_units, 64)
        else:
            tag, count = c["fee_state"]
            kind = self.params["read_kind"][t] if action == 2 else "tiny" if action == 3 else "zero"
            if tag not in ("small", "large") or count < 0:
                raise ValueError("REFERENCE_NONGRID_FEE_STATE")
            if tag == "small" and count > 6:
                raise ValueError("REFERENCE_TINY_COUNT")
            if tag == "large" and count not in (1, 2, 3):
                raise ValueError("REFERENCE_HALF_UNIT_COUNT")
            if kind.startswith("large"):
                amount = 1 if kind == "large1" else 2
                new_code = ("large", amount if tag == "small" else count + amount)
                fee_value = Fraction(amount, 2)
                extra_value = fee_value
            elif kind == "tiny":
                new_code = ("small", count + 1) if tag == "small" else (tag, count)
                fee_value = EPSILON if tag == "small" else Fraction(0)
                extra_value = EPSILON
            else:
                new_code = (tag, count)
                fee_value = Fraction(0)
                extra_value = Fraction(0)
            after_charges = (Fraction(new_code[1], 1 << 60) if new_code[0] == "small"
                             else Fraction(new_code[1], 2))
            after_extra = after_charges
            latency_product = Fraction(0)
        after_elapsed = self.op("add", c["elapsed"], Fraction(self.params["duration_half_units"][t], 2))
        returned = {
            "recipe": {
                "old_charges": c["charges"], "old_elapsed": c["elapsed"],
                "extra": None if action == 1 else extra_value,
                "latency": Fraction(1, 32) if self.name == A else Fraction(0),
                "duration": Fraction(self.params["duration_half_units"][t], 2),
            },
            "trace": [after_extra, after_elapsed, latency_product, after_charges, fee_value],
            "fee_state": new_code,
        }
        return returned

    def successor(self, c, action, outcome, fee):
        d = deepcopy(c)
        t = c["tick"]
        if action == 2:
            d["budget"] -= 1
            d["pending"] = (t, t + self.params["delay"][t])
        elif action == 3:
            d["broken"] = False
        d["tick"] = t + 1
        d["elapsed"] = fee["trace"][1]
        d["charges"] = fee["trace"][3]
        d["fee_state"] = fee["fee_state"]
        if outcome != "NoDue":
            request = d["pending"]
            if request is None or request[1] != d["tick"]:
                raise ValueError("REFERENCE_COMPLETION_DUE")
            d["pending"] = None
            if outcome == "Failure":
                d["broken"] = True
            else:
                y = 0 if outcome == "Success0" else 1
                r = self.params["reliability"][d["tick"] - 1]
                d["history"].append({"source_tick": request[0], "observation_tick": d["tick"],
                                     "value": y, "reliability": r})
                d["last_symbol"] = 2 * y - 1
                d["last_reliability"] = r
        return d

    def child_chart(self, advanced, b, outcome, tick, branch):
        if outcome == "NoDue":
            branch["mass"] = list(advanced)
            branch["b"] = b
            return branch["mass"], b
        if outcome == "Failure":
            child_b = self.op("multiply", Fraction(1, 4), b)
            branch["b"] = child_b
            child = []
            branch["mass"] = child
            for value in advanced:
                child.append(self.op("multiply", Fraction(1, 4), value))
            return child, child_b
        y = 0 if outcome == "Success0" else 1
        r = self.params["reliability"][tick]
        confusion = self.params["confusion"]
        child = []
        branch["mass"] = child
        complement = self.op("subtract", Fraction(1), r)
        branch["emission_complement"] = complement
        child_b = Fraction(0)
        branch["b"] = child_b
        for i, value in enumerate(advanced):
            # Independent scalar mixture at this destination's class.
            mix0 = complement if i in POSITIVE else r
            mix1 = r if i in POSITIVE else complement
            e0 = self.op("multiply", mix0, confusion[0][y])
            e1 = self.op("multiply", mix1, confusion[1][y])
            emission = self.op("add", e0, e1)
            observed = self.op("multiply", value, emission)
            mapped = self.op("multiply", Fraction(3, 4), observed)
            child.append(mapped)
            child_b = self.op("add", child_b, mapped)
            branch["b"] = child_b
        return child, child_b

    def node(self, c, mass, b, path):
        w = self.prefix["work"]
        w["nodes_attempted"] += 1
        if w["nodes_attempted"] > self.node_cap:
            raise RuntimeError("REFERENCE_NODE_CAP")
        index = len(self.prefix["nodes"])
        record = {
            "index": index, "path": path, "controller": deepcopy(c),
            "mass": list(mass), "b": b, "legal": list(legal(c, self.params)),
            "forecast_mass": None, "positive_mass": None, "advanced": None,
            "q": [None] * 6, "continuations": [], "selected": None, "value": None,
            "complete": False, "phase": "terminal_forecast",
        }
        self.prefix["nodes"].append(record)
        self.prefix["current_node"] = index
        self.check("REFERENCE_NODE_STARTED")
        future = list(mass)
        record["forecast_mass"] = future
        for tick in range(c["tick"], 6):
            future = self.advance(future, tick, forecast=True, retained=record)
            record["forecast_mass"] = future
        positive = Fraction(0)
        for i in sorted(POSITIVE):
            positive = self.op("add", positive, future[i])
            record["positive_mass"] = positive
        twice = self.op("multiply", Fraction(2), positive)
        record["q"][0] = Fraction(0)
        record["q"][4] = self.op("subtract", b, twice)
        record["q"][5] = self.op("subtract", twice, b)
        if c["tick"] < 6:
            record["phase"] = "advance"
            advanced = self.advance(mass, c["tick"], retained=record)
            record["advanced"] = list(advanced)
            for action in (1, 2, 3):
                if not record["legal"][action]:
                    continue
                self.prefix["current_node"] = index
                record["phase"] = "continuation"
                fee = self.fee(c, action)
                continuation = {"action": action, "fee": fee, "branches": [],
                                "value": Fraction(0), "complete": False}
                record["continuations"].append(continuation)
                self.check("REFERENCE_FEE_RETURNED")
                pending = ((c["tick"], c["tick"] + self.params["delay"][c["tick"]])
                           if action == 2 else c["pending"])
                outcomes = ("Failure", "Success0", "Success1") if (
                    pending is not None and pending[1] == c["tick"] + 1) else ("NoDue",)
                value = Fraction(0)
                record["q"][action] = value
                for outcome in outcomes:
                    w["branches_attempted"] += 1
                    branch = {"outcome": outcome, "mass": [], "b": None, "child": None,
                              "child_value": None, "fee_times_b": None,
                              "charged": None, "cumulative": None, "complete": False}
                    continuation["branches"].append(branch)
                    next_controller = self.successor(c, action, outcome, fee)
                    child_mass, child_b = self.child_chart(advanced, b, outcome, c["tick"], branch)
                    child_path = path + ((action, outcome),)
                    branch["child"] = len(self.prefix["nodes"])
                    child_index, child_value = self.node(next_controller, child_mass, child_b, child_path)
                    if child_index != branch["child"]:
                        raise RuntimeError("REFERENCE_PREORDER")
                    branch["child_value"] = child_value
                    self.prefix["current_node"] = index
                    charge = self.op("multiply", fee["trace"][4], child_b)
                    branch["fee_times_b"] = charge
                    charged = self.op("subtract", child_value, charge)
                    branch["charged"] = charged
                    value = self.op("add", value, charged)
                    branch["cumulative"] = value
                    continuation["value"] = value
                    record["q"][action] = value
                    branch["complete"] = True
                    w["branches_returned"] += 1
                    self.check("REFERENCE_BRANCH_RETURNED")
                continuation["complete"] = True
        self.prefix["current_node"] = index
        record["phase"] = "choose_lowest_id"
        winner = 0
        best = record["q"][0]
        record["selected"], record["value"] = winner, best
        for action in range(1, 6):
            if not record["legal"][action]:
                continue
            candidate = record["q"][action]
            comparison = self.op("compare", candidate, best)
            if comparison > 0:
                winner, best = action, candidate
            record["selected"], record["value"] = winner, best
        record["phase"] = "returned"
        record["complete"] = True
        w["nodes_returned"] += 1
        self.event("reference_node_returned", record)
        self.check("REFERENCE_NODE_RETURNED")
        return index, best

    def run(self):
        if self.prefix["started"]:
            self.prefix["rejected_reentry"] = True
            raise RuntimeError("REFERENCE_REENTRY")
        self.prefix["started"] = True
        try:
            self.check("REFERENCE_BEGIN")
            root = initial_controller(self.name)
            index, value = self.node(root, self.params["root_mass"], Fraction(1), ())
            w = self.prefix["work"]
            result = {"root_index": index, "initial_value": value,
                      "initial_q": self.prefix["nodes"][0]["q"],
                      "initial_action": self.prefix["nodes"][0]["selected"],
                      "work_before_result_retention": dict(w), "nodes": len(self.prefix["nodes"]),
                      "original_source_or_machine_or_quality_authority": False}
            self.prefix["returned_result"] = result
            self.event("reference_returned_result", result)
            if (index != 0 or w["nodes_attempted"] != w["nodes_returned"]
                    or w["branches_attempted"] != w["branches_returned"]
                    or w["exact_attempted"] != w["exact_returned"]
                    or w["branches_returned"] + 1 != w["nodes_returned"]):
                raise RuntimeError("REFERENCE_RETURNED_CENSUS")
            self.check("REFERENCE_FINAL_AFTER_RESULT_RETENTION")
            self.prefix["complete"] = True
            self.prefix["phase"] = "REFERENCE_COMPLETE_NOT_CANDIDATE_ACCEPTANCE"
            result["final_reference_work"] = dict(w)
            return result
        except BaseException as error:
            self.prefix["error"] = {"type": type(error).__name__, "message": str(error)}
            self.prefix["complete"] = False
            try:
                self.event("reference_failed_prefix", self.prefix)
            except BaseException as second:
                self.prefix["secondary_emit_error"] = {
                    "type": type(second).__name__, "message": str(second)}
            raise
