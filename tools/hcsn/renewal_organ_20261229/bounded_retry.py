"""Directly written weights for the bounded ordered-count utility test.

The head only reports the sign of the two endpoint margins. It grants no
authority and makes no assumption that a recorded proportion generalizes.
"""
import argparse
from collections import Counter
import ctypes as ct
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile

import role_comparison as old
import role_totals as audit

ROOT = Path(__file__).resolve().parent
Q = 1 << 24
SOURCE = ROOT / "role_score.hepta"
WEIGHTS = ROOT / "weights/bounded_retry.json"
OBJECT = "18fbe394afb6552dc96f3758c058e18bb34dbdc71b27dee8192a97400009b77b"
CORE = "fefbb1a9a8f3b720f983c11b60e1204622d59268e53dce0355c2ca667ace2c04"
check = old.check


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def bracket(t):
    """Stern-Brocot walk using rational exponential enclosures, with exact endpoints."""
    if t in (0, 16):
        return (t//16, 1), None
    lower, upper = old.one_minus_exp(F(t, 16))
    bot, top = old.one_minus_exp(F(1))
    lower, upper = lower/top, upper/bot
    a, b, c, d = 0, 1, 1, 1
    while b+d <= Q:
        mediant = F(a+c, b+d)
        if mediant < lower:
            a, b = a+c, b+d
        elif mediant > upper:
            c, d = a+c, b+d
        else:
            raise ArithmeticError("refine Taylor interval before compiling weights")
    check(b*c-a*d == 1 and max(b,d) <= Q < b+d, "Farey adjacency")
    check(F(a,b) < lower <= upper < F(c,d), "exponential enclosure")
    return (a,b), (c,d)


def forge():
    pairs, witnesses = zip(*(bracket(t) for t in range(17)))
    raw = b"".join(struct.pack("<II", *pair) for pair in pairs)
    return dict(schema="hcsn.ordered-count.bounds.v1", order=Q, utility="(1-exp(-t/16))/(1-exp(-1))",
                rule="strictly_positive", u32le=raw.hex(), payload_sha256=sha256(raw).hexdigest(),
                byte_length=len(raw), next_fraction=witnesses, authority=False)


def load():
    record = json.loads(WEIGHTS.read_text())
    check(record == json.loads(json.dumps(forge())), "changed weight manifest")
    return tuple(struct.iter_unpack("<II", bytes.fromhex(record["u32le"])))


def dot(den, count, a, b):
    return count*b-den*a


def score(weights, den, success, failure, fee, kernel=dot):
    check(all(type(x) is int for x in (den, success, failure, fee)), "integers required")
    check(1 <= den <= Q and 0 <= success and 0 <= failure and
          success+failure <= den and 0 <= fee <= 16, "ordered count range")
    a,b = weights[fee]
    return kernel(den,success,a,b), kernel(den,den-failure,a,b)


def native(directory):
    from hepta import hia_agent_assembly as assembly
    from hepta import hia_program_native as backend
    program = assembly.assemble_program(SOURCE.read_bytes())
    img = backend.emit_program_machine(program)
    check(program.sha256 == CORE and img.sha256 == OBJECT, "HIA compilation identity")
    path = Path(directory)/"margin.so"
    backend.compile_program_machine(img, program=program, output=path, linker="ld")
    lib = ct.CDLL(str(path))
    fn = lib.retry_margin
    fn.argtypes = [ct.c_int64]*4
    fn.restype = ct.c_int64
    return fn, dict(core=CORE, object=OBJECT, source=digest(SOURCE), library=digest(path),
                    compiler=img.implementation_sha256)


def verify(weights, kernel):
    # A separate positive-series enclosure and reciprocal lattice sum,
    # independent of the alternating series used to write the weights.
    totals = audit.run()
    rows = totals["rows"]
    intervals = [audit.bounds(t) for t in range(17)]
    for t,(a,b) in enumerate(weights):
        check(0 <= a <= b <= Q, "weight range")
        check(audit.lattice(Q,a,b)+Q == rows[t]["exact_stop_all"], "all denominators")
    transitions, cases = Counter(), set()
    for n in range(1,17):
        for s in range(n+1):
            for f in range(n-s+1):
                cases.update((n,s,f,t) for t in range(17))
    small = len(cases)
    for t,(a,b) in enumerate(weights):
        _, neighbor = bracket(t)
        points = {(b,a), (Q,Q*a//b), (Q-1,(Q-1)*a//b), (1968,1225)}
        if neighbor:
            c,d = neighbor
            points.add((d,c))
        for den,center in points:
            for s in range(max(0,center-2), min(den,center+2)+1):
                for f in (0,den-s,max(0,den-s-1)):
                    cases.add((den,s,f,t))
    trace = sha256()
    for n,s,f,t in sorted(cases):
        pair = score(weights,n,s,f,t,kernel)
        check(pair == score(weights,n,s,f,t), "HIA margin drift")
        l,h = intervals[t]
        truth = ("retry" if s > h*n else "stop" if n-f <= l*n
                 else "defer" if s <= l*n and n-f > h*n else None)
        check(truth == old.label(pair), "independent bound")
        baseline = old.label(old.scores(n,s,f,t))
        check(baseline == "defer" or truth == baseline, "overturned known sign")
        check(n != s+f or truth != "defer", "complete defer")
        transitions[baseline+"->"+truth] += 1
        trace.update(struct.pack("<4I2q", n,s,f,t,*pair))
    invalid = [(0,0,0,0), (Q+1,0,0,8), (1,1,1,4), (3,-1,2,8), (8,1,-1,8),
               (1,0,0,17), (1,0,0,-1), (True,0,0,0), (1,0.0,0,4)]
    for args in invalid:
        try:
            score(weights,*args,kernel)
        except ArithmeticError:
            continue
        raise ArithmeticError("invalid row accepted")
    example = score(weights,1968,1225,743,8,kernel)
    missing = score(weights,8,1,1,8,kernel)
    check(example == (541,541) and old.label(missing) == "defer", "witness")
    return dict(small=small, tested=len(cases), additional_examples=2,
                margin_calls=2*(len(cases)+2), trace=trace.hexdigest(), transitions=transitions,
                invalid_rejected=len(invalid), complete_example=example, incomplete_example=missing,
                exact_ties_at_full_fee=old.label(score(weights,1,1,0,16)),
                totals=totals["total"], full_domain=17*Q*(Q+3)//2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--native",action="store_true")
    p.add_argument("--write-new",type=Path,help="write a fresh direct-weight manifest and exit")
    args = p.parse_args()
    if args.write_new:
        with args.write_new.open("x") as handle:
            json.dump(forge(),handle,indent=2,sort_keys=True)
            handle.write("\n")
        return
    weights = load()
    with tempfile.TemporaryDirectory() as tmp:
        kernel, build = native(tmp) if args.native else (dot,None)
        report = dict(build=build, arithmetic=verify(weights,kernel),
                      weight_sha256=digest(WEIGHTS), runner_sha256=digest(Path(__file__)),
                      prior_sha256=digest(ROOT/"role_comparison.py"),
                      audit_sha256=digest(ROOT/"role_totals.py"),
                      actions=0, production_admission=False)
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
