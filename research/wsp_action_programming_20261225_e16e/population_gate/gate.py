from fractions import Fraction
import json
from pathlib import Path
import numpy as np
from intervals import MomentBounds, ThresholdVector, difference, empirical_bernstein_lower, fraction_interval, functional_bounds, require


class PopulationGate:
    labels = ("teacher_occupancy_direct__budget_bias", "teacher_occupancy_adam__budget_bias")
    laws = ("learned", "independent")
    parents = ("e6", "zero159")
    cohorts = ("pooled", "iid", "ood")

    def __init__(self, design_root):
        root = Path(design_root)
        self.design = json.loads((root / "PROTOCOL.json").read_bytes())
        self.reference = json.loads((root / "run1/RESULT.public.json").read_bytes())
        grids = json.loads((root / "run1/SOURCE_GRIDS.public.json").read_bytes())
        require(self.reference["completed"] and self.reference["family_size"] == self.design["family_size"] == 12120, "DESIGN_FAMILY")
        require(self.design["schema"] == "hepta.wsp.population-tail-source-alphabet.v3", "DESIGN_SCHEMA")
        self.grid = {cohort: tuple(map(Fraction, grids[cohort]["thresholds"])) for cohort in self.cohorts}
        self.penalty = Fraction(self.design["grid_penalty"])
        self.logarithm = Fraction(self.design["log_upper"])
        self.etas = {(entry["cohort"], entry["law"], entry["label"]): Fraction(entry["eta"]) for entry in self.reference["thresholds"]}
        self.upper = {cohort: Fraction(self.reference["bounds"][cohort]["loss_upper"]) for cohort in ("iid", "ood")}
        self.upper["pooled"] = max(self.upper.values())
        self.groups = [(law, label, parent) for law in self.laws for label in self.labels for parent in self.parents]
        require(sum(8 * (len(self.grid[cohort]) + 2) for cohort in self.cohorts) == 12120, "COORDINATE_COUNT")
        require(self.penalty == Fraction(1, 2 ** 38) and self.logarithm == Fraction(131, 10), "FROZEN_BOUND_CONSTANTS")
        self.moments = {cohort: MomentBounds(8 * (len(self.grid[cohort]) + 2)) for cohort in self.cohorts}
        self.grid_vectors = {cohort: ThresholdVector(self.grid[cohort]) for cohort in self.cohorts}
        self.eta_vectors = {key: ThresholdVector((value,)) for key, value in self.etas.items()}
        self.widths = {}
        for cohort in self.cohorts:
            width = []
            for law, label, parent in self.groups:
                candidate_eta = self.etas[cohort, law, label]
                width.extend(20 * (max(self.upper[cohort] - eta, 0) + max(self.upper[cohort] - candidate_eta, 0)) for eta in self.grid[cohort])
                width.extend((2 * (self.upper[cohort] + 1), Fraction(12)))
            self.widths[cohort] = tuple(width)

    def parse(self, record):
        cohort = record["split"]
        require(cohort in ("iid", "ood"), "WORLD_COHORT")
        parsed = {}
        for law in self.laws:
            for label in (*self.labels, *self.parents):
                source = record["laws"][law][label]
                pmf = tuple((-Fraction(payoff), Fraction(mass)) for payoff, mass in source["payoff"])
                require(pmf and all(-1 <= loss <= self.upper[cohort] and mass >= 0 for loss, mass in pmf), "WORLD_SUPPORT")
                require(sum((mass for loss, mass in pmf), Fraction()) == 1, "WORLD_UNIT_MASS")
                average, calls = Fraction(source["mean"]), Fraction(source["calls"])
                require(average == -sum((loss * mass for loss, mass in pmf), Fraction()), "WORLD_MEAN")
                require(1 <= calls <= 7, "WORLD_CALLS")
                parsed[law, label] = dict(pmf=pmf, mean=average, calls=calls)
        return parsed

    def world_bounds(self, cohort, parsed):
        parent_values = {(law, parent): functional_bounds(parsed[law, parent]["pmf"], self.grid_vectors[cohort]) for law in self.laws for parent in self.parents}
        candidate_values = {(law, label): functional_bounds(parsed[law, label]["pmf"], self.eta_vectors[cohort, law, label]) for law in self.laws for label in self.labels}
        lower, upper = [], []
        for law, label, parent in self.groups:
            risk_lower, risk_upper = difference(parent_values[law, parent], candidate_values[law, label])
            mean_bounds = fraction_interval(parsed[law, label]["mean"] - parsed[law, parent]["mean"])
            calls_bounds = fraction_interval(parsed[law, parent]["calls"] - parsed[law, label]["calls"])
            lower.extend(risk_lower)
            upper.extend(risk_upper)
            lower.extend((mean_bounds[0], calls_bounds[0]))
            upper.extend((mean_bounds[1], calls_bounds[1]))
        return np.asarray(lower), np.asarray(upper)

    def update(self, record):
        parsed = self.parse(record)
        for cohort in ("pooled", record["split"]):
            self.moments[cohort].update(self.world_bounds(cohort, parsed))

    def merge(self, other):
        require(isinstance(other, PopulationGate) and self.grid == other.grid and self.etas == other.etas and self.upper == other.upper, "GATE_DESIGN_IDENTITY")
        for cohort in self.cohorts:
            self.moments[cohort].merge(other.moments[cohort])

    def report(self, evidence_scope):
        require(evidence_scope in ("exposed-pilot-qualification", "prospective-fixed-sample-conditional-bound"), "EVIDENCE_SCOPE")
        counts = {cohort: self.moments[cohort].count for cohort in self.cohorts}
        require(counts["iid"] == counts["ood"] and counts["pooled"] == counts["iid"] + counts["ood"] and counts["iid"] >= 2, "BALANCED_COMPLETE_COUNTS")
        summaries = []
        for cohort in self.cohorts:
            moment = self.moments[cohort]
            block = len(self.grid[cohort]) + 2
            for group_index, (law, label, parent) in enumerate(self.groups):
                bounds = []
                for offset in range(block):
                    index = group_index * block + offset
                    mean, variance = moment.scalar(index)
                    bounds.append(empirical_bernstein_lower(mean, variance, self.widths[cohort][index], self.logarithm, moment.count))
                minimum_index = min(range(block - 2), key=lambda index: bounds[index])
                risk, mean, calls = bounds[minimum_index] - self.penalty, bounds[-2], bounds[-1]
                objective = mean + risk / 4 + calls / 100
                values = dict(mean=mean, risk=risk, calls=calls, J=objective)
                summaries.append(dict(cohort=cohort, law=law, label=label, parent=parent, count=moment.count,
                                      risk_bottleneck_eta=str(self.grid[cohort][minimum_index]),
                                      lower_bounds={key: dict(exact=str(value), display=float(value)) for key, value in values.items()},
                                      finite_sample_inequalities_pass=mean >= 0 and risk >= 0 and calls >= 0 and objective > 0))
        return dict(evidence_scope=evidence_scope, family_size=12120, alpha="1/20", counts=counts, summaries=summaries,
                    primary_family_96_unchanged=True, production_adoption=False,
                    independent_sampling_and_source_provenance_verified_by_this_module=False,
                    current_population_qualification=False if evidence_scope == "exposed-pilot-qualification" else "requires_external_fixed_sampling_and_identity_evidence",
                    numerical_method="Outward binary64 functional intervals, exact Q32/uint128 moments, Fraction variance bound and upward80-bit rational square root")
