"""Compare the parallel ideal menus, guarded Q12 policy and public transfer totals."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import calibrate_run as cal
import deadline as d


def read(path,digest):
    raw = path.read_bytes()
    d.require(sha256(raw).hexdigest()==digest,"parallel input")
    return json.loads(raw)


def price(b,p):
    n,counts = cal.population()
    gain = slope = negative = reads = served = F()
    worst = F()
    groups = 0
    for (u,e),m in counts.items():
        f,c = F(e,20),F(u,800)
        if d.margin(b,f,c)<=0:
            continue
        groups += 1
        g = d.margin(p,f,c)
        derivative = (1-f)*(7+5*c)
        gain += g*m
        slope += derivative*m
        worst = max(worst,p-g/derivative)
        reads += m
        served += m*(1-f)
        negative += m*(1-p*(1-f))
    d.require(negative*20<n and reads*20<19*n,"tail quantile zero")
    return dict(gain=str(gain/n),negative=str(negative/n),calls=str(1+6*reads/n),
                completion=str(served/n),groups=groups,pointwise=str(worst),
                breakeven=str(p-gain/slope),reads=str(reads/n))


def reconcile(root):
    roof = read(root/"budget159/service/roof.json",
                "5335ef456c920a7891802233ff78d3d96668d26259c46125a0e22e9b330eb5f3")
    p = F(293,330)
    b = F(3636,4096)
    rows = {}
    for rule in roof["menus"]:
        design = F(rule["design"])
        got = price(design,p)
        d.require(all(v==rule["at_decoder"].get(k,rule["terms"].get(k))
                      for k,v in got.items()),"peer menu")
        rows[rule["design"]] = got
    base = price(b,b)
    same = price(b,p)
    full = price(p,p)
    guard = F(d.population((2445,3040,3636))["lower"])
    steps = [guard,F(base["gain"]),F(same["gain"]),F(full["gain"])]
    d.require(all(x<=y for x,y in zip(steps,steps[1:])),"monotonic")
    flight = read(root/"neuro_joint/student_teacher_liftfresh/results.json",
                  "f30b39c45ecbb1bbcff9d0297a646639911b6cccc76b172bf5b4c0edbb0bdd34")
    n = 0
    for budget,table in flight["totals"].items():
        for name,values in table.items():
            record = dict(zip(flight["columns"],values))
            net = (record["exact"]-F(record["profiles"]+record["details"],50))/4096
            d.require(str(net)==record["net"],"flight net "+name)
            n += 1
        base,other = table["air_4"],table["anchor_4"]
        w,t,l = flight["paired"][budget]
        d.require(w+t+l==4096 and other[1]-base[1]==w-l,"pair")
    return dict(menus=rows,price_steps=list(map(str,steps)),at_true_probability=same,
                guarded_selection=price(b,b),effects=[float(v-u) for u,v in zip(steps,steps[1:])],
                flight_verified=n,pairs=flight["paired"],production=False)


if __name__=="__main__":
    print(json.dumps(reconcile(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
