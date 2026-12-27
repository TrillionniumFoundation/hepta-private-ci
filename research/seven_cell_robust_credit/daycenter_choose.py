"""Same official optimizer and metered inputs. Deploy its winner or a blended response."""
import json
from pathlib import Path
import sys

from daycenter import Kernel, SLOPES, features, measured, slope_table, train
from fremont_daily import (IMAGE, NAMES, YEARS, budget, check, days, engine, fingerprint,
                           optimize, tasks, wire)

# The existing adapter treats names only as opaque tokens in a cycle.
TOKEN = dict(zip(SLOPES, NAMES, strict=True))
NAME = {v:k for k,v in TOKEN.items()}
START = ("gap", "auto")


def translated(z):
    return dict(start=NAME[z["start"]], external=NAME[z["external"]],
                panel={NAME[k]:v for k,v in z["panel"].items()},
                accepted=[NAME[k] for k in z["accepted"]],
                moves=[[NAME[k],NAME[m]] for k,m in z["moves"]],
                trace=[[NAME[k],batch,loss] for k,batch,loss in z["trace"]])


def leave_out(evidence):
    order, panel = evidence["accepted"], evidence["panel"]
    check(all(len(row)==10 for row in panel.values()))
    return [min(order,key=lambda n:sum(panel[n])-panel[n][i]) for i in range(10)]


def deploy(names, slopes):
    return [sum(slopes[n][j] for n in names)//len(names) for j in range(48)]


def observe(folder, year):
    a, b = (days(folder, year, p) for p in "AB")
    pre, post = train(a), train(a+b)
    return pre,post,tasks(b),dict(A=fingerprint(a),B=fingerprint(b),fit=fingerprint([pre,post]))


def search(native, folder, wheel, rule, start):
    expected = {str(y)+p+".csv" for y in YEARS for p in "AB"}
    check(not folder.is_symlink() and {p.name for p in folder.iterdir()} == expected)
    check(all(p.is_file() and not p.is_symlink() for p in folder.iterdir()))
    k = Kernel(native)
    module = engine(wheel)
    out = {}
    for year in YEARS:
        pre,post,blocks,meta = observe(folder,year)
        slopes = slope_table(post,k)
        views = [features(b,pre) for b in blocks]
        def measure(token,i):
            return measured(views[i],[SLOPES[NAME[token]]]*48,k)["loss"]
        candidate, transcript = optimize(module,year,TOKEN[start],measure,"E")
        z = translated(transcript)
        check(z["external"] == NAME[candidate])
        names = [z["external"]] if rule=="E" else leave_out(z)
        out[str(year)] = dict(input=meta, bill=budget(blocks,z["trace"]), evidence=z,
                              choice=dict(names=names, weights=deploy(names,slopes)))
    return dict(image=IMAGE, rule=rule, start=start, years=out, native=k.calls)


def use(native, folder, lock, rule, start):
    k = Kernel(native)
    out = {}
    for year in YEARS:
        y = str(year)
        run = lock["runs"][start][y]
        picked = lock["choices"][start][rule][y]
        _,post,_,meta = observe(folder,year)
        check(meta == run["input"])
        slopes = slope_table(post,k)
        check(picked["weights"] == deploy(picked["names"],slopes))
        c = days(folder,year,"C")
        out[y] = measured(features(c,post),picked["weights"],k)
    return dict(years=out,native=k.calls)


if __name__ == "__main__":
    binary,phase,root,source,rule,start = sys.argv[1:]
    check(start in START and rule in ("E","H"))
    if phase=="ab":
        result = search(Path(binary), Path(root), Path(source), rule, start)
    else:
        check(phase=="c")
        result = use(Path(binary), Path(root), json.loads(Path(source).read_bytes()), rule, start)
    sys.stdout.buffer.write(wire(result))
