"""Exercise a two-receiver settlement with the directly emitted, isolated HIA image."""
from ctypes import CDLL, c_uint32
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import random
import sys
from circulate import CAP, REJECT, circulate, workload
from verify_ewt import sha, read
from verify_spoken import require

ELF = "83c7e2f490db42cd52532a543d56cdc1404e4efc10c5c4bbbafb7e2bd94b373b"


def metadata():
    b = read("circulate-build.json")
    cases = (json.dumps(workload(), separators=(",", ":"))+"\n").encode()
    require(b["workload"] == sha256(cases).hexdigest() and b["source"] == sha("circulate.hia"))
    require(b["backend"] == "hia-direct" and not b["llvm"] and not b["external_assembler"] and
            b["shared"] == ELF and b["core_admitted"] and not b["adopted"])
    require([x["claim"] for x in b["checks"] if x["status"] == "proved"] ==
            ["core_admission", "encoding_check", "lowering_refinement"])
    return b


def bind(path):
    b = metadata()
    require(sha(path) == ELF and path.stat().st_size == b["bytes"])
    fn = CDLL(str(path.resolve())).circulate
    fn.argtypes, fn.restype = [c_uint32]*4, c_uint32
    require(sha(path) == ELF)
    return fn


def apply(fn, x, y, z, w, shift):
    """Rows (x,y) and (z,w). Positive adds to x and w. No partial commit."""
    if (any(type(t) is not int or t < 0 or t >= 2**32 for t in (x, y, z, w)) or
            type(shift) is not int or abs(shift) >= 2**32):
        return None
    if shift < 0:
        y1 = fn(y, x, w, -shift)
        z1 = fn(z, w, x, -shift)
        return None if REJECT in (y1, z1) else (x+shift, y1, z1, w+shift)
    x1 = fn(x, y, z, shift)
    w1 = fn(w, z, y, shift)
    return None if REJECT in (x1, w1) else (x1, y-shift, z-shift, w1)


def expected(x, y, z, w, s):
    if max(x+y, z+w, x+z, y+w) > CAP or min(x, y, z, w, x+s, y-s, z-s, w+s) < 0:
        return None
    return x+s, y-s, z-s, w+s


def exercise(fn):
    cases = workload()["cases"]
    for row in cases:
        require(fn(*row["arguments"]) == row["expected"]["values"][0])
    edge = (0, 1, 2, CAP//2-1, CAP//2, CAP//2+1, CAP-1, CAP, CAP+1, 2**32-1)
    base = accept = refuse = 0
    for pos in product(edge, repeat=4):
        require(fn(*pos) == circulate(*pos))
        base += 1
        for shift in (0, 1, -1, CAP, -CAP, -min(pos[0], pos[3]), min(pos[1], pos[2])):
            result = apply(fn, *pos, shift)
            require(result == expected(*pos, shift))
            accept += result is not None
            refuse += result is None
    source = random.Random(423)
    random_checks = 0
    for _ in range(4096):
        x, y, z, w = [source.randrange(CAP//2+1) for _ in range(4)]
        a, b = min(x, w), min(y, z)
        for s in (-a-1, -a, source.randint(-a, b), b, b+1):
            require(apply(fn, x, y, z, w, s) == expected(x, y, z, w, s))
            random_checks += 1
    def unexpected(*args):
        raise AssertionError("host range")
    for bad in (1 << 32, -1, 1., None, True):
        require(apply(unexpected, 0, bad, 0, 0, 0) is None)
    return dict(elf=ELF, cases=len(cases), single=base, joint_accept=accept, joint_reject=refuse,
                legal_and_boundary=random_checks, host_rejected=5, sources={k: sha(k) for k in
                  ("circulate.hia", "circulate.py", "circulate-build.json", "native_circulate.py")})


if __name__ == "__main__":
    r = exercise(bind(Path(sys.argv[1])))
    if sys.argv[2:] == ["write"]:
        Path("circulate-checks.json").write_text(json.dumps(r, allow_nan=False, indent=2, sort_keys=True)+"\n")
    require(read("circulate-checks.json") == r)
    print(r)
