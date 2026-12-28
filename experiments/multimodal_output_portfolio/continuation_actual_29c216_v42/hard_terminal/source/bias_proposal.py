"""One restricted 94-bias proposal, using the actual new-law GC reverse.

No graph replay, target, encoder, native or codec call is made here. Full
forward/reverse origin and new endpoint acceptance remain caller obligations.
"""
from fractions import Fraction
import numpy as np
import gc_contract as C
import modal_proposals as proposals
from natural400_common import checked, owned

STEP = 1.0 / 16.0


def propose(base, owner, control, reverse, *, source_sha, retain):
    current = proposals.arrays(owner, control)
    if (reverse["parameter_order"] != proposals.NAMES
            or type(reverse["columns"]) is not tuple or len(reverse["columns"]) != 5
            or tuple(x["value"]["column"] for x in reverse["columns"]) != C.COLUMNS):
        raise ValueError("The same actual complete GC five-column reverse")
    matrix = reverse["parameter_matrix"]
    checked(matrix, (16255, 5), "Actual global parameter columns")
    pars = reverse["columns"][0]["value"]["parameters"]
    if set(pars) != set(proposals.NAMES):
        raise ValueError("Every original parameter block is present")
    for name in proposals.NAMES:
        checked(pars[name], current[name].shape, "Actual J column " + name)
    packed = owned(np.concatenate([pars[n].reshape(-1) for n in proposals.NAMES]))
    C.same(packed, owned(matrix[:, 0]), "J parameter column, not a quality column")
    g = owned(pars["T_bias"][0])
    C.keep(retain, "text-law.original_J_bias_column", {"gradient": g,
        "original_J_column_receipt": reverse["columns"][0]["receipt"],
        "fixed_parameter_family": "only T_bias slot0; 94 words",
        "hard_codec_gradient": False})
    if g.shape != (94,) or np.max(np.abs(g), initial=0.0) > 2.0 ** 20:
        raise ValueError("Predeclared finite local-gradient magnitude")
    scale = max(1.0, float(np.max(np.abs(g), initial=0.0)))
    directions = {name: np.zeros_like(current[name]) for name in proposals.NAMES}
    directions["T_bias"][0] = g / scale
    directions = {name: owned(value) for name, value in directions.items()}
    C.keep(retain, "text-law.complete_94_bias_direction", {"directions": directions,
        "scale": scale, "step": STEP, "F64_not_F32_owner": True,
        "zero_gradient_is_allowed_and_not_replaced": True})

    def original_proposal():
        return proposals.propose(base, owner, control, directions, step=STEP,
            proposal_source="continuous_surrogate_VJP", proposal_source_sha256=source_sha,
            retain=lambda value: C.keep(retain, "text-law.original_proposal_part", value))

    candidate = C.call(retain, "text-law.original_restricted_proposal", original_proposal)
    new = proposals.arrays(candidate["actuator"], candidate["critic"])
    for name in proposals.NAMES:
        if name != "T_bias":
            C.same(current[name], new[name], "Frozen non-bias block " + name)
    C.same(owned(current["T_bias"][1:]), owned(new["T_bias"][1:]), "Frozen other three bias slots")
    delta = tuple(Fraction.from_float(float(b)) - Fraction.from_float(float(a))
                  for a, b in zip(current["T_bias"][0], new["T_bias"][0]))
    dot = sum((Fraction.from_float(float(x)) * d for x, d in zip(g, delta)), Fraction())
    result = {"candidate": candidate, "J_word_gradient": g, "exact_F64_word_displacement": delta,
        "exact_word_proxy_dot": dot, "positive_proxy_filter": dot > 0,
        "parameter_family": "T_bias[0,:] only", "step": STEP,
        "old_gc_provenance_name_is_only_continuous_surrogate_VJP": True,
        "new_semantics": "fixed-two-output-law real-expression probability gradient",
        "uniform_gradient_error_or_hard_gain_proved": False,
        "full_new_144_payload_endpoint_required_even_for_zero_direction": True,
        "automatic_adoption": False}
    C.keep(retain, "text-law.restricted_proposal.complete_return", result)
    return result
