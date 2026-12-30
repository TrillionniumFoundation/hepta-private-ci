"""Real scored-bank plans -> the already qualified stochastic finite TSV ABI."""
from dataclasses import dataclass
import hashlib
import struct

from .conditional_law import CellLaw, SCALE
from .portfolio_catalog import HORIZON, PROFILE, PRICE_SPEC, PaidQuery
from .return_contract import digest


@dataclass(frozen=True)
class FrozenGroup:
    raw: bytes
    bindings: tuple
    profile_words: tuple
    layers: tuple
    actions: tuple
    terminal: tuple
    plan_keys: tuple

    @property
    def input_sha256(self):
        return hashlib.sha256(self.raw).hexdigest()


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
        values = law.terminal_ticks(plan["image"], plan["video"])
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
    state_map = {"schema": "hepta.shared-capture-conditional-plan-map.v1",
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
