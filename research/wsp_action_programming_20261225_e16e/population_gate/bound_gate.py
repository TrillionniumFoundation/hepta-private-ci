from fractions import Fraction
import hashlib
import json
from pathlib import Path
from gate import PopulationGate
from intervals import MomentBounds, ThresholdVector, require


DESIGN_PINS = {
    "PROTOCOL.json": (1669, "6c05206d23ee2c8e228814cc662f48741bcce5813f94ea4db17021ed6e1fd679"),
    "run1/RESULT.public.json": (55356, "b3d28db85d373d53584bbeb77cf541f68be38abd2d4d5b7a2581fd7eb8413b23"),
    "run1/SOURCE_GRIDS.public.json": (61524, "58be43f94a2d06d8b99e9672bc39e4a46d513c58c74dd2f0381a68f244c27e25")
}
CORE_PINS = {
    "gate.py": (7476, "85cb054cbfa4699e708799ee2c644bf45c8e20c31b7e7f6387ef3f8be5c00b46"),
    "intervals.py": (6803, "d5b672d6f8a55eea12d7c8ece7befe008658b8b3324b8885463c4d42cf784d45")
}


def read_exact(path, expected):
    require(path.is_file() and not path.is_symlink(), "BOUND_INPUT_FILE")
    raw = path.read_bytes()
    require((len(raw), hashlib.sha256(raw).hexdigest()) == expected, "BOUND_INPUT_IDENTITY")
    return raw


class SourceBoundPopulationGate(PopulationGate):
    def __init__(self, design_root):
        root = Path(design_root)
        source_root = Path(__file__).resolve().parent
        for name, pin in CORE_PINS.items():
            read_exact(source_root / name, pin)
        data = {name: read_exact(root / name, pin) for name, pin in DESIGN_PINS.items()}
        self.design = json.loads(data["PROTOCOL.json"])
        self.reference = json.loads(data["run1/RESULT.public.json"])
        grids = json.loads(data["run1/SOURCE_GRIDS.public.json"])
        self.design_binding = tuple((name, size, digest) for name, (size, digest) in sorted(DESIGN_PINS.items()))
        self.grid = {cohort: tuple(map(Fraction, grids[cohort]["thresholds"])) for cohort in self.cohorts}
        self.penalty = Fraction(self.design["grid_penalty"])
        self.logarithm = Fraction(self.design["log_upper"])
        self.etas = {(entry["cohort"], entry["law"], entry["label"]): Fraction(entry["eta"]) for entry in self.reference["thresholds"]}
        self.upper = {cohort: Fraction(self.reference["bounds"][cohort]["loss_upper"]) for cohort in ("iid", "ood")}
        self.upper["pooled"] = max(self.upper.values())
        self.groups = [(law, label, parent) for law in self.laws for label in self.labels for parent in self.parents]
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
        require(self.reference["completed"] and self.reference["family_size"] == self.design["family_size"] == 12120, "BOUND_FAMILY")
        require(sum(len(self.widths[cohort]) for cohort in self.cohorts) == 12120, "BOUND_COORDINATES")

    def merge(self, other):
        require(isinstance(other, SourceBoundPopulationGate) and self.design_binding == other.design_binding, "BOUND_MERGE_IDENTITY")
        super().merge(other)

    def report(self, evidence_scope):
        result = super().report(evidence_scope)
        result["current_population_qualification"] = False
        result["design_source_bound"] = True
        result["design_binding"] = [dict(file=name, bytes=size, sha256=digest) for name, size, digest in self.design_binding]
        result["external_sampling_and_provenance_gate"] = "not_performed_by_this_numerical_component"
        result["module_scope"] = "Numerical lower bounds only; no sample ownership, prospective dispatch, policy selection or production admission authority"
        return result
