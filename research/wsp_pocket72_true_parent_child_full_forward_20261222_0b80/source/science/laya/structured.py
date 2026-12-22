"""Schema-driven decisions: turn a JSON schema (or a pydantic model) into Laya questions.

Pure Python and torch-free, so `import laya` stays light. The mapping is a documented subset:
an object of properties, each an enum choice, a boolean, or a bounded integer scale. Anything
that cannot be answered from a fixed option set (free strings, arrays, nested objects) is
rejected with an error that names the path.

    import laya

    class Ticket(BaseModel):
        department: Literal["billing", "support", "sales"]
        urgency: Literal[0, 1, 2]
        needs_human: bool

    values = laya.decide(agent, state, schema=Ticket)
"""
from __future__ import annotations

from collections.abc import Sequence as SequenceABC
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .confidence import answer_confidence_value, apply_confidence_gate, check_min_confidence

MAX_PROPERTIES = 32
MAX_OPTIONS = 32
MAX_SCORE_LEVELS = 10


class SchemaError(ValueError):
    """A schema cannot be expressed as Laya questions; the message names the path."""


@dataclass
class DecisionResult:
    """The detailed result of `decide(..., return_details=True)`.

    `values` is the schema-shaped output. `confidence` and `probabilities` are keyed by field,
    and `answers` is Laya's raw answer per field.

    `answer_confidence` is `max(p)` per field -- the probability mass on the answer being
    reported, under its own name. That makes it the same decision quantity `min_confidence`
    compares against and the calibration and eval stack measures, which is the reason to report
    it: a caller filtering this artifact to decide what to automate has to be filtering on the
    number the gate actually used.

    It is not a claim that the number is right. Reading it as "about c of the answers returned at
    c are correct" holds only after temperatures are fitted and validated on held-out data for
    that checkpoint and question shape; the shipped checkpoints are over-confident as shipped and
    `laya-multilingual` ships with no fitted temperatures at all. See `common.answer_confidence`
    and the README's Calibration section.

    `confidence` keeps the normalized-entropy value it has always had, because that is a
    different quantity on a scale that depends on the label count. A field that reported no
    usable `answer_confidence` maps to `None`, which is not the same as a reported `0.0`.
    """

    values: Dict[str, Any]
    confidence: Dict[str, float]
    probabilities: Dict[str, Dict[str, Any]]
    answers: Dict[str, Any]
    usage: Optional[Dict[str, Any]] = None
    routing: Optional[Dict[str, Any]] = None
    # Appended with a default so every existing construction of this dataclass keeps working, and
    # the first six fields keep their positions.
    answer_confidence: Dict[str, Optional[float]] = field(default_factory=dict)


@dataclass
class _Field:
    name: str
    kind: str                       # "choice" | "score" | "noul"
    question: Dict[str, Any]
    options: List[Tuple[str, Any]] = field(default_factory=list)   # choice: (label, value)
    minimum: Optional[int] = None                                  # score: level 0 value


def _require_pydantic():
    try:
        import pydantic  # noqa: F401
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ImportError(
            "pydantic is required for the typed-model helpers; install 'laya[structured]'"
        ) from exc


def _schema_of(model: Any) -> Dict[str, Any]:
    if hasattr(model, "model_json_schema"):        # pydantic v2
        return model.model_json_schema()
    if hasattr(model, "schema"):                   # pydantic v1
        return model.schema()
    if isinstance(model, dict):
        return model
    raise SchemaError("expected a JSON schema dict or a pydantic model, got %s" % type(model).__name__)


def _enum_field(path: str, name: str, values: Sequence[Any], description: Optional[str]) -> _Field:
    if len(values) > MAX_OPTIONS:
        raise SchemaError("%s: %d options exceeds MAX_OPTIONS=%d" % (path, len(values), MAX_OPTIONS))
    if not values:
        raise SchemaError("%s: 'enum' must not be empty" % path)
    if all(isinstance(v, bool) for v in values):
        return _noul_field(path, name, description)
    options = [(("null" if v is None else str(v)), v) for v in values]
    if len({label for label, _ in options}) != len(options):
        raise SchemaError("%s: enum values produce duplicate choice labels" % path)
    criteria = {label: None for label, _ in options}
    question = {
        "type": "choice",
        "instructions": description or ("What is `%s`?" % name),
        "criteria": criteria,
    }
    return _Field(name=name, kind="choice", question=question, options=options)


def _noul_field(path: str, name: str, description: Optional[str]) -> _Field:
    question = {
        "type": "noul",
        "instructions": description or ("Is `%s` true?" % name),
    }
    return _Field(name=name, kind="noul", question=question)


def _score_field(path: str, name: str, prop: Dict[str, Any],
                 description: Optional[str]) -> _Field:
    lo, hi = prop.get("minimum"), prop.get("maximum")
    if not isinstance(lo, int) or not isinstance(hi, int):
        raise SchemaError(
            "%s: a numeric field needs integer 'minimum' and 'maximum' to become a score" % path)
    if hi < lo:
        raise SchemaError("%s: 'maximum' %d is below 'minimum' %d" % (path, hi, lo))
    span = hi - lo + 1
    if span > MAX_SCORE_LEVELS:
        raise SchemaError(
            "%s: %d levels exceeds MAX_SCORE_LEVELS=%d; narrow the range or use an enum"
            % (path, span, MAX_SCORE_LEVELS))
    question = {
        "type": "score",
        "instructions": description or ("Score `%s` from %d to %d" % (name, lo, hi)),
        "criteria": [str(v) for v in range(lo, hi + 1)],
    }
    return _Field(name=name, kind="score", question=question, minimum=lo)

