"""Direct HIA v8 kernels for binary decisions. Host serializes issue and receipt."""
import hashlib
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAP, TTL = 8, 32
BIT = (0, 1)
CASH = (0, 480)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reserve(c, s, a, both, free, live, proposed, base):
    allowed = both(c("gt", free, 0), c("lt", live, CAP))
    held = s(c("eq", proposed, base), 0, s(allowed, 1, 0))
    choice = s(c("eq", held, 1), proposed, base)
    return a("add", a("mul", a("sub", free, held), 4),
             a("add", a("mul", held, 2), choice))


def reserve_ref(free, live, proposed, base):
    result = proposed if free and live < CAP else base
    unit = int(result != base)
    return ((free - unit) << 2) | (unit << 1) | result


def settle(c, s, a, both, free, active, choice, base, outcome):
    # A missing outcome (2) can never equal a bit. Matching returns the unit
    # and adds one gain. A loss keeps the original unit deducted.
    refund = s(c("eq", outcome, choice), 2, 0)
    after = s(c("eq", active, 1), a("add", free, refund), free)
    packed = a("add", a("mul", after, 2), active)
    return s(c("eq", choice, base), -1, packed)


def settle_ref(free, active, choice, base, outcome):
    if choice == base:
        return -1
    delta = -1 if outcome == 2 else int(choice == outcome) - int(base == outcome)
    return ((free + active * (1 + delta)) << 1) | active


def build(tmp, out):
    path = HERE.parents[1] / "cell-r10/hia/kernel.py"
    assert sha(path) == "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426"
    spec = importlib.util.spec_from_file_location("kernel", path)
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    k.kernels.clear()
    k.port("reserve", dict(free=CASH, live=(0, CAP), proposed=BIT, base=BIT),
           False, reserve, reserve_ref)
    k.port("receipt", dict(free=CASH, active=BIT, choice=BIT, base=BIT, outcome=(0, 2)),
           False, settle, settle_ref)
    f = k.build(tmp, out)
    checked = 0
    for free in range(481):
        for a in range(2):
            for b in range(2):
                for pending in range(CAP + 1):
                    args = free, pending, a, b
                    assert f["reserve"](*args) == reserve_ref(*args)
                    checked += 1
                for active in range(2):
                    for y in range(3):
                        args = free, active, a, b, y
                        assert f["receipt"](*args) == settle_ref(*args)
                        checked += 1
    return f, checked
