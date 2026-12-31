"""Nine frozen graph/checkpoint policies with 36 predetermined directed comparisons on paired conditional-PMF observations.

This module does not load a checkpoint, choose actions, construct a policy PMF,
sample worlds, train, or authorize adoption. Observations must be externally
bound to a fixed complete sampling contract. It never claims population
qualification by itself.
"""
from fractions import Fraction
import bisect
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import types

CANDIDATES = ('b17', 'q46', 'naive_q46_b17', 'joint_b17_q', 'ball_direct', 'ball_adam', 'full_mlp_adam', 'analytic_terminal')
POLICIES = ("e6",) + CANDIDATES
LAWS = ("learned", "independent")
COHORTS = ("iid", "ood", "pooled")
COMPARISON_PRECEDENCE = ('e6', 'ball_adam', 'ball_direct', 'full_mlp_adam', 'q46', 'naive_q46_b17', 'analytic_terminal', 'b17', 'joint_b17_q')
COMPARISONS = (('ball_adam', 'e6'), ('ball_direct', 'e6'), ('ball_direct', 'ball_adam'), ('full_mlp_adam', 'e6'), ('full_mlp_adam', 'ball_adam'), ('full_mlp_adam', 'ball_direct'), ('q46', 'e6'), ('q46', 'ball_adam'), ('q46', 'ball_direct'), ('q46', 'full_mlp_adam'), ('naive_q46_b17', 'e6'), ('naive_q46_b17', 'ball_adam'), ('naive_q46_b17', 'ball_direct'), ('naive_q46_b17', 'full_mlp_adam'), ('naive_q46_b17', 'q46'), ('analytic_terminal', 'e6'), ('analytic_terminal', 'ball_adam'), ('analytic_terminal', 'ball_direct'), ('analytic_terminal', 'full_mlp_adam'), ('analytic_terminal', 'q46'), ('analytic_terminal', 'naive_q46_b17'), ('b17', 'e6'), ('b17', 'ball_adam'), ('b17', 'ball_direct'), ('b17', 'full_mlp_adam'), ('b17', 'q46'), ('b17', 'naive_q46_b17'), ('b17', 'analytic_terminal'), ('joint_b17_q', 'e6'), ('joint_b17_q', 'ball_adam'), ('joint_b17_q', 'ball_direct'), ('joint_b17_q', 'full_mlp_adam'), ('joint_b17_q', 'q46'), ('joint_b17_q', 'naive_q46_b17'), ('joint_b17_q', 'analytic_terminal'), ('joint_b17_q', 'b17'))
GROUPS = tuple((law, candidate, parent) for law in LAWS for candidate, parent in COMPARISONS)
GRID_COUNTS = {"iid": 480, "ood": 300, "pooled": 729}
FAMILY_SIZE = 109080
FAILURE_ALPHA = Fraction(1, 1000)
TAIL_MASS = Fraction(1, 20)
LOG_UPPER = Fraction(20)
GRID_PENALTY = Fraction(1, 1 << 38)
MAX_RATIONAL_BITS = 16384
COHORT_ETA_TEXT = {'iid': '84757744987112737/72057594037927936', 'ood': '167173618167992817/144115188075855872', 'pooled': '2648679530847273/2251799813685248'}
CALIBRATION_PIN = (1747, 'ed916dc745869638634e151b1a69ebe37c1dec9883755c1545a0f60626cc1bb4')

PINS = {
    "numeric_core/intervals.py": (6803, "d5b672d6f8a55eea12d7c8ece7befe008658b8b3324b8885463c4d42cf784d45"),
    "numeric_core/alphabet.py": (4221, "ae23f81a593edc5347d678bfd41215786973506af7a7b595db0d19d76410de2e"),
    "design_source/PROTOCOL.json": (1669, "6c05206d23ee2c8e228814cc662f48741bcce5813f94ea4db17021ed6e1fd679"),
    "design_source/RESULT.public.json": (55356, "b3d28db85d373d53584bbeb77cf541f68be38abd2d4d5b7a2581fd7eb8413b23"),
    "design_source/SOURCE_GRIDS.public.json": (61524, "58be43f94a2d06d8b99e9672bc39e4a46d513c58c74dd2f0381a68f244c27e25"),
    "design_source/SUPPORT_RESULT.public.json": (2996, "610c8c0d5359310df587c8ee092dff82b692003f3dca38bfc349ae6fafe4ac97"),
    "design_source/joint_protocol.json": (12063, "1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606"),
}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked_bytes(path, expected, maximum=1 << 20):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "REGULAR_SINGLE_LINK_INPUT")
        require(before.st_size <= maximum, "INPUT_SIZE_LIMIT")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "INPUT_CHANGED")
    finally:
        os.close(fd)
    require(len(raw) <= maximum, "INPUT_SIZE_LIMIT")
    require((len(raw), hashlib.sha256(raw).hexdigest()) == tuple(expected), "INPUT_IDENTITY")
    return raw


def load_checked_module(raw, path, name):
    result = types.ModuleType(name)
    result.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), result.__dict__)
    return result


def rational(text):
    require(type(text) is str and len(text) <= 5000, "RATIONAL_TEXT")
    require(re.fullmatch(r"-?\d+(?:/[1-9]\d*)?", text) is not None, "RATIONAL_SYNTAX")
    value = Fraction(text)
    require(abs(value.numerator).bit_length() <= MAX_RATIONAL_BITS
            and value.denominator.bit_length() <= MAX_RATIONAL_BITS, "RATIONAL_BIT_LIMIT")
    return value


class PartitionedMomentBounds:
    """Original per-coordinate arithmetic, partitioned without changing core caps."""
    cap = 20000
    def __init__(self, core, dimensions):
        require(type(dimensions) is int and 0 < dimensions <= FAMILY_SIZE, "PARTITIONED_DIMENSIONS")
        self.dimensions = dimensions
        self.parts = tuple(core.MomentBounds(min(self.cap, dimensions-start))
                           for start in range(0, dimensions, self.cap))
        self.scale = core.MomentBounds.scale
        require(all(p.scale == self.scale for p in self.parts), "PARTITION_SCALE")
    @property
    def count(self):
        counts = {p.count for p in self.parts}
        require(len(counts) == 1, "PARTITION_COUNTS")
        return next(iter(counts))
    def update(self, bounds):
        lower, upper = bounds
        require(lower.shape == upper.shape == (self.dimensions,), "PARTITIONED_SHAPE")
        before = self.count
        for i, part in enumerate(self.parts):
            start = i*self.cap; stop = min(start+self.cap, self.dimensions)
            part.update((lower[start:stop], upper[start:stop]))
        require(self.count == before+1, "PARTITIONED_UPDATE_COUNT")
    def scalar(self, index):
        require(type(index) is int and 0 <= index < self.dimensions, "PARTITION_INDEX")
        return self.parts[index//self.cap].scalar(index%self.cap)
    def record(self):
        rows = [p.record() for p in self.parts]
        result = {"count":self.count, "scale":self.scale}
        for key in ("lower_sum", "upper_sum", "square_low", "square_high"):
            result[key] = [v for row in rows for v in row[key]]
            require(len(result[key]) == self.dimensions, "PARTITION_RECORD_EXTENT")
        return result


class NineReadoutPairStatistics:
    def __init__(self, source_root, *, expected_pairs, evidence_scope, candidate_eta, candidate_bindings):
        require(type(expected_pairs) is int and 2 <= expected_pairs <= (1 << 20), "EXPECTED_PAIRS")
        require(evidence_scope in ("synthetic-component-qualification",
                                   "prospective-fixed-pairs-external-provenance-required"), "EVIDENCE_SCOPE")
        self.root = Path(source_root)
        self.expected_pairs = expected_pairs
        self.evidence_scope = evidence_scope
        self._raw = {name: checked_bytes(self.root / name, pin) for name, pin in PINS.items()}
        self.core = load_checked_module(self._raw["numeric_core/intervals.py"],
                                        self.root / "numeric_core/intervals.py", "_hepta_pair_core_v1")
        self.alphabet = load_checked_module(self._raw["numeric_core/alphabet.py"],
                                            self.root / "numeric_core/alphabet.py", "_hepta_pair_alphabet_v1")
        self.np = self.core.np
        source_protocol = json.loads(self._raw["design_source/PROTOCOL.json"])
        reference = json.loads(self._raw["design_source/RESULT.public.json"])
        grids = json.loads(self._raw["design_source/SOURCE_GRIDS.public.json"])
        support = json.loads(self._raw["design_source/SUPPORT_RESULT.public.json"])
        generator = json.loads(self._raw["design_source/joint_protocol.json"])
        require(source_protocol["schema"] == "hepta.wsp.population-tail-source-alphabet.v3"
                and source_protocol["family_size"] == reference["family_size"] == 12120
                and reference["completed"] is True and support["completed"] is True, "ORIGINAL_DESIGN")
        require(Fraction(source_protocol["family_alpha"]) == Fraction(1, 20)
                and Fraction(source_protocol["grid_penalty"]) == GRID_PENALTY, "ORIGINAL_BOUND_CONSTANTS")
        self.grid = {c: tuple(map(Fraction, grids[c]["thresholds"])) for c in COHORTS}
        require(type(candidate_eta) is dict and candidate_eta == COHORT_ETA_TEXT,
                "PREFRESH_FROZEN_COHORT_ETAS")
        self._calibration_path = Path(__file__).with_name("ETA_CALIBRATION.public.json")
        self._calibration_raw = checked_bytes(self._calibration_path, CALIBRATION_PIN)
        calibration = json.loads(self._calibration_raw)
        require(calibration["eta_by_cohort"] == COHORT_ETA_TEXT
                and calibration["complete"] is True
                and calibration["new_third_study_data_read"] is False,
                "FROZEN_CALIBRATION_IDENTITY")
        eta_by_cohort = {c: rational(candidate_eta[c]) for c in COHORTS}
        require(type(candidate_bindings) is dict and set(candidate_bindings) == set(CANDIDATES)
                and all(type(v) is dict and set(v) == {"bytes", "sha256"}
                        and type(v["bytes"]) is int and 0 < v["bytes"] <= (1 << 20) and type(v["sha256"]) is str
                        and re.fullmatch(r"[0-9a-f]{64}", v["sha256"]) is not None
                        for v in candidate_bindings.values()), "EIGHT_FROZEN_MODEL_ARTIFACT_BINDINGS")
        self.etas = {(c, l, p): eta_by_cohort[c] for c in COHORTS for l in LAWS for p in CANDIDATES}
        require(len(self.etas) == 48 and all((c, l, p) in self.etas
                for c in COHORTS for l in LAWS for p in CANDIDATES), "FROZEN_CANDIDATE_ETAS")
        self.upper = {}
        alphabets = {}
        for cohort, key in (("iid", "train_domain"), ("ood", "ood_domain")):
            domain = generator[key]
            exact_fee = (3 * max(map(Fraction, domain["prices"]))
                         + 3 * Fraction(domain["repair_price"])
                         + 6 * Fraction(domain["latency_price"]) * max(map(Fraction, domain["durations"])))
            upper = 1 + exact_fee + Fraction(1, 1 << 40)
            require(upper == Fraction(support["domains"][cohort]["loss_upper"])
                    == Fraction(reference["bounds"][cohort]["loss_upper"]), "POLICY_INDEPENDENT_LOSS_UPPER")
            self.upper[cohort] = upper
            alphabets[cohort] = self.alphabet.domain_alphabet(domain)
            require(tuple(alphabets[cohort]["thresholds"]) == self.grid[cohort], "SOURCE_ALPHABET_GRID")
        self.upper["pooled"] = max(self.upper.values())
        pooled_losses = sorted(set(alphabets["iid"]["nominal_losses"]) | set(alphabets["ood"]["nominal_losses"]))
        require(tuple(value + Fraction(1, 1 << 39) for value in pooled_losses) == self.grid["pooled"],
                "POOLED_SOURCE_GRID")
        require(all(len(self.grid[c]) == GRID_COUNTS[c]
                    and all(x < y for x, y in zip(self.grid[c], self.grid[c][1:]))
                    and Fraction(grids[c]["grid_penalty"]) == GRID_PENALTY for c in COHORTS), "GRID_STRUCTURE")
        require(sum(len(GROUPS) * (len(self.grid[c]) + 2) for c in COHORTS) == FAMILY_SIZE, "FAMILY_COVERAGE")
        term = total = Fraction(1)
        for k in range(1, 65):
            term *= LOG_UPPER / k
            total += term
        require(total > 2 * FAMILY_SIZE / FAILURE_ALPHA, "EXACT_LOG_UPPER")
        self.grid_vectors = {c: self.core.ThresholdVector(self.grid[c]) for c in COHORTS}
        self.eta_vectors = {key: self.core.ThresholdVector((value,)) for key, value in self.etas.items()}
        self.widths = {c: self._coordinate_widths(c) for c in COHORTS}
        self.moments = {c: PartitionedMomentBounds(self.core, len(self.widths[c])) for c in COHORTS}
        self._pairs = set()
        self._poisoned = False
        self._binding_bytes = json.dumps({
            "schema": "hepta.e6.fresh-holdout.nine-readout-comparisons.v1",
            "candidate_bindings": candidate_bindings,
            "prefresh_eta_calibration": identity(self._calibration_raw),
            "prior_research_informs_design_and_eta": True,
            "fresh_observations_never_select_models_comparisons_or_eta": True,
            "comparison_direction_is_fixed_and_not_symmetric": True,
            "exact_exponential_lower": str(total),
            "actual_family_error_upper": str(2 * FAMILY_SIZE / total),
            "pins": {name: {"bytes": pin[0], "sha256": pin[1]} for name, pin in sorted(PINS.items())},
            "groups": GROUPS, "expected_pairs": expected_pairs, "evidence_scope": evidence_scope,
            "family_size": FAMILY_SIZE, "confidence_failure_alpha": str(FAILURE_ALPHA),
            "CVaR_tail_mass": str(TAIL_MASS), "log_upper": str(LOG_UPPER),
            "grid_penalty": str(GRID_PENALTY),
            "etas": [{"cohort": c, "law": l, "candidate": p, "eta": str(v)}
                     for (c, l, p), v in sorted(self.etas.items())],
            "pooled_unit": "one paired IID/OOD equal-threshold functional average",
            "actual_pair_square_includes_cross_term": True,
            "moment_storage_original_core_maximum_partition": PartitionedMomentBounds.cap,
            "moment_records_flattened_in_original_coordinate_order": True,
        }, sort_keys=True, separators=(",", ":")).encode()

    @property
    def binding(self):
        return json.loads(self._binding_bytes)

    def verify_inputs_unchanged(self):
        require(checked_bytes(self._calibration_path, CALIBRATION_PIN) == self._calibration_raw,
                "CALIBRATION_CHANGED_AFTER_ACCUMULATION")
        for name, pin in PINS.items():
            require(checked_bytes(self.root / name, pin) == self._raw[name], "SOURCE_CHANGED_AFTER_ACCUMULATION")
        return True

    def _coordinate_widths(self, cohort):
        U = self.upper[cohort]
        result = []
        for law, candidate, parent in GROUPS:
            eta = self.etas[cohort, law, candidate]
            for threshold in self.grid[cohort]:
                low = threshold - eta - 20 * max(U - eta, 0)
                high = threshold - eta + 20 * max(U - threshold, 0)
                require(-127 < low <= high < 127, "DETERMINISTIC_COORDINATE_DOMAIN")
                result.append(high - low)
            result.extend((2 * (U + 1), Fraction(12)))
        return tuple(result)

    def parse_record(self, record, expected_split):
        require(type(record) is dict and record.get("split") == expected_split, "RECORD_SPLIT")
        require(type(record.get("index")) is int and 0 <= record["index"] < (1 << 21), "RECORD_INDEX")
        require(type(record.get("name")) is str and 0 < len(record["name"]) <= 512, "RECORD_NAME")
        require(type(record.get("laws")) is dict and set(record["laws"]) == set(LAWS), "RECORD_LAWS")
        parsed = {}
        U = self.upper[expected_split]
        for law in LAWS:
            require(type(record["laws"][law]) is dict
                    and set(record["laws"][law]) == set(POLICIES), "RECORD_POLICIES")
            for label in POLICIES:
                source = record["laws"][law][label]
                require(type(source) is dict and set(source) == {"payoff", "mean", "calls", "fees", "completion"},
                        "DISTRIBUTION_FIELDS")
                atoms = source["payoff"]
                require(type(atoms) is list and 0 < len(atoms) <= 32768, "ATOM_COUNT")
                pmf = []
                for row in atoms:
                    require(type(row) is list and len(row) == 2, "ATOM_ROW")
                    loss, mass = -rational(row[0]), rational(row[1])
                    require(-1 <= loss <= U and 0 <= mass <= 1, "WORLD_SUPPORT")
                    for cohort in (expected_split, "pooled"):
                        grid = self.grid[cohort]
                        index = bisect.bisect_left(grid, loss)
                        require(index < len(grid) and 0 <= grid[index] - loss <= GRID_PENALTY,
                                "SOURCE_GRID_COVERS_ATOM")
                    pmf.append((loss, mass))
                pmf = tuple(pmf)
                require(sum((mass for loss, mass in pmf), Fraction()) == 1, "WORLD_UNIT_MASS")
                mean, calls = rational(source["mean"]), rational(source["calls"])
                fees, completion = rational(source["fees"]), rational(source["completion"])
                require(mean == -sum((loss * mass for loss, mass in pmf), Fraction()), "WORLD_MEAN")
                require(1 <= calls <= 7, "WORLD_CALLS")
                require(0 <= fees <= U - 1 and 0 <= completion <= 1, "WORLD_AUXILIARY_RANGE")
                parsed[law, label] = {"pmf": pmf, "mean": mean, "calls": calls}
        return parsed

    def coordinate_metadata(self, cohort):
        require(cohort in COHORTS, "COHORT")
        result = []
        for law, candidate, parent in GROUPS:
            for threshold in self.grid[cohort]:
                result.append((law, candidate, parent, "risk_functional", threshold,
                               self.etas[cohort, law, candidate]))
            result.append((law, candidate, parent, "mean", None, None))
            result.append((law, candidate, parent, "calls", None, None))
        return tuple(result)

    def _world_bounds(self, cohort, parsed):
        parent_values = {(law, parent): self.core.functional_bounds(
            parsed[law, parent]["pmf"], self.grid_vectors[cohort])
            for law in LAWS for parent in sorted({p for c, p in COMPARISONS})}
        candidate_values = {(law, candidate): self.core.functional_bounds(
            parsed[law, candidate]["pmf"], self.eta_vectors[cohort, law, candidate])
            for law in LAWS for candidate in CANDIDATES}
        lower, upper = [], []
        for law, candidate, parent in GROUPS:
            low, high = self.core.difference(parent_values[law, parent], candidate_values[law, candidate])
            lower.extend(low); upper.extend(high)
            lo, hi = self.core.fraction_interval(parsed[law, candidate]["mean"] - parsed[law, parent]["mean"])
            lower.append(lo); upper.append(hi)
            lo, hi = self.core.fraction_interval(parsed[law, parent]["calls"] - parsed[law, candidate]["calls"])
            lower.append(lo); upper.append(hi)
        return self.np.asarray(lower, dtype=self.np.float64), self.np.asarray(upper, dtype=self.np.float64)

    def pair_bounds(self, iid_record, ood_record):
        """Calculate all intervals before any moments mutate; no data selection."""
        iid = self.parse_record(iid_record, "iid")
        ood = self.parse_record(ood_record, "ood")
        own_iid = self._world_bounds("iid", iid)
        own_ood = self._world_bounds("ood", ood)
        # Both halves use pooled's identical thresholds and candidate eta.
        left = self._world_bounds("pooled", iid)
        right = self._world_bounds("pooled", ood)
        low_sum = self.np.nextafter(left[0] + right[0], -self.np.inf)
        high_sum = self.np.nextafter(left[1] + right[1], self.np.inf)
        pooled = (self.np.nextafter(low_sum * 0.5, -self.np.inf),
                  self.np.nextafter(high_sum * 0.5, self.np.inf))
        return {"iid": own_iid, "ood": own_ood, "pooled": pooled}

    def accumulate_pair(self, pair_id, iid_record, ood_record):
        require(not self._poisoned, "POISONED_STATISTICS")
        try:
            require(type(pair_id) is int and 0 <= pair_id < self.expected_pairs
                    and pair_id not in self._pairs, "PAIR_ID")
            require(len(self._pairs) < self.expected_pairs, "PAIR_CAPACITY")
            bounds = self.pair_bounds(iid_record, ood_record)
            for cohort, (lower, upper) in bounds.items():
                require(lower.shape == upper.shape == (len(self.widths[cohort]),)
                        and self.np.all(self.np.isfinite(lower)) and self.np.all(self.np.isfinite(upper))
                        and self.np.all(lower <= upper) and self.np.all(lower >= -128)
                        and self.np.all(upper <= 128), "PAIR_INTERVAL_DOMAIN")
                require(self.moments[cohort].count == len(self._pairs), "PRE_UPDATE_COUNTS")
            # Update pooled ONCE with the averaged intervals. MomentBounds squares
            # this actual observation, preserving the IID/OOD cross term.
            for cohort in COHORTS:
                self.moments[cohort].update(bounds[cohort])
            self._pairs.add(pair_id)
            for lower, upper in bounds.values():
                lower.setflags(write=False); upper.setflags(write=False)
            return bounds
        except BaseException:
            self._poisoned = True
            raise

    def report(self):
        require(not self._poisoned, "POISONED_STATISTICS")
        require(len(self._pairs) == self.expected_pairs and self._pairs == set(range(self.expected_pairs)),
                "COMPLETE_PAIR_IDS_REQUIRED")
        require(all(self.moments[c].count == self.expected_pairs for c in COHORTS), "COMPLETE_PAIR_COUNTS")
        self.verify_inputs_unchanged()
        summaries = []
        for cohort in COHORTS:
            moment = self.moments[cohort]
            block = len(self.grid[cohort]) + 2
            for group_index, (law, candidate, parent) in enumerate(GROUPS):
                lower_bounds = []
                for offset in range(block):
                    index = group_index * block + offset
                    mean, variance = moment.scalar(index)
                    lower_bounds.append(self.core.empirical_bernstein_lower(
                        mean, variance, self.widths[cohort][index], LOG_UPPER, moment.count))
                bottleneck = min(range(block - 2), key=lambda x: lower_bounds[x])
                risk = lower_bounds[bottleneck] - GRID_PENALTY
                mean, calls = lower_bounds[-2:]
                J = mean + risk / 4 + calls / 100
                summaries.append({
                    "cohort": cohort, "law": law, "candidate": candidate, "parent": parent,
                    "independent_observations": moment.count,
                    "candidate_fixed_eta": str(self.etas[cohort, law, candidate]),
                    "risk_bottleneck_grid_eta": str(self.grid[cohort][bottleneck]),
                    "lower_bounds": {name: str(value) for name, value in
                                     (("mean", mean), ("risk", risk), ("calls", calls), ("J", J))},
                    "finite_sample_inequalities_pass": mean >= 0 and risk >= 0 and calls >= 0 and J > 0,
                })
        require(len(summaries) == 216, "ALL_COMPARISONS_REPORTED")
        return {
            "schema": "hepta.e6.fresh-holdout.nine-readout-comparison-report.v1",
            "binding": self.binding, "binding_sha256": hashlib.sha256(self._binding_bytes).hexdigest(),
            "pairs": self.expected_pairs, "input_records": 2 * self.expected_pairs,
            "counts": {c: self.moments[c].count for c in COHORTS},
            "interval_coordinates": FAMILY_SIZE, "summaries": summaries,
            "input_files_unchanged": True,
            "current_population_qualification": False, "production_adoption": False,
            "external_sampling_and_provenance_gate": "not_performed_by_this_numerical_component",
            "no_policy_execution_or_training_interface": True,
        }

