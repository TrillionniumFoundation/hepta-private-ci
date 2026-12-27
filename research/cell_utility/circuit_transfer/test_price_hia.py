"""Independent replay of these two straight-line HIA fixtures only, not a HIA VM."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import unittest

from allocation import price
from test_allocation import intersect

ROOT = Path(__file__).resolve().parent
TOP = (1<<32)-1
MASK = (1<<64)-1
ARGS = "a b c ab ac bc".split()
HEADER = ",".join(k+":u32" for k in ARGS)
PREFIX = ["hia-asm.v1 hepta.hia.program.v6 coalition_price","exports(minimum_twice)",
          f"fn minimum_twice({HEADER}) -> (u64) effects() entry(entry)",f"block entry({HEADER})"]


def require(ok):
    if not ok:
        raise ValueError("unexpected fixture")


def execute(src,inputs):
    lines = src.splitlines()
    require(lines[:4]==PREFIX and lines[-2:]==["  ret(value)","end"])
    require(len(inputs)==6 and all(type(i)==int and 0<=i<=TOP for i in inputs))
    env = dict(zip(ARGS,inputs))
    ops = {"int.cast":lambda a:a, "int.add.wrap":lambda a,b:(a+b)&MASK,
           "int.sub.wrap":lambda a,b:(a-b)&MASK, "const":lambda:0,
           "compare.gt":lambda a,b:a>b, "select":lambda q,t,f:t if q else f}
    for line in lines[4:-2]:
        m = re.fullmatch(r'  (\w+):(u64|bool) = ([a-z.]+)\(([\w,]*)\)(.*)',line)
        require(m)
        out,ty,op,names,attrs = m.groups()
        require(out not in env and op in ops and (ty=="bool")==(op=="compare.gt"))
        require(attrs=={"const":' {"value":0}',"int.cast":' {"mode":"wrap"}'}.get(op,""))
        args = [env[n] for n in names.split(",")] if names else []
        require(all(type(v)==(bool if op=="select" and j==0 else int) for j,v in enumerate(args)))
        env[out] = ops[op](*args)
    return env["value"]


def demand(row):
    a,b,c,ab,ac,bc = row
    return (0,a,b,ab,c,ac,bc,0)


def vectors():
    prior = json.loads((ROOT/"allocation.json").read_bytes())["rows"]
    later = json.loads((ROOT/"protected_value.json").read_bytes())["cost"]["by_panel"]
    for panel in (prior,later):
        for k in sorted(panel):
            yield [max(0,panel[k]["v"][i]) for i in (1,2,4,3,5,6)]
    for scale in (1,TOP):
        for n in range(64):
            yield [scale*((n>>i)&1) for i in range(6)]
    state = 1306202
    for _ in range(64):
        row = []
        for _ in range(6):
            state = (state*1664525+1013904223)&TOP
            row.append(state)
        yield row


def oracle(args):
    b = demand(args)
    twice = 2*intersect(b)
    require(int(twice)==twice and twice==2*price(b)[0] and twice<=6*TOP)
    for file in ("price_reference.hia","price_fast.hia"):
        require(execute((ROOT/file).read_text(),args)==twice)
    return int(twice)


def workload():
    cases = [dict(function="minimum_twice",arguments=r,
                  expected=dict(status="returned",values=[oracle(r)])) for r in vectors()]
    return dict(schema="hepta.hia.agent.workload.v1",cases=cases,repetitions=2,warmup_iterations=1)


class HiaPricing(unittest.TestCase):
    def test_frozen(self):
        out = workload()
        self.assertEqual(len(out["cases"]),203)
        self.assertEqual(len(set(map(tuple,vectors()))),202)
        raw = (json.dumps(out,separators=(",",":"))+"\n").encode()
        self.assertEqual(sha256(raw).hexdigest(),"5cb6fa9befa356a9bf5bc36578998322705b36e08b74db690dcf9f4ccda27ffa")

    def test_small(self):
        for row in product(range(3),repeat=6):
            oracle(row)
        self.assertEqual(oracle((0,0,0,1,1,1)),3)
        self.assertEqual(oracle((TOP,)*6),6*TOP)

    def test_reject(self):
        src = (ROOT/"price_fast.hia").read_text()
        for row in ((-1,)*6,(TOP+1,)*6,(True,)*6,(1,)*5):
            with self.assertRaises(ValueError):
                execute(src,row)
        with self.assertRaises(ValueError):
            execute(src.replace("compare.gt","compare.ge"),(0,)*6)
        # A valid but wrong local arithmetic change must affect a frozen answer.
        wrong = src.replace("add.wrap(best,best)","add.wrap(best,u)")
        self.assertTrue(any(execute(wrong,r)!=execute(src,r) for r in vectors()))


if __name__=="__main__":
    print(json.dumps(workload(),separators=(",",":")))
