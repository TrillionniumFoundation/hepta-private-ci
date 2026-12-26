"""Sharp all-discount envelope for the two deployments and cold restart."""
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys

from recursive_check import PIN,Q,encode,from_trials,mapped
from sense_prepare import HERE,check,digest,dump,pin

VERTICES = list(product((0,1),repeat=2))


def split(rows,unit):
    groups = {}
    for i,record in enumerate(rows):
        key = {"common":0,"window":i//6,"direction":i%6,"path":i}[unit]
        groups.setdefault(key,[]).append(record)
    return list(groups.values())


def limits(flows,mode):
    cuts = {}
    for key in ("common","window","direction","path"):
        sums = [[sum(row[j] for row in group) for j in range(3)] for group in split(flows,key)]
        corners = [[a,a+b,a+b+c] for a,b,c in sums]
        low = sum(map(min,corners))
        high = sum(map(max,corners))
        cuts[key] = dict(low=low,high=high,groups=len(corners),
                         lower_stops=[s.index(min(s)) for s in corners],
                         upper_stops=[s.index(max(s)) for s in corners])
        if mode=="exact":
            cuts[key]["uniform_upper_q32"] = str(F(high*Q,10000)+120)
    return cuts


def run(folder,kernel,driver):
    data = from_trials(folder)
    check(pin(dump(data))==json.loads((HERE/"recursive_check.json").read_bytes())["cases"],"same records")
    owned = []
    ops = mapped(kernel,PIN,"recursive",owned)
    paths = []
    expected = []
    results = {}
    try:
        for k,label in enumerate(("joint","own")):
            flows = [r[k] for r in data]
            integers = [[round(F(z*Q,10000)) for z in row] for row in flows]
            exact = limits(flows,"exact")
            raw = limits(integers,"rounded")
            # Exact hardware extrema at path resolution. At group resolution only the
            # real-valued extrema and the uniform rounding envelope are claimed.
            result = []
            for a,b,c in integers:
                check(abs(a)+abs(b)+abs(c)<512*Q,"projection inactive")
                words = []
                for g,h in VERTICES:
                    paths.append((c,-512*Q,512*Q,[(a,g*Q),(b,h*Q)]))
                    z = c+(1<<63)
                    back = [c]
                    for u,d in ((b,h),(a,g)):
                        t = ops["recursive_discount"](z,d*Q)
                        z = ops["recursive_clip"](t,u+(1<<63),(1<<63)-512*Q,(1<<63)+512*Q,0)
                        back.append(z-(1<<63))
                    check(back[2]==a+g*(b+h*c),"corner")
                    words.append(back[2])
                    expected.append([0,*reversed(back)])
                check(max(words)==a+max(0,b+max(0,c)) and min(words)==a+min(0,b+min(0,c)),"recursion")
                result.append(words)
            check(sum(map(max,result))==raw["path"]["high"] and
                  sum(map(min,result))==raw["path"]["low"],"independent extrema")
            results[label] = dict(exact=exact,independent_words=raw["path"],
                                 words_digest=pin(dump(result)))
    finally:
        while owned:
            os.close(owned.pop())
    output = subprocess.check_output([str(driver.resolve())],input=b"".join(map(encode,paths)),timeout=30)
    check([list(map(int,line.split())) for line in output.splitlines()]==expected,"Rust corners")
    return dict(source=digest(Path(__file__)),previous=digest(HERE/"recursive_check.json"),
                output=pin(output),corners=len(expected),results=results)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
