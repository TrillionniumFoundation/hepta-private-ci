"""Deliver the two priced signals via HIA and an unmodified Rust decision owner."""

import hashlib
import struct
import subprocess
import time

import numpy as np
import service as srv
import torch
from blend_rule import sample_weights
from delivery import append
from dispatch import packet_digests, receive
from live_request import request, root, vector
from media import scores, subset
from outcome import SENTENCES, decode, encode, render, utility
from policy_tree import MENU, PRICE
from recursive_value import estimate
from verify import finish

from priced import conditional, fixed, route

MODES = ("public-reuse", "choose")


def tables(mode):
    if mode not in MODES:
        raise ValueError("unsupported strategy")
    before = []
    after = []
    for b in range(4):
        entries = {0: 0} if b >= 2 else {}
        if mode == "choose":
            entries.update({2: 0, 3: 100})
        else:
            entries[1] = 100
        before.append(entries)
        after.append({0: 5, 1: 1})
    return {"before": before, "after": after}


def values(law, grades, sig, rules, mode):
    if mode not in MODES:
        raise ValueError("unknown model")
    j, bits = (
        fixed(law.b, sig, mode) if mode == "public-reuse" else route(law.b, sig, rules)
    )
    u = utility(grades)
    tab = estimate(law, u)
    p = sample_weights(law.actor)
    evidence = []
    for i in range(4):
        sel, w, mass = conditional(law, i, p)
        bought = (j[sel] != 0).astype(float)
        pre = bits[sel] - bought
        if (pre < 0).any():
            raise ArithmeticError("missing post-purchase payment")
        q = tab.q[i, :, 0]
        now = tab.conditional[i] @ (q - q * q) - PRICE * (w @ pre)
        selected = u[np.arange(len(u)), j]
        qt = (selected[sel] @ mass) / mass.sum(0)
        go = tab.conditional[i] @ (qt - qt * qt) - PRICE * (w @ bits[sel])
        if not go > now + 1e-12:
            raise ArithmeticError("no group value for purchasing")
        if mode == "choose":
            r = rules[i]
            if (
                not r["read"]
                or r["mode"] != "threshold"
                or abs(go - r["H"]) > 2e-14
                or abs(r["buy"] - bought @ w) > 2e-14
            ):
                raise ValueError("unsupported fitted threshold")
        evidence.append([float(now), float(go)])
    return evidence


def token(words, allowed):
    mask = allowed[0].numpy()
    y = np.where(mask, words[:9], -np.inf)
    return SENTENCES[int(y.argmax())]


def prior_event(mode, words, allowed, rule):
    scores = words[:9][allowed[0].numpy()]
    if len(scores) == 1:
        return 0, 0
    if mode == "public-reuse":
        return 1, 0
    gap = np.sort(scores)[-2:]
    return 2 + int(gap[1] - gap[0] < rule["limit"]), 1


@torch.no_grad()
def serve(proc, gate, program, levels, initial, account, stats, cut, rules, mode):
    obs = initial.open()
    b = root(initial, obs, cut)
    now, go = levels[b]
    x, allowed = vector(obs, stats)
    prev = bytes(32)
    candidates = []
    remaining = srv.EMIT + 2 * srv.REFINE
    nbits = 0
    for stage in (0, 1):
        proc.stdin.write(x.numpy().astype("<f8").tobytes())
        proc.stdin.flush()
        proposal = srv.readout(proc)
        candidates.append(proposal)
        stamp = receive(proc, 32)
        balance = struct.unpack("<Q", receive(proc, 8))[0]
        if not any(stamp) or stamp == prev or balance != remaining:
            raise ValueError("invalid physical transition")
        prev = stamp
        if stage == 0:
            event, nbits = prior_event(mode, proposal, allowed, rules[b])
            order = program.call("before", b, event)
            if order not in (0, 100):
                raise ValueError("bad order")
            g = int(order == 100)
            chosen = 0
        else:
            same = int(token(candidates[0], allowed) == token(proposal, allowed))
            nbits += 1
            chosen = program.call("after", b, same)
            if chosen not in (1, 5):
                raise ValueError("bad terminal")
            g = 0
        cost = gate.call("credits", stage, chosen)
        if cost != MENU[chosen].cost:
            raise ValueError("cost changed")
        # The two comparisons are root-aggregate counterfactuals. Terminal calls expose Emit only.
        level = now if stage == 0 else go
        proc.stdin.write(
            struct.pack("<Bdd4B", g, level, go if g else level, *MENU[chosen].source)
        )
        proc.stdin.flush()
        if receive(proc, 1)[0] != g:
            raise ArithmeticError("Rust disagrees")
        if not g:
            break
        block = account.purchase(g)
        extended = append(obs, g, block)
        x, again = vector(extended, stats)
        if not torch.equal(allowed, again):
            raise ValueError("cue changed")
        remaining -= srv.REFINE
    last, debit = receive(proc, 2)
    if last != stage or debit != cost:
        raise ArithmeticError("receipt")
    account.settle(chosen)
    final = srv.readout(proc)
    for sl, idx in zip(srv.PARTS, MENU[chosen].source, strict=True):
        np.testing.assert_array_equal(final[sl], candidates[idx][sl])
    # Three continuous heads always use initial observations, only text can change.
    out = render(obs, allowed, srv.heads(final))
    payload = encode(out)
    version, credit, used, seals = packet_digests(proc, payload)
    if (version, credit, used) != (
        stage + 1,
        remaining - srv.EMIT,
        srv.BEGIN + srv.EMIT + stage * srv.REFINE,
    ):
        raise ArithmeticError("accounting")
    decoded = decode(payload)
    for name in srv.FIELDS:
        np.testing.assert_array_equal(getattr(out, name), getattr(decoded, name))
    return chosen, nbits, decoded, seals, used


def live(binary, gate, program, levels, model, raw, stats, cut, rules, mode):
    n = len(raw["actor"])
    original = program.calls.copy()
    count = gate.calls["credits"]
    times = []
    seals = hashlib.sha256()
    macs = 0
    results = []
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(srv.header(model, 2 * n))
        for i in range(2 * n):
            start = time.perf_counter_ns()
            initial, account = request(raw, i % n, i >= n)
            j, bits, out, receipt, used = serve(
                proc, gate, program, levels, initial, account, stats, cut, rules, mode
            )
            times.append(time.perf_counter_ns() - start)
            seals.update(receipt)
            macs += used
            truth = subset(raw, slice(i % n, i % n + 1))
            results.append((j, bits, *scores(out, truth)[0]))
        finish(proc)
    panel = np.array(results)
    idx = panel[:, 0].astype(int)
    purchases = int(np.count_nonzero(idx))
    if (
        gate.calls["credits"] - count != len(idx) + purchases
        or program.calls["before"] - original["before"] != len(idx)
        or program.calls["after"] - original["after"] != purchases
    ):
        raise ArithmeticError("counts")
    return panel, {
        "requests": len(panel),
        "files": 4 * len(panel),
        "purchases": purchases,
        "revisions": int((idx == 5).sum()),
        "bits": int(panel[:, 1].sum()),
        "cost": sum(MENU[i].cost for i in idx),
        "digest": seals.hexdigest(),
        "macs": macs,
        "p50_p95_p99_ns": np.percentile(times, [50, 95, 99]).tolist(),
        "prices": levels,
    }
