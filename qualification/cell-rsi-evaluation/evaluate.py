"""One fixed-panel editor comparison; no authentication, selection or promotion.

The producer must freeze the panel before observing outcomes and establish
independent sampling clusters. A source digest commits the complete exogenous
sampling manifest, including task origin, environment and randomization seeds;
it is neither an editor identity nor a score. Hashes cannot prove these facts.
Scores are predeclared utilities in [0, 1], encoded at SCALE integer units.
"""

from dataclasses import asdict, dataclass
from decimal import Context, Decimal, ROUND_CEILING, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import hashlib
import json
import re

SCALE = 1_000_000
MAX_CLUSTERS = 4096


def _digest(value):
    if type(value) is not str or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("exact lowercase SHA256 identity required")
    if value == "0" * 64:
        raise ValueError("zero identity is not an observation")


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer outside the declared interval")


def _identifier(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9._:-]{1,96}", value):
        raise ValueError("bounded identifier required")


@dataclass(frozen=True)
class Protocol:
    baseline_editor: str
    evolved_editor: str
    evaluator: str
    information_profile: str
    budget_profile: str
    panel_digest: str
    cluster_ids: tuple[str, ...]
    target_stages: tuple[str, ...]
    max_work_units: int
    alpha: float = 0.05
    minimum_effect_q: int = 0
    independent_clusters_declared: bool = False
    confirmation_unused_for_selection_declared: bool = False

    def __post_init__(self):
        for name in ("baseline_editor", "evolved_editor", "evaluator",
                     "information_profile", "budget_profile", "panel_digest"):
            _digest(getattr(self, name))
        if self.baseline_editor == self.evolved_editor:
            raise ValueError("distinct editor versions required")
        for values, low, high in ((self.cluster_ids, 2, MAX_CLUSTERS),
                                  (self.target_stages, 1, 4)):
            if type(values) is not tuple or not low <= len(values) <= high:
                raise ValueError("frozen bounded panel required")
            for value in values:
                _identifier(value)
            if len(set(values)) != len(values):
                raise ValueError("duplicate sampling group or target stage")
        _integer(self.max_work_units, 1, 10**12)
        _integer(self.minimum_effect_q, 0, SCALE)
        if type(self.alpha) is not float or not 1e-6 <= self.alpha <= 0.1:
            raise ValueError("finite prespecified one-sided alpha required")
        if (self.independent_clusters_declared is not True
                or self.confirmation_unused_for_selection_declared is not True):
            raise ValueError("sampling and one-use confirmation declarations required")

    @property
    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True,
                                        allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Observation:
    cluster_id: str
    target_stage: str
    target_digest: str
    input_digest: str
    source_digest: str
    editor_digest: str
    evaluator: str
    information_profile: str
    budget_profile: str
    panel_digest: str
    unedited_score_q: int
    score_q: int
    work_units: int
    complete_cost_declared: bool
    status: str = "completed"


def paired_delta(base, evolved):
    _integer(base, 0, SCALE)
    _integer(evolved, 0, SCALE)
    return evolved - base


def confidence_gate(delta_sum, pairs, margin_q):
    _integer(pairs, 1, 16384)
    _integer(margin_q, 0, 16 * SCALE)
    _integer(delta_sum, -pairs * SCALE, pairs * SCALE)
    return delta_sum > pairs * margin_q


def panel_identity(observations):
    """Commit assignments and sources; scores, costs and outcomes are excluded."""
    if (type(observations) not in (list, tuple)
            or not 1 <= len(observations) <= 8 * MAX_CLUSTERS):
        raise ValueError("bounded panel observations required")
    rows = set()
    for row in observations:
        if type(row) is not Observation:
            raise ValueError("typed observations required")
        _identifier(row.cluster_id)
        _identifier(row.target_stage)
        for name in ("target_digest", "input_digest", "source_digest"):
            _digest(getattr(row, name))
        rows.add((row.cluster_id, row.target_stage, row.target_digest,
                  row.input_digest, row.source_digest))
    return hashlib.sha256(json.dumps(sorted(rows), separators=(",", ":")).encode()).hexdigest()


def evaluate(protocol, observations, *, delta=paired_delta, gate=confidence_gate):
    """Exactly one pair per cluster/stage, with frozen equal stage/cluster weights.

    All repeated stages of a source belong to one cluster. Repeated trials must
    be summarized using a frozen rule outside this interface. Failed edits use
    zero utility and retain all attempted work. Declarations are not receipts.
    """
    if type(protocol) is not Protocol or type(observations) not in (list, tuple):
        raise ValueError("typed protocol and bounded observations required")
    expected = 2 * len(protocol.cluster_ids) * len(protocol.target_stages)
    if len(observations) != expected:
        raise ValueError("incomplete or expanded confirmation panel")
    records = {}
    editors = (protocol.baseline_editor, protocol.evolved_editor)
    work = {editor: 0 for editor in editors}
    failures = {editor: 0 for editor in editors}
    for row in observations:
        if type(row) is not Observation:
            raise ValueError("typed observations required")
        _identifier(row.cluster_id)
        _identifier(row.target_stage)
        if (row.cluster_id not in protocol.cluster_ids
                or row.target_stage not in protocol.target_stages
                or row.editor_digest not in editors):
            raise ValueError("observation outside the frozen panel")
        for name in ("target_digest", "input_digest", "source_digest", "editor_digest"):
            _digest(getattr(row, name))
        for name in ("evaluator", "information_profile", "budget_profile", "panel_digest"):
            _digest(getattr(row, name))
            if getattr(row, name) != getattr(protocol, name):
                raise ValueError("comparison contract mismatch: " + name)
        _integer(row.unedited_score_q, 0, SCALE)
        _integer(row.score_q, 0, SCALE)
        _integer(row.work_units, 0, protocol.max_work_units)
        if row.complete_cost_declared is not True:
            raise ValueError("all attempted work must be accounted for")
        if type(row.status) is not str or row.status not in ("completed", "failed"):
            raise ValueError("terminal outcomes required")
        if row.status == "failed" and row.score_q != 0:
            raise ValueError("failed edits retain the predeclared zero score")
        key = (row.cluster_id, row.target_stage, row.editor_digest)
        if key in records:
            raise ValueError("duplicate editor/cluster/stage observation")
        records[key] = row
        work[row.editor_digest] += row.work_units
        failures[row.editor_digest] += row.status == "failed"
    if panel_identity(observations) != protocol.panel_digest:
        raise ValueError("target/input/source panel differs from its frozen commitment")
    cluster_sums, source_clusters, pairing = [], {}, []
    stage_sums = {stage: 0 for stage in protocol.target_stages}
    for cluster in protocol.cluster_ids:
        total = 0
        for stage in protocol.target_stages:
            base, evolved = (records[(cluster, stage, editor)] for editor in editors)
            if (base.target_digest, base.input_digest, base.source_digest, base.unedited_score_q) != (
                    evolved.target_digest, evolved.input_digest, evolved.source_digest,
                    evolved.unedited_score_q):
                raise ValueError("editors must receive the same target, input and source")
            if source_clusters.setdefault(base.source_digest, cluster) != cluster:
                raise ValueError("one source cannot be split into independent clusters")
            value = delta(base.score_q, evolved.score_q)
            _integer(value, -SCALE, SCALE)
            if value != evolved.score_q - base.score_q:
                raise ValueError("numeric delta callback disagrees with integer reference")
            total += value
            stage_sums[stage] += value
            pairing.append((cluster, stage, base.target_digest, base.source_digest, value))
        cluster_sums.append(total)
    clusters, stages = len(cluster_sums), len(protocol.target_stages)
    pairs, total = clusters * stages, sum(cluster_sums)
    mean = Fraction(total, pairs * SCALE)
    # The cluster mean lies in [-1,1], a range of TWO. The number of independent
    # units is clusters, not pairs. Each rounded positive intermediate is moved
    # outward before a final integer ceiling. Isolate the caller's Decimal traps.
    with localcontext(Context(prec=80, rounding=ROUND_HALF_EVEN)):
        inverse = (Decimal(1) / Decimal(str(protocol.alpha))).next_plus()
        logarithm = inverse.ln().next_plus()
        squared = ((2 * logarithm).next_plus() / clusters).next_plus()
        radius = squared.sqrt().next_plus()
        radius_q = int((radius * SCALE).next_plus().to_integral_value(rounding=ROUND_CEILING))
    # One q unit also covers paired nearest-grid score rounding. It does not
    # cover unspecified evaluator error or repeated rounding outside this API.
    margin_q = radius_q + 1 + protocol.minimum_effect_q
    positive = gate(total, pairs, margin_q)
    if type(positive) is not bool or positive != confidence_gate(total, pairs, margin_q):
        raise ValueError("numeric gate callback disagrees with boolean integer reference")
    lower = mean - Fraction(radius_q + 1, SCALE)
    stage_effects = {}
    for stage, stage_total in stage_sums.items():
        effect = Fraction(stage_total, clusters * SCALE)
        stage_effects[stage] = {"mean_delta_exact": [effect.numerator, effect.denominator],
                                "mean_delta": float(effect)}
    interaction = None
    if stages == 2:
        first, second = protocol.target_stages
        contrast = Fraction(stage_sums[second] - stage_sums[first], clusters * SCALE)
        interaction = {"second_stage": second, "first_stage": first,
                       "second_minus_first_exact": [contrast.numerator, contrast.denominator],
                       "descriptive_only": True, "statistical_test_performed": False}
    payload = [asdict(row) for row in sorted(
        observations, key=lambda r: (r.cluster_id, r.target_stage, r.editor_digest))]
    return {
        "schema": "hepta.editor-comparison.v1",
        "protocol_sha256": protocol.digest,
        "observation_sha256": hashlib.sha256(json.dumps(
            payload, sort_keys=True, allow_nan=False).encode()).hexdigest(),
        "estimand_scope": "equal_mean_over_declared_independent_clusters_at_fixed_budget",
        "independent_clusters_declared": clusters,
        "paired_targets": pairs,
        "mean_delta_exact": [mean.numerator, mean.denominator],
        "mean_delta": float(mean),
        "hoeffding_radius": float(radius),
        "radius_upper_q": radius_q,
        "paired_rounding_allowance_q": 1,
        "conservative_lower_bound_exact": [lower.numerator, lower.denominator],
        "conservative_lower_bound": float(lower),
        "minimum_effect_q": protocol.minimum_effect_q,
        "declared_total_work": work,
        "failed_edits": failures,
        "conditional_editor_advantage": positive,
        "verdict": "POSITIVE_CONDITIONAL_COMPARISON" if positive else "INCONCLUSIVE",
        "stage_effects": stage_effects,
        "editor_by_stage_interaction": interaction,
        "pairing": pairing,
        "fixed_horizon_only": True,
        "evidence_authenticated": False,
        "sampling_independence_verified": False,
        "cost_completeness_verified": False,
        "confirmation_reuse_verified": False,
        "general_rsi_demonstrated": False,
        "production_adoption": False,
    }
