"""Where did new coverage come from? Post-hoc accounting, not an additional admission rule."""
import json

from ballot_learn import benefit,measure
from open_decoder import BASE,body,require
from open_tasks import LETTERS
from three_audit import evaluate,read
from three_panel import TEACHERS,streams


def mask(z):
    require(type(z) is str and len(z)==1 and z in "0123456789abcdef","action")
    return "".join(c for j,c in enumerate(LETTERS[:4]) if int(z,16)&(1<<j))


def details(a,b,rows):
    out = {}
    for i in range(0,len(rows),64):
        ix = slice(i,i+64)
        out[rows[i][0]] = benefit(a[ix],b[ix],rows[ix])
    return out


def profile():
    rows = streams()[1]
    live,report = evaluate(read(BASE))
    teachers = {k:live[k]["tool"][128:] for k in TEACHERS}
    covered = [sum((teachers[k][i]==g)<<j for j,k in enumerate(TEACHERS)) for i,(_,_,g) in enumerate(rows)]
    require([covered.count(j) for j in range(8)]==report["held"]["patterns"],"coverage bins")
    raw = json.loads((BASE/"three_outputs.json").read_bytes())
    result = {}
    for name in ("ridge","bp"):
        groups = {k:[mask(z) for z in v[name]] for k,v in raw.items()}
        whole = groups["7"]
        counts = []
        for m in range(8):
            subset = [i for i,bits in enumerate(covered) if bits==m]
            counts.append(measure([whole[i] for i in subset],[rows[i] for i in subset]))
        require(list(map(sum,zip(*counts,strict=True)))==measure(whole,rows),"coverage partition")
        result[name] = dict(bins=counts,teachers={k:benefit(whole,v,rows) for k,v in teachers.items()},
                            relative_to_q=details(whole,groups["2"],rows),
                            relative_to_full=benefit(whole,groups["full"],rows))
    return result


if __name__=="__main__":
    print(body(profile()).decode())
