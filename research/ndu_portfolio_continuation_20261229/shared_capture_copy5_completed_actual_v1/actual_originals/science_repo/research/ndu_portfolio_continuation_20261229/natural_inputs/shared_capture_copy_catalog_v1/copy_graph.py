"""New copy-aware terminal law; unchanged qualified stochastic ABI and nominal group."""
import hashlib
import struct
from fractions import Fraction

from shared_capture_conditional_selector_v1.conditional_law import CellLaw, SCALE
from .copy_catalog import HORIZON, PROFILE, PRICE_SPEC, PaidQuery
from shared_capture_conditional_selector_v1.return_contract import digest
from shared_capture_conditional_selector_v1.conditional_graph import FrozenGroup


def terminal_ticks(law, mode, video_count):
    if type(law) is not CellLaw or mode not in ("absent", "learned", "copy"):
        raise ValueError("fixed copy-aware law")
    if type(video_count) is not int or not 0 <= video_count <= 4:
        raise ValueError("fixed future output prefix")
    image = {"absent": Fraction(1), "learned": law.image_point, "copy": Fraction(0)}[mode]
    result = []
    for video in law.video_losses:
        utility = -image/2 - (sum(video[:video_count], Fraction(0)) + 4-video_count)/8
        exact = SCALE*utility
        tick = exact.numerator//exact.denominator
        if not -SCALE <= tick <= 0: raise ValueError("bounded terminal ticks")
        result.append(tick)
    return tuple(result)


def encode_group(query, law, plans):
    if type(query) is not PaidQuery or type(law) is not CellLaw or not 1 <= len(plans) <= 5:
        raise ValueError("bounded typed empirical comparison")
    m, n = len(plans), len(law.capture_ids)
    if not 1 <= n <= 21:
        raise ValueError("fixed capture support")
    # One root, seven subsequent states per plan, at most 105 terminal atoms.
    layers = (0,) + tuple(k for k in range(1, HORIZON) for _ in plans) + (HORIZON,) * (m * n)
    actions = [[] for _ in layers]
    terminal = [0] * len(layers)

    def path_state(slot, plan):
        return 0 if slot == 0 else 1 + (slot - 1) * m + plan

    def leaf(plan, atom):
        return 1 + (HORIZON - 1) * m + plan * n + atom

    for index, plan in enumerate(plans):
        values = terminal_ticks(law, plan["image_mode"], plan["video"])
        for atom, value in enumerate(values):
            terminal[leaf(index, atom)] = value
        for slot, step in enumerate(plan["steps"]):
            fee = step["fee_rate_ticks"]
            if type(fee) is not int or not 0 <= fee <= 312_500_000:
                raise ValueError("declared rate bound 1/32 at scale 1e10")
            outcomes = (tuple((1, leaf(index, atom)) for atom in range(n)) if slot == HORIZON - 1
                        else ((1, path_state(slot + 1, index)),))
            actions[path_state(slot, index)].append((fee, outcomes))
    actions = tuple(tuple(row) for row in actions)
    state_map = {"schema": "hepta.shared-capture-copy-plan-map.v1",
                 "query": query.identity(), "law": law.generation, "plans": plans,
                 "support_captures": list(law.capture_ids), "risk_reveal": "last generation stage"}
    bindings = (query.objective_digest, query.model_family_generation, digest(PRICE_SPEC), digest(state_map))
    words = tuple(struct.pack(">d", x).hex() for x in PROFILE)
    count_a = sum(map(len, actions))
    count_o = sum(len(outcomes) for row in actions for _, outcomes in row)
    records = [["HEPTA_STOCHASTIC_FINITE_NDU_V1"], ["BIND", *bindings], ["PROFILE", *words],
               ["GRAPH", HORIZON + 1, len(layers), count_a, count_o, 0, SCALE]]
    for state, (layer, row) in enumerate(zip(layers, actions)):
        records.append(["NODE", state, layer, len(row)])
        if not row:
            records.append(["TERMINAL", state, terminal[state]])
        for order, (fee, outcomes) in enumerate(row):
            records.append(["ACTION", state, order, fee, len(outcomes)])
            records.extend(["OUTCOME", state, order, atom, count, target]
                           for atom, (count, target) in enumerate(outcomes))
    raw = ("\n".join("\t".join(map(str, row)) for row in records) + "\n").encode("ascii")
    if len(raw) > 2_097_152 or max(layers.count(k) for k in range(HORIZON + 1)) > 128:
        raise ValueError("original native input/width cap")
    return FrozenGroup(raw, bindings, words, layers, actions, tuple(terminal),
                       tuple(plan["key"] for plan in plans))
