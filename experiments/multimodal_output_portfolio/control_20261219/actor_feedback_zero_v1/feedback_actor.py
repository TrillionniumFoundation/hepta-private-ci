"""Explicit public-frame residual; all generator methods delegate to the fixed base."""

from collections import Counter
from pathlib import Path
import types

from frozen_boundary_support import need


ROUTE = "last-public-output-feedback-residual-v1"
RECORD_SCHEMA = "neural-media-actual-tree-text-memory-public-feedback-v1"
MARKOV_DESCRIPTION = "persistent encoder c, public h and latest emitted-output feedback; actor reads h and public frame"


class FeedbackActor:
    def __init__(self, base, torch, words):
        self.base, self.torch, self.words = base, torch, words
        self.residual = torch.nn.Parameter(torch.zeros((5, 20), dtype=torch.float32, device="cpu"))
        self.counts, self.frames = Counter(), []
        for parameter in base.parameters():
            parameter.requires_grad_(False)

    def initial(self, embedding, mask):
        self.counts["initial"] += 1
        return self.base.initial(embedding, mask)

    def head(self, h, mode, innovation=0):
        self.counts["head"] += 1
        return self.base.head(h, mode, innovation)

    def advance(self, h, action, observation, remaining, mask):
        self.counts["advance"] += 1
        return self.base.advance(h, action, observation, remaining, mask)

    def continuous_forward(self, h, remaining, mask, action, observation):
        torch = self.torch
        need(type(action) is int and action in range(4) and remaining == 1,
             "already executed public action at H2 successor")
        need(tuple(h.shape) == (16,) and tuple(mask.shape) == (4,)
             and h.dtype == mask.dtype == torch.float32 and h.device.type == mask.device.type == "cpu"
             and bool(torch.isfinite(h).all()) and bool(((mask == 0) | (mask == 1)).all()),
             "fixed finite public actor input")
        need(tuple(observation.shape) == (16,) and observation.dtype == torch.float32
             and observation.device.type == "cpu" and bool(torch.isfinite(observation).all()),
             "actual finite public output feedback")
        onehot = h.new_tensor([int(i == action) for i in range(4)])
        features = torch.cat((onehot, observation))
        extra = h.new_tensor([remaining / 2, (2 - remaining) / 2])
        base_preactivation = self.base.linear("policy", torch.cat((h, extra, mask)))
        residual = torch.nn.functional.linear(features, self.residual)
        nonlinear = torch.tanh(base_preactivation + residual)
        probability = torch.softmax(1.5 * nonlinear, dim=0)
        self.counts["successor_policy"] += 1
        return probability, {"features": features, "base_preactivation": base_preactivation,
                             "residual": residual, "tanh": nonlinear}

    def policy(self, h, remaining, mask, last_action=None, observed_feedback=None):
        if last_action is None:
            need(remaining == 2 and observed_feedback is None, "root has no previous refinement")
            self.counts["root_policy"] += 1
            probability = self.base.policy(h, remaining, mask)
            frame = {"kind": "root_legacy_route", "last_action": None}
        else:
            # Always execute this branch at zero residual weights; no zero shortcut.
            probability, trace = self.continuous_forward(h, remaining, mask, last_action, observed_feedback)
            frame = {"kind": "observed_public_refinement", "last_action": last_action,
                     "feedback_f32_hex": self.words(observed_feedback).hex(),
                     "features_f32_hex": self.words(trace["features"]).hex(),
                     "base_preactivation_f32_hex": self.words(trace["base_preactivation"]).hex(),
                     "tanh_f32_hex": self.words(trace["tanh"]).hex(),
                     "residual_f32_hex": self.words(trace["residual"]).hex()}
        frame.update(state_f32_hex=self.words(h).hex(), policy_f32_hex=self.words(probability).hex(),
                     remaining=remaining)
        self.frames.append(frame)
        return probability


def tree_api(core, builder_path):
    scope = dict(core.__dict__)
    raw = Path(builder_path).read_bytes()
    exec(compile(raw, str(builder_path), "exec"), scope)
    def recorder(tree):
        result = core.text_memory_tree_record(tree)
        result.update(schema=RECORD_SCHEMA, actor_route=ROUTE, markov_state=MARKOV_DESCRIPTION)
        return result
    members = dict(core.__dict__)
    members.update(build_tree_text_memory=scope["build_tree_text_memory"], text_memory_tree_record=recorder)
    return types.SimpleNamespace(**members)


def original_record_projection(record):
    need(record["source_record_schema"] == RECORD_SCHEMA and record["actor_route"] == ROUTE
         and record["markov_state"] == MARKOV_DESCRIPTION, "explicit new actor metadata")
    result = dict(record)
    del result["actor_route"]
    result["source_record_schema"] = "neural-media-actual-tree-text-initial-memory-v1"
    result["markov_state"] = "persistent encoder c plus current public h; actor uses original h only"
    return result
