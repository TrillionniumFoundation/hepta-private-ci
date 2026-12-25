"""Shared row-wise physical operators. No target, label, critic, saved tree or sampler."""
from dataclasses import dataclass, replace
import torch
from forward_ledger import BUDGET, ROUTE_MACS, finite, need, raw, word_hex


@dataclass(frozen=True)
class State:
    h: object
    text_logits: object
    image_logits: object
    probability: object
    image: object
    token: object
    used: tuple
    spent: int
    route: str


@dataclass(frozen=True)
class Decision:
    before: State
    after: State
    context: object
    feature: object
    logits: object
    probability: object
    legal: tuple


def draft_row(model, inputs, ledger):
    finite(inputs, "input")
    need(tuple(inputs.shape) == (1, 128) and ((inputs >= 0) & (inputs <= 1)).all()
         and ((inputs[:, 64:] == 0) | (inputs[:, 64:] == 1)).all()
         and (inputs[:, :64][inputs[:, 64:] == 0] == 0).all(), "public_input")
    need(not model.training and not torch.is_grad_enabled()
         and not any(p.requires_grad for p in model.parameters()), "frozen_eval")
    need(tuple(model.mean.shape) == tuple(model.scale.shape) == (96,)
         and (model.scale >= 1e-3).all(), "fixed_actor_coordinates")
    first = ledger.returned_macs
    h, tl, il, _, p0, expanded = model.draft(inputs)
    need(ledger.returned_macs - first == 5792, "draft_macs")
    return State(h, tl[:, None, :], il[:, None, :], p0[:, None, :],
                 expanded[:, :1, :].clone(), None, (False, False), 5792, "")


def choose_token(state, token):
    need(state.token is None and type(token) is int and 0 <= token < 10
         and tuple(state.probability.shape) == (1, 1, 10), "token_selection")
    return replace(state, token=token)


def actor_row(model, state, ledger):
    profiles = {"": ((False, False), 5792), "T": ((True, False), 9280), "I": ((False, True), 11008)}
    need(state.route in profiles and (state.used, state.spent) == profiles[state.route]
         and type(state.token) is int and 0 <= state.token < 10, "actor_history")
    legal = (True, not state.used[0], not state.used[1])
    need(state.spent + 288 <= BUDGET and all(not legal[a] or state.spent + 288 + fee
         + (288 if not state.used[2 - a] else 0) <= BUDGET
         for a, fee in ((1, 3200), (2, 4928))), "legal_menu_reserved")
    tokens = torch.tensor([[state.token]], dtype=torch.int64)
    context = model.context(state.h, tokens, state.image)
    feature = model.features(context, state.probability, tokens, state.used, state.spent)
    finite(context, "context")
    finite(feature, "feature")
    need(tuple(context.shape) == (1, 1, 90) and tuple(feature.shape) == (1, 1, 96), "row_context_shape")
    logits, probability = ledger.actor(feature, "actor" + state.route if state.route else "actor0", legal)
    return Decision(state, replace(state, spent=state.spent + 288), context, feature, logits, probability, legal)


def advance_row(model, decision, action, ledger):
    need(type(decision) is Decision and type(action) is int and action in (1, 2)
         and decision.legal[action], "legal_refinement")
    state = decision.after
    first = ledger.returned_macs
    if action == 1:
        text_logits = state.text_logits + model.mlp("text_refiner", decision.context)
        probability = text_logits.softmax(-1)
        finite(probability, "text_probability")
        out = replace(state, text_logits=text_logits, probability=probability, token=None,
                      used=(True, state.used[1]), route=state.route + "T", spent=state.spent + 3200)
        fee = 3200
    else:
        image_logits = state.image_logits + model.mlp("image_refiner", decision.context)
        image = image_logits.sigmoid()
        finite(image, "image")
        out = replace(state, image_logits=image_logits, image=image, used=(state.used[0], True),
                      route=state.route + "I", spent=state.spent + 4928)
        fee = 4928
    need(ledger.returned_macs - first == fee and out.spent <= BUDGET, "refinement_cost")
    return out


def terminal(state):
    route = state.route or "STOP"
    need(route in ROUTE_MACS and state.spent == ROUTE_MACS[route]
         and type(state.token) is int and 0 <= state.token < 10, "terminal_route_cost")
    expected = {"STOP": (False, False), "T": (True, False), "I": (False, True),
                "TI": (True, True), "IT": (True, True)}
    need(state.used == expected[route], "terminal_used")
    image = state.image[0, 0].detach().contiguous().clone()
    finite(image, "terminal_image")
    need(tuple(image.shape) == (64,) and ((image >= 0) & (image <= 1)).all()
         and raw(image) == raw(state.image), "terminal_payload_unchanged")
    return dict(route=route, token=state.token, macs=state.spent, used=list(state.used),
                image_f64_le_hex=word_hex(image)), image


def decision_record(decision):
    s = decision.before
    return dict(state="actor" + s.route if s.route else "actor0", token=s.token,
                used=list(s.used), legal=list(decision.legal), spent_before=s.spent,
                spent_after=decision.after.spent, feature_f64_le_hex=word_hex(decision.feature),
                image_before_f64_le_hex=word_hex(s.image), logits_f64_le_hex=word_hex(decision.logits),
                probability_f64_le_hex=word_hex(decision.probability))

