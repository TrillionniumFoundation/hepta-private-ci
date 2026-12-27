"""Post-run verifier using confirmed prefixes only. Unavailable outcomes enter only the audit total."""
from collections import Counter

from ..switching.policy import forecast
from .ledger import learning


def audit(events, statuses, code):
    mode, lag = code
    out = Counter()
    previous, loans = {}, {}
    n, loss = 0, 0
    pending = None
    for event in events:
        if event[0] == "boundary":
            assert pending is None
            previous, loans, loss = {}, {}, 0
        elif event[0] == "receipt":
            assert pending and event[1] == learning(pending[0])
            if event[1]:
                previous[pending[0]] = pending[1:]
            pending = None
        elif event[0] == "service":
            assert pending is None
            i = n % 12
            visible = {k: p for k, p in previous.items() if lag == "I" or k != 8 or i == 11}
            history = [visible[k] for k in sorted(visible)]
            entry, method = event[2], event[4]
            base = forecast("R", entry, history)
            shared = forecast("Q", entry, history)
            # If a substitution isn't confirmed yet, assign it worst-case loss.
            debt = [int(visible[j][1] == r)-int(visible[j][1] == a) if j in visible else 1
                    for j, (r, a) in loans.items()]
            before = list(loans)
            if mode in "SB":
                available = not any(d == 1 for d in debt) if mode == "S" else sum(debt) < 1
                guess = shared if available else base
                blocked = not available and shared != base
            else:
                guess = forecast(mode, entry, history)
                blocked = False
            assert event[1][1] == (entry, guess)
            took = statuses[n] == "taken"
            if mode != "Z":
                loss += int(base == method)-int(guess == method)
                out["loss"] += int(base == method)-int(guess == method)
                out["local_hit"] += int(base == method)
                out["peak_loss"] = max(out["peak_loss"], loss)
                if mode in "SB":
                    assert loss <= 1
                if blocked:
                    out["blocked"] += 1
                    out["within"] += int(i in (9, 10))
                if guess != base:
                    loans[i] = base, guess
                    out["different"] += 1
                    out["wins"] += int(guess == method)
                    out["used"] += int(took)
                    out["losses"] += int(base == method)
                    if i == 11:
                        out["last"] += 1
                        out["last_taken"] += int(took)
                        if lag == "D" and mode in "SB" and 8 in loans:
                            # Would removing the late confirmation alone block this substitution?
                            absent = [d if j != 8 else 1 for j, d in zip(before, debt, strict=True)]
                            resumed = any(d == 1 for d in absent) if mode == "S" else sum(absent) >= 1
                            out["resumed"] += int(resumed)
                            out["resumed_taken"] += int(resumed and took)
            pending = (i, entry, method)
            n += 1
        else:
            raise ValueError("event")
    assert pending is None and n == len(statuses)
    return out
