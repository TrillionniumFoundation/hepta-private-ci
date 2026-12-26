"""Verify the exact compiled bytes, including head/budget switch boundaries and refusal."""
import ctypes
from itertools import product
import json
from pathlib import Path
import sys
import numpy as np
from av_data import digest, dump
from debit import UNIT, reserve, PRICES
from native_debit import bind as debit
from resource_opt import require
from room import CAP, REJECT, room, workload

ROOT = Path(__file__).resolve().parent
ELF = "b697a9fbd6ba8aa7cc7f08be3c7c1a9c04eb3d45da0a01f37b0d86cd61c56af6"


def bind(path):
    from hashlib import sha256
    manifest = json.loads((ROOT/"room-build.json").read_bytes())
    data = (json.dumps(workload(), separators=(",", ":"))+"\n").encode()
    require(digest(path) == manifest["shared"] == ELF and
            manifest["bytes"] == path.stat().st_size and digest(ROOT/"room.hia") == manifest["source"]
            and sha256(data).hexdigest() == manifest["workload"], "binary and cases")
    require(manifest["core_admitted"] and not manifest["adopted"]
            and not manifest["llvm"] and not manifest["external_assembler"]
            and manifest["backend"] == "hia-direct" and
            [r["claim"] for r in manifest["checks"] if r["status"] == "proved"] ==
            ["core_admission", "encoding_check", "lowering_refinement"], "admission")
    lib = ctypes.CDLL(str(path.resolve()))
    fn = lib.room
    fn.argtypes = [ctypes.c_uint32]*2
    fn.restype = ctypes.c_uint32
    require(digest(path) == ELF, "changed")
    return fn


def capacity(fn, held, cash):
    if len(held) != 4 or any(type(v) != int or v < 0 or v >= 2**32 for v in (*held, cash)):
        return None
    out = tuple(fn(v, cash) for v in held)
    return out if max(out) <= CAP else None


def validate(path, debit_path):
    fn = bind(path)
    pay = debit(debit_path)
    count = 0
    refused = 0
    def observe(a, b):
        nonlocal count, refused
        val = fn(a, b)
        require(val == room(a, b), "numerator")
        count += 1
        refused += int(val == REJECT)
    for case in workload()["cases"]:
        observe(*case["arguments"])
    edges = [0, 1, 2, 14, 15, 16, UNIT//2, UNIT-1, UNIT, UNIT+1, CAP-1,
             CAP, CAP+1, 2**28, 2**31, 2**32-1]
    for a, b in product(edges, repeat=2):
        observe(a, b)
    rng = np.random.default_rng(54107)
    for u in rng.integers(0, UNIT+1, size=32768).tolist():
        boundary = 15*(UNIT-u)
        for y in (max(0, boundary-1), boundary, boundary+1):
            observe(u, y)
    for a, b in rng.integers(0, 2**32, size=(32768, 2)).tolist():
        observe(a, b)
    def forbidden(a, b):
        raise ValueError("invalid host input reached ABI")
    for v in (-1, True, 2**32, 1.):
        require(capacity(forbidden, (0, 0, v, 0), CAP) is None and
                capacity(forbidden, (0, 0, 0, 0), v) is None, "unsigned host arguments")
    # Arbitrary prior charges, normalized extra orders and worst possible use of the retained capital.
    histories = 0
    paid = 0
    cap_calls = 0
    for row in rng.integers(0, UNIT+1, size=(16384, 4, 4)).tolist():
        hold = (0,)*4
        cash = CAP
        for t in range(2):
            taken = []
            available = cash
            for j, price in enumerate(PRICES):
                a = min(row[t][j]//3, UNIT-hold[j], available//price)
                taken.append(a)
                available -= price*a
            hold, cash = reserve(pay, hold, taken, cash)
            paid += 4
        numerators = capacity(fn, hold, cash)
        cap_calls += 4
        require(numerators == tuple(min(cash, 15*(UNIT-z)) for z in hold), "settled capacity")
        gamma = row[2][0]
        scaled = []
        available = CAP
        for j, price in enumerate(PRICES):
            ratio = min(row[3][j], available//price)
            available -= price*ratio
            scaled.append((ratio*numerators[j]*(UNIT-gamma))//(CAP*UNIT))
        for j, price in enumerate(PRICES):
            trial = scaled.copy()
            trial[j] += (gamma*min(UNIT-hold[j], cash//price))//UNIT
            require(reserve(pay, hold, trial, cash) is not None, "protected portion")
            paid += 4
        histories += 1
    return dict(source=digest(__file__), index=digest(ROOT/"room-build.json"), elf=ELF,
                settlement=digest(debit_path), cases=len(workload()["cases"]), comparisons=count,
                rejected=refused, host_rejected=8, histories=histories, capacity_calls=cap_calls,
                payment_calls=paid, mismatches=0)


if __name__ == "__main__":
    print(dump(ROOT/"room-native.json", validate(Path(sys.argv[1]), Path(sys.argv[2]))))
