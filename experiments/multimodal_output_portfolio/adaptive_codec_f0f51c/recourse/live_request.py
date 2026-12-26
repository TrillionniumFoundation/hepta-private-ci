"""Request-local causal interface. No label, hidden signal, or outcome table enters serve()."""

from dataclasses import dataclass

import numpy as np
import torch
from delivery import append
from media import Observation, features

import nine_data as nd
import recursive_value as rv
from outcome import combine, encode, render
from policy_tree import BUDGET, MENU, PATHS, A, V


@dataclass(frozen=True)
class Initial:
    audio: np.ndarray
    visual: np.ndarray
    letter: int

    def open(self):
        if (
            self.audio.shape != (12, 800)
            or self.audio.dtype != np.int16
            or self.visual.shape != (12, 32, 32, 3)
            or self.visual.dtype != np.uint8
        ):
            raise ValueError("expected a 1.2 second prefix")
        if type(self.letter) is not int or self.letter not in (-1, 0, 1, 2, 3):
            raise ValueError("unknown letter")
        return Observation(
            self.audio[None],
            self.visual[None],
            self.visual[None, 11],
            np.array([self.letter]),
            0,
        )


class Account:
    def __init__(self, speech, video):
        self.blocks = (speech, video)
        self.spent = 0
        self.path = ()
        self.closed = False

    def purchase(self, g):
        if (
            self.closed
            or type(g) is not int
            or g not in (1, 2)
            or g in self.path
            or self.spent + 2 * g > BUDGET
        ):
            raise ValueError("unknown purchase")
        self.spent += 2 * g
        self.path = (*self.path, g)
        return self.blocks[g - 1].copy()

    def settle(self, j):
        if self.closed or type(j) is not int or not 0 <= j < len(MENU):
            raise ValueError("invalid receipt")
        action = MENU[j]
        total = self.spent + sum(src != 0 for src in action.source)
        if action.path != self.path or total != action.cost or total > BUDGET:
            raise ValueError("inconsistent charges")
        self.closed = True
        self.spent = total


def request(raw, i, reveal):
    if type(reveal) is not bool:
        raise ValueError("disclosure")
    cue = int(nd.LETTER[raw["script"][i]]) if reveal else -1
    return Initial(
        raw["wav"][i, :12].copy(), raw["frames"][i, :12].copy(), cue
    ), Account(raw["wav"][i, 12:16], raw["frames"][i, 12:16])


def vector(obs, stats):
    mean, sd = stats
    letter = int(obs.revealed[0])
    signal = np.clip((features(obs) - mean[obs.mask]) / sd[obs.mask], -5, 5)
    cue = np.equal(np.arange(4), letter).astype(float)[None]
    allowed = (
        nd.WHITELIST[letter : letter + 1]
        if letter >= 0
        else np.ones((1, 9), dtype=bool)
    )
    return torch.as_tensor(np.column_stack((signal, cue)), dtype=nd.T), torch.as_tensor(
        allowed
    )


def symbol(g, obs, new, cut):
    if g == A:
        return int(rv.novelty(obs.audio[:, -4:], new[None])[0] >= cut[1])
    if g == V:
        return int(rv.displacement(obs.initial, new[None])[0] >= cut[2])
    raise ValueError("unexpected channel")


def root(initial, obs, cut):
    return int(rv.movement(obs.visual)[0] >= cut[0]) + 2 * int(initial.letter >= 0)


@torch.no_grad()
def serve(model, stats, cut, plan, initial, read):
    obs = initial.open()
    b = root(initial, obs, cut)
    path = ()
    outputs = {}
    state = None
    signals = []

    def advance(grant):
        nonlocal state
        x, allow = vector(obs, stats)
        state, pred = model.step(
            x, torch.tensor([grant]), torch.tensor([obs.mask]), state
        )
        outputs[PATHS.index(path)] = render(obs, allow, pred)

    def purchase(g, watch):
        nonlocal obs, path
        if g in path or type(watch) is not bool:
            raise ValueError("grant order")
        new = read(g)
        event = symbol(g, obs, new, cut) if watch else None
        signals.append(event)
        obs = append(obs, g, new)
        path = (*path, g)
        advance(g)
        return event

    advance(0)
    j, bits = plan[b].run(purchase)
    if path != MENU[j].path or bits != sum(s is not None for s in signals):
        raise ValueError("different execution history")
    return j, bits, encode(combine(outputs, j))
