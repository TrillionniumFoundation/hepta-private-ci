"""Finite intervention game. Shared calculations never depend on the chosen action."""
import collections
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUT = HERE.parent / "circuit"
PANELS = ("route", "hour49", "hour97", "hour193")
PINS = (
    "57f640097a82ed36fe9fcdee81849c8e16b53bc06ff9fe7208794769410f43d2",
    "9d9822c42b67fbc4cdc9ac288f2cf0060c831abec254ae49b4be41a2346f2bda",
    "8769d5ae479a39ac667f46f5ac5c86e11bd077a43b695160ca5ae2fea5227a01",
    "1150cb093004c6a0c98ab48aad240780a63219917c7d842163bd62203e0bb224",
)
ROLES = "PMSDAVL"
EXTRA = ["lag_" + k for k in ROLES] + ["no_author", "no_context", "no_clocks", "base_only"]
ALL = 127


def read(name, expect):
    b = (INPUT / name).read_bytes()
    assert hashlib.sha256(b).hexdigest() == expect
    return b


def data(panel):
    return json.loads(gzip.decompress(read(panel + ".json.gz", PINS[PANELS.index(panel)])))


def reference():
    read("online.py", "38f23767e64c5315b9ad78e58d54a599a9a3da4c663c9a4a1db0757a373d1ea6")
    spec = importlib.util.spec_from_file_location("online", INPUT / "online.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def first(row):
    return row.index(max(row))


def replay(windows, pms, variant="", native=None, trace=None):
    """Factor downstream branches over one causal pass of the P/M/S front end."""
    assert pms in range(8) and (not variant or (pms == 7 and variant in EXTRA))
    # D off fixes all four suggestions to the same plurality. L off uses the
    # locked calibration leader for all four. Their carry-over cannot affect choice.
    keys = [ALL] if variant else [pms + 8 * k for k in range(16)]
    past = [0] * 4
    out = {k: [] for k in keys}
    for n, payload, src, gap in windows:
        train = bytes.fromhex(src)
        rows = bytes.fromhex(payload)
        assert 0 < n < len(rows) <= 480 and gap >= 0 and len(train) <= 480
        periods = (1, 2, 3, 4, 6, 7, 12, 24, 48, 52)
        clocks = [[0] * p for p in periods]
        for i, y in enumerate(train):
            for clock in clocks:
                clock[i % len(clock)] += 2 * y - 1
        total = [0] * 16
        local = [[0] * 16 for _ in range(4)]
        recent = [0] * 16
        queue = collections.deque()
        credit = [0] * 4
        author = first(past) if variant != "no_author" else 0
        last_ctx, last_forecast, last_y = 0, [0] * 10, 0
        actions = {k: bytearray() for k in keys}
        balances = {k: 1 for k in keys}
        previous = 1
        for t, packed in enumerate(rows):
            bits = [(packed >> i) & 1 for i in range(7)]
            base = bits[:6]
            actual_ctx = 2 * bits[6] + int(sum(base) + base[-1] >= 4)
            ctx = actual_ctx if pms & 1 else bits[5]
            if variant == "lag_P":
                ctx = last_ctx
            major = ctx & 1
            pos = len(train) + gap + t
            phases = [a[(pos + (variant == "lag_M")) % len(a)] for a in clocks]
            if not (pms & 2) or variant == "no_clocks":
                phases = [0] * 10
            forecasts = [int(a > 0) if a else major for a in phases]
            if not (pms & 4):
                # Duplicate the six base votes. For weighted argmax this cannot
                # beat the identical earlier arm. No privileged phase fallback.
                forecasts = [base[i % 6] for i in range(10)]
            votes = base + (last_forecast if variant == "lag_S" else forecasts)
            if t == n:
                locked = total.copy()
                gate = first(total[:6])
            if t >= n:
                lookup = (ctx + (variant == "lag_M")) % 4
                conditional = [a + 2 * b for a, b in zip(total, local[lookup])]
                if not (pms & 2) or variant == "no_context":
                    conditional = total
                rules = [total, recent, conditional, locked]
                limit = 6 if variant == "base_only" else 16
                leaders = [first(row[:limit]) for row in rules]
                methods = [votes[(x + (variant == "lag_D")) % 16] for x in leaders]
                if native is not None:
                    native(rules, votes, leaders, methods, author, past)
                fallback = base[gate]
                nominee = methods[(author + (variant == "lag_A")) % 4]
                equal = int(sum(methods) + major >= 3)
                flat = int(sum(votes) + major >= 9)
                for k in keys:
                    candidate = nominee if k & 16 else equal
                    if not (k & 64):
                        candidate = methods[3]
                    if not (k & 8):
                        candidate = flat
                    guard = previous if variant == "lag_V" else balances[k]
                    chosen = fallback if k & 32 and guard <= 0 else candidate
                    actions[k].append(chosen)
                if trace is not None:
                    trace.append((ctx, author, nominee, actions[ALL][-1], balances[ALL], gate))
            # Only now reveal the top bit. The environment is exogenous.
            y = packed >> 7
            reward_y = last_y if variant == "lag_L" and t >= n else y
            if t >= n:
                if variant == "lag_V":
                    previous = balances[ALL]
                for k in keys:
                    balances[k] += (actions[k][-1] == y) - (fallback == y)
                    if k & 32 and variant != "lag_V":
                        assert balances[k] >= 0
                for i, a in enumerate(methods):
                    credit[i] += a == reward_y
            for clock in clocks:
                clock[pos % len(clock)] += 2 * y - 1
            expired = queue.popleft() if len(queue) == 32 else [0] * 16
            hits = [int(a == reward_y) for a in votes]
            queue.append(hits)
            for i, b in enumerate(hits):
                total[i] += b
                recent[i] += b - expired[i]
                local[ctx][i] += b
            last_ctx, last_forecast, last_y = actual_ctx, forecasts, y
        past = [a + b * 1000000 // (len(rows) - n) for a, b in zip(past, credit)]
        for k in keys:
            out[k].append(bytes(actions[k]))
    if variant:
        return {variant: out[ALL]}
    return out


def check_reference(online, windows):
    trace, gates = [], []
    def watch(raw, phases, votes, ctx, author, past, methods, final, wallet, gate, method):
        trace.append((ctx, author, methods[author], final, wallet, gate))
        gates.append(votes[gate])
    results = list(online.policy(windows, recorder=watch))
    gates_iter = iter(gates)
    gate_actions = [bytes(next(gates_iter) for _ in range(row[1])) for row in results]
    assert next(gates_iter, None) is None
    mine = []
    out = replay(windows, 7, trace=mine)
    assert mine == trace
    for name, k in [("guard", ALL), ("inherited", ALL ^ 32), ("gate_only", ALL ^ 32 ^ 64)]:
        for row, aa, (n, payload, _, _) in zip(results, out[k], windows, strict=True):
            truth = [x >> 7 for x in bytes.fromhex(payload)[n:]]
            assert sum(a == y for a, y in zip(aa, truth, strict=True)) == row[3 + online.NAMES.index(name)]
    return out, gate_actions
