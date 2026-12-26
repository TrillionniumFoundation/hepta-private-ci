"""Find a bit threshold using only the prescribed single-item model."""
import json
from pathlib import Path
import sys

from . import law as a

x,p,check = a.x,a.b.p,a.check


def solve():
    files = a.identity()
    start = x.source.timestamp()
    den,weights = a.probabilities()
    hist = [a.histogram(rows,den,a.m.B) for rows in weights]
    denominator = 132*den**a.m.B
    costs = dict(markov=p.interval(start))
    noted = x.source.timestamp()
    base,bounds,selected,margin = a.limits(hist,denominator)
    costs["search"] = p.interval(noted)
    noted = x.source.timestamp()
    theta = [sum(row[selected:]) for row in hist]
    norm,law = a.peer_law(theta,denominator)
    exact = a.risk(hist,denominator,law,norm)
    check(bounds[selected][0]<=exact[0]<=exact[1]<=bounds[selected][1])
    data = a.encode(law)
    table = a.restore(data)
    check(table.shape==(48,96))
    costs["exact"] = p.interval(noted)
    report = dict(files=files,unit=a.UNIT,precision=a.PRECISION,den=den,initial_den=denominator,
                  histogram=x.digest(json.dumps(hist,separators=(",",":")).encode()),prior=list(map(str,base)),
                  risk={i:list(map(str,pair)) for i,pair in bounds.items()},selected=selected,
                  certified=margin>0,margin=str(margin),exact=list(map(str,exact)),
                  lookup=data,payload=48*96*10,decoded_bytes=table.nbytes)
    check(files==a.identity())
    costs["all"] = p.interval(start)
    return report,costs


if __name__=="__main__":
    report,costs = solve()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(costs,indent=2,sort_keys=True),file=f)
    print(json.dumps(report,indent=2,sort_keys=True))
