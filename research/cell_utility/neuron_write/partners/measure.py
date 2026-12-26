"""Score selected keys. The gate and history never receive unselected candidate labels."""
from collections import Counter
from ..context.route import select
from .policy import SIZE,WIDTH,EPOCHS,METHODS


def apply(hits,caller,peers):
    return select(v for i,v in hits.items() if i==caller or i in peers)


def score(rows,calls,scope):
    result = [Counter(edges=len(p)) for p in scope]
    feedback = []
    for owner,slot,kind,hits,before,after,wanted in rows:
        i = calls[owner,slot] if kind=="remote" else owner
        c = result[i]
        choice = apply(hits,i,scope[i])
        key = 32*owner+slot if kind!="near" else -1
        top,kl = after[choice] if choice>=0 else (before,0.)
        c[kind] += 1
        if choice>=0:
            c["active"] += 1
        if choice>=0 and choice//32!=i:
            feedback.append((i,choice//32,choice==key))
            c["good" if choice==key else "bad"] += 1
        if kind=="near":
            c["changed"] += int(top!=before)
            c["kl"] += kl
        else:
            c[kind+"_routed"] += int(choice==key)
            c[kind+"_hits"] += int(top==wanted)
            c[kind+"_base"] += int(before==wanted)
            if choice==key and top!=wanted:
                raise ArithmeticError("selected exact key missed target")
    for r in result:
        if (r["remote"],r["home"],r["near"],r["good"])!=(WIDTH,WIDTH,10*WIDTH,r["remote_routed"]):
            raise ArithmeticError("unbalanced panel or inconsistent feedback")
    return result,feedback


def totals(group):
    out = Counter()
    for r in group:
        out.update(r)
    return out


def summarize(panels):
    by_member = list(map(totals,zip(*panels,strict=True)))
    if not panels or len(by_member)!=SIZE:
        raise ValueError("panel count")
    total = totals(by_member)
    return dict(total=dict(total),top_retained=1-total["changed"]/total["near"],
                mean_kl=total["kl"]/total["near"],
                worst_kl=max(x["kl"]/x["near"] for x in by_member),
                worst_retained=1-max(x["changed"]/x["near"] for x in by_member),
                min_remote=min(x["remote_routed"] for x in by_member),
                max_remote=max(x["remote_routed"] for x in by_member),
                kl_fails=sum(x["kl"]>.005*x["near"] for x in by_member),
                top_fails=sum(20*x["changed"]>x["near"] for x in by_member))


def requirements(cases,method):
    h = cases[method]
    t,a = h["total"],cases["all"]["total"]
    x = t["remote_routed"]
    gains = {"beats_"+k:x>cases[k]["total"]["remote_routed"] for k in ("local","random","shift")}
    return dict(gains,coverage=20*x>=19*a["remote_routed"] and a["remote_routed"]>0,
                kl=h["kl_fails"]==0,top=h["top_fails"]==0,sparse=10*t["edges"]<=a["edges"])


def report(panels):
    if set(panels)!=set(METHODS) or any(len(a)!=EPOCHS for a in panels.values()):
        raise ValueError("incomplete schedules")
    out = {}
    for k,p in panels.items():
        out[k] = dict(first=summarize(p[:1]),early=summarize(p[:4]),late=summarize(p[4:]),
                      primary=summarize(p[1:]),epochs=[summarize([row]) for row in p])
    compare = {k:s["primary"] for k,s in out.items()}
    gates = {m:requirements(compare,m) for m in ("history","refresh")}
    return dict(methods=out,requirements=gates,passed={m:all(g.values()) for m,g in gates.items()})
