"""Describe the consequences of adding context, without retuning policies on test."""
from fractions import Fraction
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(filename):
    return json.loads((HERE/filename).read_bytes())


def measure(data):
    div = data["divisors"]
    table = {tuple(c):(cost,tuple(Fraction(v[2],t) for v,t in zip(grades,div,strict=True)),
                      sum(v[1] for v in grades),sum(v[0] for v in grades))
             for c,cost,grades in data["rows"]}
    if set(table)!=set(product(range(4),repeat=4)):
        raise ValueError("completeness")
    def record(code):
        cost,grades,full,hits = table[tuple(code)]
        return dict(state=code,extra=cost,scores=[str(g) for g in grades],
                    mean=str(sum(grades)/len(div)),whole=full,hits=hits)
    changes = []
    for j in range(4):
        for bit in (1,2):
            totals = [0]*7
            for code,(cost,grades,full,hits) in table.items():
                if code[j]&bit:
                    continue
                new = list(code)
                new[j] |= bit
                after,step,all_right,n = table[tuple(new)]
                if after<=cost:
                    raise ValueError("free edge")
                totals[0] += sum(step)>sum(grades)
                totals[1] += sum(step)<sum(grades)
                totals[2] += any(a<b for a,b in zip(step,grades,strict=True))
                totals[3] += all_right>full
                totals[4] += all_right<full
                totals[5] += n>hits
                totals[6] += n<hits
            changes.append(totals)
    expected = {q:{method:record(v[method]) for method in ("main","free")}
                for q,v in data["budget"].items()}
    return dict(added=changes,totals=[sum(v) for v in zip(*changes,strict=True)],locked=expected)


def run():
    result = {}
    for d in ("airline","retail"):
        dev = read(f"link_dev_{d}.json")
        test = read(f"link_test_{d}.json")
        for k in ("budget","stats","weights","mandatory","extra"):
            if dev[k]!=test[k]:
                raise ValueError("policy drift")
        result[d] = dict(dev=measure(dev),test=measure(test))
    return result


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
