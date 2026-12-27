"""Check the native answer vectors and compose the small step without extrapolating any native call."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import unittest
from test_price_hia import workload,require,oracle,TOP

ROOT = Path(__file__).resolve().parent


def compose(row,step):
    a,b,c,ab,ac,bc = row
    u = step(0,a,b)
    w = step(0,ab,ac)
    v = step(0,u,c)
    v = step(v,a,bc)
    v = step(v,b,ac)
    v = step(v,c,ab)
    v = step(0,v,v)
    return step(v,w,bc)


def reference(v,x,y):
    value = max(v,x+y)
    require(0<=value<=6*TOP)
    return value


def build(full):
    rows = []
    def call(v,x,y):
        rows.append((v,x,y))
        return reference(v,x,y)
    for i,r in enumerate(full[:184]):
        if i==139:
            rows = list(dict.fromkeys(rows))
            require(len(rows)==147)
        require(compose(r["arguments"],call)==r["expected"]["values"][0])
    require(len(rows)==507)
    cases = [dict(function="step",arguments=t,expected=dict(status="returned",values=[reference(*t)]))
             for t in rows]
    return dict(schema="hepta.hia.agent.workload.v1",cases=cases,repetitions=1,warmup_iterations=0)


def validate(doc):
    complete = workload()
    subset = build(complete["cases"])
    for kind,spec,names in [("direct",complete,("price_reference.hia","price_fast.hia")),
                            ("step",subset,("price_step_alt.hia","price_step.hia"))]:
        r = doc[kind]
        raw = (json.dumps(spec,separators=(",",":"))+"\n").encode()
        require(sha256(raw).hexdigest()==r["workload_sha256"])
        for tag,file in zip(("baseline","candidate"),names):
            run = r[tag]
            require(run["source_sha256"]==sha256((ROOT/file).read_bytes()).hexdigest())
            require(run["completed_cases"]==len(spec["cases"])==len(run["returned"]))
            require(run["measured_calls"]==len(spec["cases"])*spec["repetitions"])
            require(run["warmup"]==spec["warmup_iterations"])
            seen = {}
            for row,value in zip(spec["cases"],run["returned"]):
                require(type(value) is int and value==row["expected"]["values"][0])
                seen[tuple(row["arguments"])] = value
            if kind=="step":
                # Each next call is keyed by the previous observed output, not the expected one.
                for row in complete["cases"][:184]:
                    value = compose(row["arguments"],lambda *a:seen[a])
                    require(value==row["expected"]["values"][0])
    return subset


class PriceStep(unittest.TestCase):
    def test_native_vectors(self):
        r = json.loads((ROOT/"price_run.json").read_bytes())
        validate(r)
        r["step"]["candidate"]["returned"][-1] += 1
        with self.assertRaises(ValueError):
            validate(r)

    def test_small(self):
        for row in product((0,1,TOP),repeat=6):
            self.assertEqual(compose(row,reference),oracle(row))


if __name__=="__main__":
    print(json.dumps(validate(json.loads((ROOT/"price_run.json").read_bytes())),separators=(",",":")))
