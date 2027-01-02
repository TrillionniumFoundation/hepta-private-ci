"""Exact bounded enumeration for one declared perfect-recall information partition."""
from contextlib import contextmanager
from fractions import Fraction as F
from itertools import product
from finite_terminal_control import Arithmetic, induced_law, terminal_utility, objective_band
from information_partition import admit_information

MAX_ORACLE_CALLS = 16
MAX_POLICY_EVALUATIONS = 1024
MAX_ROOT_CALLS = 1024


class InformationWorkLimit(ValueError):
    pass


class InformationOracle:
    """Serial, non-reentrant use only; no physical permissions are inferred."""

    def __init__(self, problem, *, max_policies, max_calls,
                 max_policy_evaluations, journal, max_root_calls=0):
        if type(journal) is not dict or journal:
            raise ValueError("fresh caller-owned information journal required")
        self._journal, self._state = journal, "CONSTRUCTING"
        self.arithmetic = Arithmetic(journal)
        journal.update({"schema": "hepta.information-enumeration.v2",
                        "status": "ENTERED", "supplied_type": type(problem).__name__,
                        "limits": {"max_policies": max_policies,
                                   "max_calls": max_calls,
                                   "max_policy_evaluations": max_policy_evaluations,
                                   "max_root_calls": max_root_calls},
                        "admission": {}, "calls": [], "call_attempts": 0,
                        "calls_started": 0, "calls_returned": 0,
                        "policy_evaluations_started": 0,
                        "policy_evaluations_returned": 0,
                        "root_slots_started": 0, "objective_band_returns": 0,
                        "original_root_calls_entered": 0, "original_isqrt_returns": 0,
                        "active_call": None, "active_scope": None,
                        "first_error": None, "secondary_errors": [],
                        "physical_information_admitted": False,
                        "physical_law_admitted": False,
                        "action_completeness_admitted": False})
        try:
            if type(max_calls) is not int or not 1 <= max_calls <= MAX_ORACLE_CALLS:
                raise ValueError("bounded oracle call count required")
            if (type(max_policy_evaluations) is not int
                    or not 1 <= max_policy_evaluations <= MAX_POLICY_EVALUATIONS):
                raise ValueError("bounded total policy work required")
            if type(max_root_calls) is not int or not 0 <= max_root_calls <= MAX_ROOT_CALLS:
                raise ValueError("bounded total root count required")
            self._max_roots = max_root_calls
            self._max_calls, self._max_evaluations = max_calls, max_policy_evaluations
            with self._scope(journal["admission"], "admission"):
                self.partition = admit_information(
                    problem, self.arithmetic, journal["admission"],
                    max_policies=max_policies)
            journal["status"], self._state = "READY", "READY"
        except BaseException as error:
            self._fail(error)
            raise

    def _fail(self, error):
        row = {"type": type(error).__name__, "message": str(error)}
        if self._journal["first_error"] is None:
            self._journal["first_error"] = row
        else:
            self._journal["secondary_errors"].append(row)
        self._journal["status"], self._state = "FAILED", "FAILED"

    @contextmanager
    def _scope(self, row, name):
        previous = self.arithmetic.journal
        previous_scope = self._journal["active_scope"]
        self.arithmetic.journal = row
        row["checked_before"] = self.arithmetic.operations
        self._journal["active_scope"] = name
        try:
            yield
        finally:
            row["checked_after"] = self.arithmetic.operations
            row["maximum_fraction_bits"] = self.arithmetic.maximum_bits
            self._journal["arithmetic_operations"] = self.arithmetic.operations
            self._journal["maximum_fraction_bits"] = self.arithmetic.maximum_bits
            self.arithmetic.journal = previous
            self._journal["active_scope"] = previous_scope

    def moment(self, kind):
        return self._run(kind, None, None)

    def center(self, eta, scale):
        return self._run("center", eta, scale)

    def global_ndu(self):
        return self._run("global_ndu", None, None, global_objective=True)

    def _run(self, kind, eta, scale, *, global_objective=False):
        if self._state != "READY":
            raise RuntimeError("information oracle is not ready for a serial call")
        root, arithmetic = self._journal, self.arithmetic
        index = len(root["calls"])
        row = {"index": index, "kind": kind, "eta": eta, "lambda": scale,
               "status": "ATTEMPTED", "policies": [], "arithmetic": {},
               "selected_policy_index": None, "first_error": None}
        root["calls"].append(row)
        root["call_attempts"] += 1
        root["active_call"] = index
        root["status"], self._state = "IN_CALL", "IN_CALL"
        try:
            with self._scope(row["arithmetic"], "call:" + str(index)):
                ndu = global_objective is True and kind == "global_ndu"
                if (type(kind) is not str or (not ndu and kind not in
                        ("mean_min", "mean_max", "second_max", "center"))):
                    raise ValueError("declared information objective required")
                tree, plan = self.partition.tree, self.partition
                if kind == "center":
                    arithmetic.checked(eta)
                    arithmetic.checked(scale)
                    if not tree.lower <= eta <= tree.upper or not F(1) <= scale <= F(64):
                        raise ValueError("bounded information center required")
                if root["calls_started"] >= self._max_calls:
                    raise InformationWorkLimit("information oracle call budget exhausted")
                required = root["policy_evaluations_started"] + plan.policy_count
                row["required_policy_evaluations"] = required
                if required > self._max_evaluations:
                    raise InformationWorkLimit("complete information enumeration exceeds work budget")
                if ndu:
                    root_required = root["root_slots_started"] + plan.policy_count
                    row["required_root_slots"] = root_required
                    if root_required > self._max_roots:
                        raise InformationWorkLimit("complete information objective enclosure exceeds root budget")
                root["calls_started"] += 1
                row["status"] = "ENTERED"
                constant = F(0)
                if kind == "center":
                    constant = arithmetic.sub(
                        arithmetic.mul(tree.beta, tree.delta),
                        arithmetic.div(
                            arithmetic.mul(arithmetic.mul(tree.beta, tree.delta),
                                           arithmetic.add(scale, arithmetic.div(F(1), scale))),
                            F(2)))
                row["constant"] = constant
                best, prefix_upper = None, None
                label_sets = tuple(group[2] for group in plan.groups)
                for policy_index, labels in enumerate(product(*label_sets)):
                    assignment = tuple((group[0], label)
                                       for group, label in zip(plan.groups, labels))
                    by_information = dict(assignment)
                    choices = {}
                    for identity, members, _labels in plan.groups:
                        chosen_label = by_information[identity]
                        for node_index in members:
                            choices[node_index] = dict(plan.node_action_indices[node_index])[chosen_label]
                    item = {"index": policy_index, "assignment": assignment,
                            "choices": choices, "status": "ENTERED", "arithmetic": {}}
                    row["policies"].append(item)
                    row["active_policy"] = policy_index
                    root["policy_evaluations_started"] += 1
                    with self._scope(item["arithmetic"],
                                     "policy:" + str(index) + ":" + str(policy_index)):
                        law = induced_law(tree, choices, arithmetic)
                        item["law_return"] = law
                        atoms, mean, second, variance = law
                        if ndu:
                            item["objective_status"] = "ENTERED"
                            root["root_slots_started"] += 1
                            try:
                                enclosed = objective_band(mean, variance, tree, arithmetic)
                                item["objective_return"] = enclosed
                                item["J_band"], item["root_band"] = enclosed
                                item["objective_status"] = "RETURNED"
                                root["objective_band_returns"] += 1
                            finally:
                                roots = item["arithmetic"].get("root_calls", [])
                                item["original_root_calls_entered"] = len(roots)
                                item["original_isqrt_returns"] = sum(
                                    "returned_isqrt" in entry for entry in roots)
                                root["original_root_calls_entered"] += len(roots)
                                root["original_isqrt_returns"] += item["original_isqrt_returns"]
                            if item["J_band"][0] > item["J_band"][1]:
                                raise ValueError("information objective enclosure is reversed")
                            value = item["J_band"][0]
                        elif kind == "mean_min" or kind == "mean_max":
                            value = mean
                        elif kind == "second_max":
                            value = second
                        else:
                            value = F(0)
                            item["utility_partial"] = []
                            for atom_index, (_node, probability, payoff) in enumerate(atoms):
                                item["active_atom"] = atom_index
                                utility = terminal_utility(payoff, eta, scale, tree.beta, arithmetic)
                                item["current_terminal_utility"] = utility
                                value = arithmetic.add(value, arithmetic.mul(probability, utility))
                                item["utility_partial"].append(value)
                            value = arithmetic.add(value, constant)
                            item["active_atom"] = None
                        item["value"] = value
                    item["status"] = "RETURNED"
                    root["policy_evaluations_returned"] += 1
                    if (best is None or (value < best["value"] if kind == "mean_min"
                                        else value > best["value"])):
                        best = item
                        row["selected_policy_index"] = policy_index
                    if ndu:
                        upper = item["J_band"][1]
                        prefix_upper = upper if prefix_upper is None else max(prefix_upper, upper)
                        row["enumerated_prefix_max_upper"] = prefix_upper
                        row["partial_best_lower"] = best["value"]
                    row["active_policy"] = None
                if len(row["policies"]) != plan.policy_count or best is None:
                    raise ValueError("complete information policy enumeration required")
                result = {"value": best["value"], "choices": best["choices"],
                          "assignment": best["assignment"], "law_return": best["law_return"],
                          "selected_policy_index": best["index"],
                          "policy_count": plan.policy_count,
                          "policy_scope": "declared_perfect_recall_information_partition",
                          "physical_information_admitted": False,
                          "physical_law_admitted": False}
                if ndu:
                    bounds = {"global_lower": best["value"], "global_upper": prefix_upper}
                    row["complete_global_bounds"] = bounds
                    gap = arithmetic.sub(prefix_upper, best["value"])
                    bounds["selected_global_gap_upper"] = gap
                    if gap < 0:
                        raise ValueError("information global objective enclosure is inconsistent")
                    result.update(bounds)
                    result.update({
                        "status": "COMPLETE_BOUNDED_DECLARED_INFORMATION_NDU",
                        "objective_family": "global_terminal_ndu",
                        "beta": tree.beta, "delta": tree.delta,
                        "support": (tree.lower, tree.upper), "root_fractional_bits": 64,
                        "value_kind": "selected_J_lower", "J_band": best["J_band"],
                        "root_band": best["root_band"],
                        "policy_objectives": tuple({
                            "index": item["index"], "assignment": item["assignment"],
                            "J_band": item["J_band"], "root_band": item["root_band"]}
                            for item in row["policies"]),
                        "payoff_scope": tree.payoff_scope,
                        "statistical_error_admitted": False, "paid_cost_admitted": False,
                        "model_calls": 0, "parameter_updates": 0})
                row["returned_result"] = result
                row["status"] = "COMPLETE"
                root["calls_returned"] += 1
            root["active_call"] = None
            root["status"], self._state = "READY", "READY"
            return result
        except BaseException as error:
            row["status"] = "FAILED"
            row["first_error"] = {"type": type(error).__name__, "message": str(error)}
            self._fail(error)
            raise
