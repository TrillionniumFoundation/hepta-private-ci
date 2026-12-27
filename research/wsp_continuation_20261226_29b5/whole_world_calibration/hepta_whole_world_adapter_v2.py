"""Read-only all-action adapter for the frozen E6 finite task interfaces.

No random generator, Actor.predict, optimizer, PMF policy callback or deployment.
Version 2 adds read-only per-law support/fee observations for qualification.
Actual-Hepta execution requires a separately frozen qualification protocol. The caller supplies
verified/pinned public data, interfaces, parent Actor and independent law.
The score uses parent.represent(...).bank[7], the deadline-6 / threshold-0
analytic probability, not the learned Belief logit.
"""
from collections import Counter
from fractions import Fraction as F
import json
import math

from whole_world_calibration import LocalScoreUnavailable, ProbabilityInterval


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class HeptaWholeWorld:
    def __init__(self, public, interfaces, parent, independent):
        if parent.artifact["family"] == "gru":
            raise ValueError("this contract is the frozen analytic E6 family")
        self.public, self.interfaces, self.parent = public, interfaces, parent
        self.public_wire = wire(public)
        own = interfaces.planning["OwnTableLaw"](parent, interfaces.ctx)
        self.oracles = (
            interfaces.ctx.Oracle(public, own, parent.artifact["confusion"]),
            interfaces.ctx.Oracle(public, independent, parent.artifact["confusion"]),
        )
        self.root = interfaces.ctx.initial(public)
        self.counts = Counter()
        self.support_rows = []

    def key(self, state):
        return wire(state)

    def tick(self, state):
        return state["tick"]

    def legal(self, state):
        return tuple(self.interfaces.ctx.legal(self.public, state))

    def probabilities(self, state):
        before = wire(state)
        self.counts["analytic_represent_attempts"] += 1
        _, bank, _ = self.parent.represent(self.public, state)
        self.counts["analytic_represent_returns"] += 1
        if len(bank) != 9:
            raise ValueError("nine-element analytic bank contract")
        model = ProbabilityInterval.machine_point(float(bank[7]))
        self.counts["independent_terminal_posterior_attempts"] += 1
        target_value = float(self.oracles[1].posterior(state))
        self.counts["independent_terminal_posterior_returns"] += 1
        target = ProbabilityInterval.machine_point(target_value)
        if wire(state) != before or wire(self.public) != self.public_wire:
            raise RuntimeError("probability callback mutated public inputs")
        return model, target

    def successors(self, state, action):
        if action not in (1, 2, 3):
            raise ValueError("only continuation actions have successors")
        before, union, law_rows = wire(state), {}, []
        for law_index, oracle in enumerate(self.oracles):
            self.counts["original_outcomes_attempts"] += 1
            raw = self.interfaces.ctx.outcomes(self.public, state, action, oracle)
            self.counts["original_outcomes_returns"] += 1
            if not 0 < len(raw) <= 3:
                raise ValueError("three-original-outcome maximum")
            values = [float(probability) for probability, _ in raw]
            if any(not math.isfinite(v) or v < 0 for v in values):
                raise LocalScoreUnavailable("invalid finite-law branch probability")
            exact_mass = sum(map(F, values), F())
            if exact_mass <= 0 or abs(sum(values)-1) >= 2e-11:
                raise LocalScoreUnavailable("incomplete finite-law outcome row")
            edges = []
            for value, (_, outcome) in zip(values, raw):
                self.counts["raw_branch_rows"] += 1
                if value == 0:
                    self.counts["zero_mass_branches_excluded"] += 1
                    continue
                self.counts["original_successor_attempts"] += 1
                child = self.interfaces.ctx.successor(self.public, state, action, outcome)
                self.counts["original_successor_returns"] += 1
                if child["tick"] != state["tick"]+1:
                    raise ValueError("noncausal original successor")
                # Original F64 state including charges is retained. Exact PMF
                # fee augmentation is unnecessary for this probability score.
                child_key = wire(child)
                union[child_key] = child
                cost = float(child["charges"] - state["charges"])
                if not math.isfinite(cost) or cost < 0:
                    raise ValueError("original nonnegative finite step fee")
                edges.append({"child": child_key, "probability": str(F(value)/exact_mass),
                              "cost": str(F(cost))})
                self.counts["positive_branch_rows_law_"+str(law_index)] += 1
            if sum((F(e["probability"]) for e in edges), F()) != 1:
                raise ValueError("exact normalized observed law row")
            law_rows.append({"law_index": law_index, "edges": edges})
        if wire(state) != before or wire(self.public) != self.public_wire:
            raise RuntimeError("transition callback mutated public inputs")
        self.support_rows.append({"state_key": before, "action": action,
                                  "laws": law_rows, "union": sorted(union)})
        return [union[key] for key in sorted(union)]
