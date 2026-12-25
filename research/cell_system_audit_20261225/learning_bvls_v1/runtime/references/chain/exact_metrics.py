"""Exact reporting arithmetic; no model, dataset access, owner or adoption authority."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import re

Q = 1 << 24
BARRIER = Fraction(1, 512)
MAX_ACCURACY_DROP = Fraction(1, 50)
SEEDS = tuple(range(20261223101, 20261223109))
ID = re.compile(r"(train|test):[0-9]{5}\Z")

class InvalidEvidence(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise InvalidEvidence(message)

def integer(value, low, high, name):
    require(type(value) is int and low <= value <= high, name)
    return value

def ratio(value):
    require(type(value) is Fraction, "exact Fraction required")
    return {"numerator": value.numerator, "denominator": value.denominator}

def stable_digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return hashlib.sha256(raw).hexdigest()

@dataclass(frozen=True)
class Metric:
    role: str
    evaluation_set_sha256: str
    windows: int
    subjects: tuple
    groups: tuple
    brier: Fraction
    balanced_accuracy: Fraction

    def to_json(self):
        return {
            "role": self.role, "evaluation_set_sha256": self.evaluation_set_sha256,
            "windows": self.windows, "subjects": list(self.subjects),
            "brier": ratio(self.brier), "balanced_accuracy": ratio(self.balanced_accuracy),
            "groups": [
                {"subject": s, "target": y, "count": n,
                 "brier": ratio(b), "accuracy": ratio(a)}
                for s, y, n, b, a in self.groups
            ],
            "new_model_calls": 0, "adoption_authority": False,
        }

def measure(role, expected_ids, expected_subjects, labels, predictions):
    """Join complete retained predictions to separately supplied frozen labels.

    The caller must authenticate the source files and CURRENT/owner evidence.
    Matching integers here prove neither provenance nor a successful runtime commit.
    """
    require(role in ("V1", "V2", "E"), "evaluation role")
    require(type(expected_ids) is list and type(expected_subjects) is list, "frozen lists")
    count = 9 if role == "E" else 3
    cap = 64 if role == "E" else 32
    require(len(expected_subjects) == count, "exact evaluation subject count")
    for subject in expected_subjects:
        integer(subject, 1, 30, "subject integer")
    require(expected_subjects == sorted(set(expected_subjects)), "sorted unique subjects")
    require(2 * count * 16 <= len(expected_ids) <= 2 * count * cap, "window count bounds")
    for key in expected_ids:
        require(type(key) is str and ID.fullmatch(key) is not None, "canonical window ID")
        require(key.startswith("test:" if role == "E" else "train:"), "role/split identity")
        require(int(key.split(":")[1]) % 2 == 0, "frozen original even row")
    require(len(set(expected_ids)) == len(expected_ids), "duplicate expected window")
    expected = set(expected_ids)
    require(type(labels) is list and type(predictions) is list, "complete evidence lists")
    require(len(labels) == len(predictions) == len(expected), "missing/extra record")
    label_map, prediction_map = {}, {}
    for row in labels:
        require(type(row) is dict and set(row) == {"id", "subject", "target", "original_label"},
                "label schema")
        key = row["id"]
        require(type(key) is str and key in expected and key not in label_map, "label ID")
        integer(row["subject"], 1, 30, "label subject")
        require(row["subject"] in expected_subjects, "unexpected subject")
        integer(row["target"], 0, 1, "binary target")
        integer(row["original_label"], 2, 3, "original class")
        require(row["target"] == (1 if row["original_label"] == 2 else 0), "class mapping")
        label_map[key] = row
    for row in predictions:
        require(type(row) is dict and set(row) == {"id", "reader_score_q24", "committed_score_q24"},
                "prediction projection schema")
        key = row["id"]
        require(type(key) is str and key in expected and key not in prediction_map, "prediction ID")
        score = integer(row["reader_score_q24"], 0, Q, "Reader score closed domain")
        committed = integer(row["committed_score_q24"], 0, Q, "committed score closed domain")
        require(score == committed, "actual Reader/Cell score mismatch")
        prediction_map[key] = score
    require(set(label_map) == set(prediction_map) == expected, "exact original window join")
    grouped = {(s, y): [] for s in expected_subjects for y in (0, 1)}
    for key in expected_ids:
        row = label_map[key]
        grouped[(row["subject"], row["target"])].append(prediction_map[key])
    groups = []
    for (subject, target), scores in sorted(grouped.items()):
        n = len(scores)
        require(16 <= n <= cap, "each subject/class count")
        brier = Fraction(sum((score - target * Q) ** 2 for score in scores), n * Q * Q)
        accuracy = Fraction(sum((score >= Q // 2) == bool(target) for score in scores), n)
        groups.append((subject, target, n, brier, accuracy))
    brier = sum((g[3] for g in groups), Fraction()) / (2 * count)
    accuracy = sum((g[4] for g in groups), Fraction()) / (2 * count)
    identity = stable_digest({
        "role": role, "expected_ids_in_frozen_order": expected_ids,
        "subjects": expected_subjects, "labels": [label_map[key] for key in expected_ids],
    })
    return Metric(role, identity, len(expected), tuple(expected_subjects), tuple(groups), brier, accuracy)

def numeric_selection(parent, candidate):
    """A numeric gate only. Runtime, cost, provenance and next-use remain separate."""
    require(type(parent) is Metric and type(candidate) is Metric, "original metric objects")
    require(parent.role in ("V1", "V2") and candidate.role == parent.role, "validation only")
    require(parent.evaluation_set_sha256 == candidate.evaluation_set_sha256, "same evaluation set")
    gain = parent.brier - candidate.brier
    accuracy_change = candidate.balanced_accuracy - parent.balanced_accuracy
    return {
        "status": "NUMERIC_ADMISSIBLE" if gain > BARRIER and accuracy_change >= -MAX_ACCURACY_DROP
                  else "NUMERIC_REJECT",
        "brier_gain": ratio(gain), "balanced_accuracy_change": ratio(accuracy_change),
        "brier_gate_strict": gain > BARRIER,
        "accuracy_gate_inclusive": accuracy_change >= -MAX_ACCURACY_DROP,
        "adoption_authority": False,
    }

def complete_seed_chain_gains(seed_states):
    """Return no complete mean when any of the eight planned E chains is absent."""
    require(type(seed_states) is dict and set(seed_states) == set(SEEDS), "all eight fixed seeds")
    rows, missing = [], []
    set_identity = None
    for seed in SEEDS:
        states = seed_states[seed]
        if states is None:
            missing.append(seed)
            continue
        require(type(states) is tuple and len(states) == 3, "theta0/adopted1/adopted2")
        require(all(type(x) is Metric and x.role == "E" for x in states), "E metrics")
        identities = {x.evaluation_set_sha256 for x in states}
        require(len(identities) == 1, "same E within seed")
        current_identity = next(iter(identities))
        if set_identity is None:
            set_identity = current_identity
        require(current_identity == set_identity, "same E across seeds")
        gain01, gain12 = states[0].brier - states[1].brier, states[1].brier - states[2].brier
        rows.append((seed, gain01, gain12))
    return {
        "status": "INCOMPLETE" if missing else "COMPLETE_DESCRIPTIVE",
        "planned_seeds": 8, "complete_seeds": len(rows), "missing_seeds": missing,
        "per_seed": [{"seed": s, "gain01": ratio(a), "gain12": ratio(b)} for s, a, b in rows],
        "mean_gain01": None if missing else ratio(sum((x[1] for x in rows), Fraction()) / 8),
        "mean_gain12": None if missing else ratio(sum((x[2] for x in rows), Fraction()) / 8),
        "independent_datasets": 1, "significance_claim": False,
    }
