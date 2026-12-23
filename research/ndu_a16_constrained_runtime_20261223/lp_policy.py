"""Continuous public-history policies for the explicitly admitted a16 model."""
from dataclasses import dataclass
from fractions import Fraction as F
from a16_model_types import ACTIONS, ProposalFiniteModel, digest, need

@dataclass(frozen=True)
class ContinuousPublicPolicy:
    model_identity: str
    rows: tuple

    def __post_init__(self):
        need(digest(self.model_identity), "Exact model identity")
        need(type(self.rows) is tuple and 1 <= len(self.rows) <= 72,
             "Immutable complete continuous policy")
        names = []
        for row in self.rows:
            need(type(row) is tuple and len(row) == 2, "Immutable policy row")
            sid, probabilities = row
            need(digest(sid), "Exact state identity")
            need(type(probabilities) is tuple and len(probabilities) == 5
                 and all(type(x) is F and F(1, 16) <= x <= F(3, 4)
                         for x in probabilities)
                 and sum(probabilities, F(0)) == 1, "Exact positive-floor probabilities")
            names.append(sid)
        need(names == sorted(set(names)), "Unique canonically ordered policy states")

    def validate_for(self, model):
        need(type(model) is ProposalFiniteModel
             and self.model_identity == model.identity
             and tuple(s for s, _ in self.rows) == tuple(sorted(n.state_id for n in model.nodes)),
             "Policy bound to this exact full model and all public states")
        return self

    def actor_view(self, model):
        self.validate_for(model)
        nodes = {n.state_id: n for n in model.nodes}
        return ContinuousActorTable(self.model_identity,
            tuple(sorted((nodes[s].public_inputs, p) for s, p in self.rows)))

    def count16(self):
        rows = []
        for sid, probability in self.rows:
            units = tuple(16 * x for x in probability)
            if not all(x.denominator == 1 for x in units):
                return None
            rows.append((sid, tuple(x.numerator for x in units)))
        return tuple(rows)

@dataclass(frozen=True)
class ContinuousActorTable:
    compatible_model_identity: str
    rows: tuple

    def __post_init__(self):
        need(digest(self.compatible_model_identity), "Exact compatible model identity")
        need(type(self.rows) is tuple and 1 <= len(self.rows) <= 72, "Immutable actor table")
        keys = []
        for row in self.rows:
            need(type(row) is tuple and len(row) == 2, "Immutable actor row")
            key, p = row
            need(type(key) is bytes and 1 <= len(key) <= 16384
                 and type(p) is tuple and len(p) == 5
                 and all(type(x) is F and F(1, 16) <= x <= F(3, 4) for x in p)
                 and sum(p, F(0)) == 1, "Only public input bytes and exact probabilities")
            keys.append(key)
        need(keys == sorted(set(keys)), "Unique public lookup keys")

    def choose(self, public_input_bytes, compatible_model_identity):
        need(type(public_input_bytes) is bytes
             and compatible_model_identity == self.compatible_model_identity,
             "Actual public input and fixed compatible model identity")
        table = dict(self.rows)
        need(public_input_bytes in table, "Unknown public history is rejected")
        return table[public_input_bytes]

def original_policy(model):
    need(type(model) is ProposalFiniteModel, "Exact admitted model type")
    kernels = {(k.state_id, k.action): k for k in model.kernels}
    return ContinuousPublicPolicy(model.identity, tuple(
        (sid, tuple(F(kernels[sid, a].original_units, 16) for a in ACTIONS))
        for sid in sorted(n.state_id for n in model.nodes)))
