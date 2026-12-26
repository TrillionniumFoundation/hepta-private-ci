"""Exploratory only. Historical choices and historical seed are already known."""
from pathlib import Path
import json
import sys

from . import mean as h

e,r,x,json_check,np = h.e,h.c.r,h.x,h.check,h.np


def run(stream):
    seed,commit = r.g.seed()
    locked = (r.HERE/"selection.json").read_bytes()
    previous = json.loads(locked)
    old = json.loads((r.HERE/"results.json").read_bytes())
    json_check(previous["files"]==r.identity() and previous["seed"]==commit)
    json_check(old["selection"]==x.digest(locked))
    category = r.t.HIDDEN
    n = r.g.PANEL[category]
    body = stream.read(n*r.PANEL_BYTES)
    json_check(list(r.g.PANEL)[0]==category and x.digest(body)==previous["conditions"][category]["choices"])
    population = np.stack([r.g.profiles(seed,category,j) for j in range(n)])
    values = np.frombuffer(body,dtype="<u2").reshape(n,r.m.P,r.WIDTH)
    report = h.analyze(population,values)
    json_check(report["average_x"]==old["classes"][category]["pairs"][r.u.PEER][r.u.SOLO]["delta"])
    return dict(exploratory=True,selection=x.digest(locked),constants=x.digest((h.HERE/"constants.json").read_bytes()),
                report=report)


if __name__=="__main__":
    with Path(sys.argv[1]).open("rb") as stream:
        print(json.dumps(run(stream),indent=2,sort_keys=True))
