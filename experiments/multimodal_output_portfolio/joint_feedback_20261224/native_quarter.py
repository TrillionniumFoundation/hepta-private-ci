"""Checked radix-four aggregation against actual four-date capital and the single HIA ledger."""
import ctypes
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import sys
import time
import numpy as np
from av_data import digest, dump
from debit import PRICES, reserve
from native_debit import bind as bind_debit, ELF as debit_elf
from quarter import Q, CAP, REFUSE, quarter, workload
from resource_opt import require

ROOT = Path(__file__).resolve().parent
ELF = "fed3ab6efc9e6386ce5b5c99e8eeeab547a76337c9b63465727ed905f27fbf5f"


def bind(path):
    m = json.loads((ROOT/"quarter-build.json").read_bytes())
    cases = (json.dumps(workload(), separators=(",", ":"))+"\n").encode()
    require(m["core_admitted"] and not m["adopted"] and m["backend"] == "hia-direct"
            and not m["llvm"] and not m["external_assembler"]
            and [v["claim"] for v in m["checks"] if v["status"] == "proved"] ==
            ["core_admission", "encoding_check", "lowering_refinement"]
            and m["shared"] == ELF == digest(path) and m["bytes"] == path.stat().st_size
            and m["source"] == digest(ROOT/"quarter.hia")
            and m["workload"] == sha256(cases).hexdigest(), "verified artifact")
    lib = ctypes.CDLL(str(path.resolve()))
    fn = lib.quarter
    fn.argtypes = [ctypes.c_uint64]*3
    fn.restype = ctypes.c_uint64
    require(digest(path) == ELF, "changed")
    return fn


def digits(weights):
    require(1 <= len(weights) <= 8 and all(type(k) is int and 0 <= k <= Q for k in weights)
            and sum(weights) == Q, "integer simplex")
    return tuple((i, h, (v >> h) & 3) for i, v in enumerate(weights)
                 for h in range(0, 25, 2) if (v >> h) & 3)


def combine(fn, capital, units):
    """Exactly one floor per head, after all the nonzero digits."""
    route = digits(capital)
    require(len(units) == len(capital) and all(type(v) is int and 0 <= v <= Q for v in units),
            "quantity")
    n = 0
    for i, shift, digit in route:
        n = fn(n, units[i] << shift, digit)
        require(0 <= n <= CAP, "native refusal")
    return n, n//Q


def check(fn):
    n, invalid = 0, 0
    def trial(a, b, c):
        nonlocal n, invalid
        result = fn(a, b, c)
        require(result == quarter(a, b, c), "digit mismatch")
        n += 1
        invalid += int(result == REFUSE)
    for row in workload()["cases"]:
        trial(*row["arguments"])
    edges = [0, 1, 2, 3, 4, Q-1, Q, Q+1, CAP-1, CAP, CAP+1, 2**63, 2**64-1]
    for entry in product(edges, repeat=3):
        trial(*entry)
    rng = np.random.default_rng(54112)
    for a, b, c in rng.integers(0, 2**64, (8192, 3), dtype=np.uint64).tolist():
        trial(a, b, c)
    for digit in range(1, 4):
        for b in rng.integers(1, CAP//digit, size=8192).tolist():
            for offset in (-1, 0, 1):
                trial(CAP-b*digit+offset, b, digit)
    for k in range(1, 9):
        for a, b in zip(rng.multinomial(Q, [1/k]*k, size=1024).tolist(),
                        rng.integers(0, Q+1, (1024, k)).tolist(), strict=True):
            reference = sum(x*y for x, y in zip(a, b, strict=True))
            require(combine(fn, a, b) == (reference, reference//Q), "portfolio mismatch")
    return dict(workload=len(workload()["cases"]), individual=n, refused=invalid,
                portfolios=8192, mismatches=0)


def run(root, image, book):
    from joint_votes_fit import inputs
    pay = bind_debit(book)
    fn = bind(image)
    reference = json.loads(Path("joint-votes-live.json").read_bytes())
    require(reference["elf"] == debit_elf and all(digest(k) == v for k, v in reference["sources"].items()),
            "reference")
    data = check(fn)
    panels = {}
    for stage in ("cal", "outer"):
        _, out, q, bank = inputs(root, stage, True)
        del out, _
        flags = bank["matched"][:, 0].astype(int)
        require(q.min() >= 0 and q.max() <= Q, "bounded amounts")
        rows = {}
        for label, r in reference["panels"][stage]["execution"].items():
            capital = r["capital"]
            width = len(capital[0])
            pref = flags if len(capital) == 2 else np.zeros_like(flags)
            weights = np.array(capital)[pref]
            amounts = q[:, :, :, :width, :]
            expected = (amounts*weights[:, None, None, :, None]).sum(3)
            draws = amounts.transpose(0, 1, 2, 4, 3).reshape(-1, width).tolist()
            routes = [digits(w) for w in capital]
            select = np.repeat(pref, 48).tolist()
            calls = 0
            result = []
            start = time.perf_counter()
            for u, j in zip(draws, select, strict=True):
                n = 0
                for i, shift, digit in routes[j]:
                    n = fn(n, u[i] << shift, digit)
                result.append(n)
                calls += len(routes[j])
            elapsed = time.perf_counter()-start
            actual = np.array(result, dtype=np.int64).reshape(expected.shape)
            require(np.array_equal(expected, actual) and actual.max() <= CAP, "exact numerator")
            unit = actual//Q
            balances = []
            for path in unit.reshape(-1, 4, 4).tolist():
                held = (0,)*4
                cash = 15*Q
                for step in path:
                    entry = reserve(pay, held, step, cash)
                    require(entry is not None, "combined charge")
                    held, cash = entry
                    balances.append(cash)
            require(np.array_equal(np.array(balances).reshape(unit.shape[:-1]),
                                   15*Q-np.cumsum(unit @ PRICES, 2)), "debit")
            rows[label] = dict(paths=len(draws)//16, calls=calls, numerators=len(draws),
                               debit=len(draws), max_num=int(actual.max()), min_cash=min(balances),
                               seconds=elapsed, mismatches=0)
        print(stage, sum(v["calls"] for v in rows.values()), flush=True)
        panels[stage] = rows
    require(sum(r["paths"] for panel in panels.values() for r in panel.values()) == reference["rows"],
            "full panel")
    return dict(panels=panels, checks=data, shared=ELF, debit=debit_elf,
                sources={k: digest(k) for k in ("native_quarter.py", "quarter.py", "quarter.hia",
                         "quarter-build.json", "joint-votes-live.json", "joint_votes_fit.py",
                         "native_debit.py", "debit.py")})


if __name__ == "__main__":
    print(dump(ROOT/"quarter-live.json", run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]),
                                            Path(sys.argv[2]))))
