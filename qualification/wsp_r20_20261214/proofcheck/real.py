"""Archive-based verification by independent event construction and exact atom rounding."""
import argparse
import ctypes
import hashlib
import json
import subprocess
import tempfile
from fractions import Fraction as Q
from functools import lru_cache
from math import ceil
from pathlib import Path
from tree import HERE, UNIT, adversary, law, np

DAY = 86400000
GRID = [(16, 250), (64, 165)]


def empirical(d):
    """Make a day and phase keyed event table without using law.panel."""
    rows = [[] for _ in range(4)]
    for name in ("T", "A"):
        t = d[name + "_t"]
        ids = d[name + "_ix"]
        x = np.zeros(len(t), dtype=int)
        x[ids] = 1 + d[name + "_code"].astype(int) + 4*(d[name + "_post"][:,0] > .5)
        mapping = {}
        for i in range(len(t)):
            if int(t[i]) // DAY >= 20788:
                continue
            key = (int(t[i])//DAY, int(t[i]), i % 4)
            assert key not in mapping
            mapping[key] = i
        for (day, time, slot), i in mapping.items():
            successor = (day, time + 900000, (slot+1)%4)
            if successor not in mapping:
                continue
            j = mapping[successor]
            assert int(t[i - slot]) % 3600000 == int(t[j - j%4]) % 3600000
            gross, cost = d[name + "_pay"][i, 1]
            if not np.isfinite(gross) or not np.isfinite(cost):
                pay = [Q(-8),Q(-8)]
            else:
                pay = [side * Q(float(gross)) - Q(float(cost)) - Q(1,10) for side in (1,-1)]
            rows[slot].append((int(x[i]),int(x[j]),*pay))
    events = []
    count = 0
    for block in rows:
        for s in range(9):
            sample = [(n, a, b) for old,n,a,b in block if old == s]
            if s and len(sample) < 8:
                sample = [(n,a,b) for old,n,a,b in block if old > 0]
            if not s:
                sample = [(n,Q(0),Q(0)) for n,_,_ in sample]
            assert 0 < len(sample) <= 305
            events.append(sample)
            count += len(sample)
    assert len(events) == 36
    return events, dict(by_slot=[len(x) for x in rows], with_pooling=count)


def convert(events, baseline):
    ptr = np.cumsum([0] + list(map(len, events)), dtype=np.int32)
    succ = []
    payments = []
    gap = 0
    for sample, (next_states, rewards) in zip(events, baseline):
        assert len(sample) == len(next_states) == len(rewards)
        for j, (n, a, b) in enumerate(sample):
            assert next_states[j] == n
            succ.append(n)
            row = [ceil(max(Q(-8),min(Q(8),r))*UNIT) for r in (a,b)]
            same = np.ceil(rewards[j].clip(-8,8)*UNIT).astype(int)
            gap += int(np.count_nonzero(same != row))
            payments.append(row)
    assert gap == 0
    return ptr, np.array(succ, dtype=np.int32), np.array(payments, dtype=np.int64)


def witness(events):
    found = []
    for k, sample in enumerate(events):
        if k % 9 == 0:
            continue
        for action in (1,2):
            y = [max(Q(-4), min(Q(4), e[action])) for e in sample]
            mean = sum(y) / len(y)
            low = min(y)
            if mean <= 0:
                continue
            assert low < 0
            cutoff = mean / (mean - low)
            found.append(dict(slot=k//9, state=k%9, sign=3-2*action,
                              threshold=str(cutoff), approx=float(cutoff)))
    return sorted(found, key=lambda k:-k["approx"])


@lru_cache(maxsize=1)
def compiled_library():
    with tempfile.TemporaryDirectory() as directory:
        lib = Path(directory)/"rectangular.so"
        subprocess.run(["g++", "-O3", "-std=c++17", "-fPIC", "-shared",
                        str(HERE/"rectangular.cpp"), "-o", str(lib)], check=True)
        return ctypes.CDLL(str(lib))


def compiler(lower=False, affine=False, right=None):
    shared = compiled_library()
    solver = shared.witness_dp if lower else shared.verify_dp
    if affine:
        solver = shared.affine_lower if lower else shared.affine_upper
    if right is not None:
        solver = shared.sparse_lower if lower else shared.sparse_upper
    i32 = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
    i64 = np.ctypeslib.ndpointer(dtype=np.int64, flags="C_CONTIGUOUS")
    solver.argtypes = [ctypes.c_int]*3 + [i32,i32,i64,i64]
    suffix = [] if right is None else [right]
    if suffix:
        solver.argtypes += [ctypes.c_int]
    solver.restype = None

    def validated(T, n, eps, ptr, succ, pay, out):
        # Restrict calls to validated local arrays before entering C++.
        if any(type(i) is not int for i in (T,n,eps)):
            raise TypeError("integer horizon, grid and contamination required")
        width = n if right is None else right
        den = 10000 if right is None else 1000000
        if not (type(width) is int and 2 <= width <= n <= 16384 and n%width==0 and n*width <= 1024*1024):
            raise ValueError("unsupported endpoint mesh")
        if not (1 <= T <= 40 and (8*UNIT)%n==0 and 0 <= eps <= den):
            raise ValueError("unsupported horizon, grid or contamination")
        if ptr.shape != (37,) or ptr[0] != 0 or not np.all((np.diff(ptr)>0)&(np.diff(ptr)<=305)):
            raise ValueError("invalid event pointer table")
        if succ.shape != (ptr[-1],) or pay.shape != (ptr[-1],2) or out.shape != (T,9,3,3):
            raise ValueError("wrong table dimensions")
        if not (np.all((0 <= succ)&(succ < 9)) and np.all((-8*UNIT <= pay)&(pay <= 8*UNIT))):
            raise ValueError("invalid successor state or reward")
        if not out.flags.writeable or any(np.shares_memory(out,a) for a in (ptr,succ,pay)):
            raise ValueError("output needs independent writable memory")
        return solver(T,n,eps,ptr,succ,pay,out,*suffix)
    return validated


def main(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == law.ARCHIVE
    with np.load(path, allow_pickle=False) as d:
        raw = dict(d)
    ev, meta = empirical(raw)
    baseline = law.empirical(raw, "joint")[0]
    vectors = convert(ev, baseline)
    ref = adversary.build()
    alt = compiler()
    report = dict(events=meta, atom_ceiling_mismatches=0, exact_decimal_fee=witness(ev), checks=[])
    recorded = json.loads((HERE.parent / "utility" / "limits.json").read_text())
    for n, eps in GRID:
        init = np.full((40,9,3,3), -10*UNIT, dtype=np.int64)
        trial, oracle = init.copy(), init.copy()
        alt(40,n,eps,*vectors,trial)
        ref(40,9,n,eps,*vectors,oracle)
        assert np.array_equal(trial, oracle)
        key = next(a for a in recorded["upper"] if a["n"]==n and a["eps"]==eps)
        wait = trial[:,:,:,0]
        exercise = trial[:,1:,1:,1:]
        assert key["max_wait"] == int(wait.max()) and key["max_exercise"] == int(exercise.max())
        assert key["by_slot"] == [int(exercise[t::4].max()) for t in range(4)]
        record = dict(n=n, eps=eps, same_actions=int((trial!=init).sum()),
                      max_wait=int(wait.max()), max_exercise=int(exercise.max()),
                      by_slot=[int(exercise[t::4].max()) for t in range(4)])
        print(record, flush=True)
        report["checks"].append(record)
    (HERE/"real.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    main(p.parse_args().input)
