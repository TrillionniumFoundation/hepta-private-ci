"""Explicit terminal meanings; no hard decoder or target is opened here."""
from dataclasses import dataclass
from fractions import Fraction as F
from rational_intervals import exact_tuple, rational


@dataclass(frozen=True)
class AffineAnchor:
    anchor_value: F
    anchor_output: tuple
    gradient: tuple
    anchor_identity: str
    terminal_definition_identity: str

    def validate(self):
        rational(self.anchor_value)
        if type(self.anchor_output) is not tuple or not self.anchor_output:
            raise ValueError("Complete declared terminal output coordinates")
        exact_tuple(self.anchor_output, len(self.anchor_output), "anchor")
        exact_tuple(self.gradient, len(self.anchor_output), "fixed gradient")
        for value in (self.anchor_identity, self.terminal_definition_identity):
            if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise ValueError("Fixed anchor/terminal definition identities")
        return self


def affine_forward(anchor, output):
    """Exact gradient of this *new fixed affine terminal*, not of hard quality."""
    if type(anchor) is not AffineAnchor:
        raise TypeError("Declared anchor")
    anchor.validate()
    output = exact_tuple(output, len(anchor.anchor_output), "current output")
    value = anchor.anchor_value + sum((g*(v-v0) for g, v, v0 in
        zip(anchor.gradient, output, anchor.anchor_output)), F())
    return {"value": value, "output_gradient": anchor.gradient,
        "anchor_identity": anchor.anchor_identity,
        "terminal_definition_identity": anchor.terminal_definition_identity,
        "kind": "fixed_affine_terminal", "hard_gradient": False,
        "anchor_recreated_per_FD_point": False}


def retained_hard_constant(value, *, score_identity):
    """A fixed-payoff objective has no generator-output edge by definition.

    This does not claim a uniform hard-codec plateau around an actual owner.
    Such a claim needs independent strict decision/quantization margins.
    """
    rational(value)
    if type(score_identity) is not str or len(score_identity) != 64:
        raise ValueError("Retained hard score identity")
    return {"value": value, "score_identity": score_identity,
        "kind": "retained_hard_constant", "output_gradient": None,
        "hard_codec_plateau_proved": False, "generator_gradient": "absent_by_definition"}


def require_smooth_terminal(result, *, output_identity, definition_identity):
    """Typed port for a future full vector study; no automatic STE promotion."""
    if (type(result) is not dict or result.get("kind") not in
            ("declared_smooth_terminal", "fixed_affine_terminal")
            or result.get("output_identity") != output_identity
            or result.get("terminal_definition_identity") != definition_identity
            or result.get("hard_gradient") is not False):
        raise ValueError("Explicit smooth terminal/output contract required")
    if "value" not in result or "output_gradient" not in result:
        raise ValueError("Actual value and complete four-output cotangent")
    return result
