"""Authorize one identified batch of simulated development readouts, never a tool action."""
from dataclasses import asdict

import numpy as np

from prefix import root
from withdrawal.authority import Answer, Plan, View, check

from .transport import PIN

BEFORE = ("corrected", "retain_old")
BASE = ("gpt",)
AFTER = ("reconstructed",)
MODEL_BYTES = 3 * 8 * 65 * 4


def bundle(manifest, names):
    entries = [(name, manifest["models"][name]) for name in names]
    # The reserved -1 signals abstention. Only numerical batch admission is recorded.
    return Answer(root(entries), sum(r["rows"] for _, r in entries), -1)


def make_plan(manifest):
    check(root(manifest) == PIN, "unregistered plan")
    first = (bundle(manifest, BEFORE), None, bundle(manifest, BASE), None)
    second = (None, None, bundle(manifest, AFTER), None)
    return Plan("retail", PIN, ("registered", "feedback_rebuilt"), (first, second))


def package(models, view, nonce):
    meta = dict(pin=PIN, view=asdict(view), names=list(models), nonce=nonce)
    return meta, b"".join(np.asarray(w, dtype="<i4").tobytes() for w in models.values())


def admit(service, manifest, meta, body):
    check(set(meta) == {"pin", "view", "names", "nonce"} and meta["pin"] == PIN, "wrong registration")
    proposed = View(**meta["view"])
    check(proposed == service.view(), "old view")
    names = tuple(meta["names"])
    check(len(body) == MODEL_BYTES * len(names) and names in (BEFORE, BASE, AFTER), "wrong bundle")
    expected = bundle(manifest, names)
    check(proposed.commitment == root(asdict(expected)), "wrong dependency")
    arrays = np.frombuffer(body, dtype="<i4").reshape(len(names), 3, 8, 65)
    models = {name: w.tolist() for name, w in zip(names, arrays, strict=True)}
    check(all(root(w) == manifest["models"][name]["heads"] for name, w in models.items()),
          "wrong coefficients")
    nonce = meta["nonce"]
    check(type(nonce) is int and 0 <= nonce < 2**62, "nonce")
    check(service.commit(7, 2 * nonce, proposed) == expected, "admission")
    return proposed, models


def release(service, view, nonce):
    service.commit(7, 2 * nonce + 1, view)
