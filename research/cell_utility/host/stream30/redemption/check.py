"""Rebuild choice-by-choice after service. No crossover information reaches a strategy."""
from collections import Counter

from ..credit.ledger import learning
from ..switching.policy import forecast


def audit(events, receipt, code):
    mode = code[0]
    out = Counter()
    previous, loans = {}, {}
    tallies = []
    pending = None
    for event in events:
        if event[0] == "boundary":
            assert pending is None
            previous, loans = {}, {}
        elif event[0] == "receipt":
            assert pending and event[1] == learning(pending[0])
            if event[1]:
                previous[pending[0]] = pending[1:]
        elif event[0] == "service":
            assert pending is None
            n = len(tallies)
            i = n % 12
            visible = {k: p for k, p in previous.items() if k != 8 or i == 11}
            history = [(e, m) for _, (e, m, _) in sorted(visible.items())]
            entry, method = event[2], event[4]
            base = forecast("R", entry, history)
            shared = forecast("Q", entry, history)
            if mode in "BU":
                debt = 0
                for j, (r, a) in loans.items():
                    if j in visible:
                        _, actual, used = visible[j]
                        debt += int(actual == r)-int(used if mode == "U" else actual == a)
                    else:
                        debt += 1
                assert debt <= 1
                guess = shared if debt < 1 else base
                out["blocked"] += int(debt == 1 and shared != base)
                if guess != base:
                    loans[i] = base, guess
            else:
                guess = None if mode == "Z" else base
            assert event[1][1] == (entry, guess)
            label, receipt_ns, service_ns, ready_ns = receipt[n]
            took = label == "taken"
            assert not took or guess == method
            out["accepted_used"] += int(took and learning(i))
            out["predicted_not_taken"] += int(guess == method and not took)
            out["unearned"] += int(mode in "BU" and guess != base and
                                     guess == method and not took and learning(i))
            pending = (i, entry, method, took)
            tallies.append((entry, method, base, guess, took, receipt_ns, service_ns, ready_ns))
            continue
        else:
            raise ValueError("event")
        pending = None
    assert pending is None and len(tallies) == len(receipt)
    return out, tallies


def compare(current, ref, mode):
    """Only the post-run auditor sees both nonsimultaneous traces."""
    total = Counter()
    per = []
    for i, (x, r) in enumerate(zip(current, ref, strict=True)):
        if i % 12 == 0:
            delta = worst = full = 0
            per.append(Counter())
        assert x[:3] == r[:3] and r[2] == r[3]
        e, y, local, offer, h, claim, wait, ready = x
        alt = r[4]
        assert not alt or local == y
        changed = local != offer
        g = "change" if changed else "same"
        low = -int(h)
        high = int(local == y)-int(h)
        value = int(alt)-int(h)
        assert low <= value <= high
        total[g+"_n"] += 1
        total[g+"_lower"] += low
        total[g+"_upper"] += high
        total[g+"_loss"] += value
        total[g+"_both"] += int(alt and h)
        total[g+"_only_r"] += int(alt and not h)
        total[g+"_only_arm"] += int(not alt and h)
        total[g+"_receipt"] += claim-r[5]
        total[g+"_wait"] += wait-r[6]
        total[g+"_ready"] += ready-r[7]
        full += value
        if changed:
            delta += value
            worst += high
        assert delta <= worst
        if mode == "U":
            assert worst <= 1
        per[-1]["peak"] = max(per[-1]["peak"], delta)
        per[-1]["cap"] = max(per[-1]["cap"], worst)
        per[-1]["whole"] = max(per[-1]["whole"], full)
    for k in ("peak", "cap", "whole"):
        total[k] = max(p[k] for p in per)
        total[k+"_over"] = sum(p[k] > 1 for p in per)
    assert total["change_both"] == 0
    return total
