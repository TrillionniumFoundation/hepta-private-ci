"""Typed semantic-object input port."""
from dataclasses import dataclass
import unicodedata

SELECTOR_WEIGHTS=(1,1,1,1,1,1)
SELECTOR_BIAS=-5
RELATIONS=("any","left_of","right_of","above","below","inside")


def _text(value):
    if type(value) is not str or not value or len(value.encode()) > 512:
        raise ValueError("bounded nonempty text required")
    normalized = " ".join(unicodedata.normalize("NFC", value).casefold().split())
    if not normalized or len(normalized.encode()) > 512:
        raise ValueError("bounded nonempty normalized text required")
    return normalized


def _int(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("integer outside declared input domain")
    return value


@dataclass(frozen=True)
class Node:
    uid: str
    role: str
    label: str
    bounds: tuple
    enabled: bool = True
    visible: bool = True

    def __post_init__(self):
        for x in (self.uid, self.role, self.label):
            _text(x)
        if type(self.bounds) is not tuple or len(self.bounds) != 4:
            raise ValueError("immutable four-coordinate bounds required")
        x0, y0, x1, y1 = tuple(_int(x, -16384, 16384) for x in self.bounds)
        if x1 <= x0 or y1 <= y0 or type(self.enabled) is not bool or type(self.visible) is not bool:
            raise ValueError("positive bounds and explicit Boolean flags required")


@dataclass(frozen=True)
class Frame:
    revision: int
    observed_ns: int
    width: int
    height: int
    nodes: tuple

    def __post_init__(self):
        _int(self.revision, 0, 2**63-1)
        _int(self.observed_ns, 0, 2**63-1)
        _int(self.width, 1, 16384)
        _int(self.height, 1, 16384)
        if type(self.nodes) is not tuple or len(self.nodes) > 256 or any(not isinstance(n, Node) for n in self.nodes):
            raise ValueError("at most 256 immutable observed nodes required")
        if len({n.uid for n in self.nodes}) != len(self.nodes):
            raise ValueError("duplicate object identity")


@dataclass(frozen=True)
class Goal:
    role: str
    label: str
    relation: str = "any"
    reference_role: str | None = None
    reference_label: str | None = None

    def __post_init__(self):
        _text(self.role)
        _text(self.label)
        if self.relation not in RELATIONS:
            raise ValueError("unsupported relation")
        if self.relation == "any":
            if self.reference_role is not None or self.reference_label is not None:
                raise ValueError("any relation has no reference")
        else:
            _text(self.reference_role)
            _text(self.reference_label)


def relation_holds(a, b, kind):
    if kind == "any":
        return True
    x0, y0, x1, y1 = a
    u0, v0, u1, v1 = b
    return {"left_of": x1 <= u0, "right_of": x0 >= u1, "above": y1 <= v0,
            "below": y0 >= v1, "inside": u0 <= x0 < x1 <= u1 and v0 <= y0 < y1 <= v1}[kind]


def select(frame, goal):
    """Apply one affine threshold to each object; abstain on ambiguity."""
    if not isinstance(frame, Frame) or not isinstance(goal, Goal):
        raise ValueError("typed frame and goal required")
    ref = None
    if goal.relation != "any":
        refs = [n for n in frame.nodes if n.visible and _text(n.role) == _text(goal.reference_role)
                and _text(n.label) == _text(goal.reference_label)]
        if len(refs) != 1:
            return (), "ambiguous" if refs else "missing"
        ref = refs[0]
    candidates = []
    for n in frame.nodes:
        x0, y0, x1, y1 = n.bounds
        features = (int(_text(n.role) == _text(goal.role)), int(_text(n.label) == _text(goal.label)),
                    int(n.enabled), int(n.visible),
                    int(n.uid != ref.uid and relation_holds(n.bounds, ref.bounds, goal.relation)) if ref else 1,
                    int(0 <= x0 < x1 <= frame.width and 0 <= y0 < y1 <= frame.height))
        if sum(w*x for w, x in zip(SELECTOR_WEIGHTS, features)) + SELECTOR_BIAS >= 1:
            candidates.append(n)
    return tuple(candidates), "candidate" if len(candidates) == 1 else "ambiguous" if candidates else "missing"
