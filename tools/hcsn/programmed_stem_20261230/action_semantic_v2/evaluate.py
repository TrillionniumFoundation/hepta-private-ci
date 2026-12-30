"""Commit all proposals before releasing the action string for any scored row."""
import argparse,hashlib,json,sys
from collections import Counter,defaultdict
from data import HERE,rows,pack,digest,tokens,label,observe,within,check,SHA
from native import compile_native
from head import ARMS,evaluate
sys.path.insert(0,str(HERE.parent/"action_recover"))
from holdout import masks,source,OBJ
from basis import marked


def locked():
    raw=(HERE/"LOCK.json").read_bytes()
    for path,h in json.loads(raw).items():
        check(digest((HERE/path).read_bytes())==h,"source changed: "+path)
    return digest(raw)


def layout(x):
    full=digest(pack([x.bounds,[n.representation() for n in x.nodes]]))
    shapes=digest(pack([x.bounds,[(n.role,n.box) for n in x.nodes if n.hit]]))
    return full,shapes


def old(path):
    for x,flag,row,_ in rows(path):
        yield x,row,("development" if flag else "reserved")


def later(test,path):
    sets,meta=masks(test,path)
    for v in source(path,True):
        x=observe(v["messages"])
        yield x,v["messages"],("new_group" if v["episode_id"] in sets["strict_norm"] else "overlap")


def count(c,state,close):
    c[state]+=1
    c["near"]+=int(close)


def summarize(c):
    h,w,f,n=[c[k] for k in ("hit","wrong","false","near")]
    return dict(hit=h,near=n,wrong_box=w,nonclick=f,proposed=h+w+f,net=h-4*(w+f),
                net_near=n-4*(h-n+w+f),net10=h-10*(w+f))


def evaluate_partition(test,deps,path=None):
    fixed=locked()
    native,identity=compile_native(deps)
    screens=set()
    shapes=set()
    if path:
        for x,_,_ in old(test):
            screen,geometry=layout(x)
            screens.add(screen)
            shapes.add(geometry)
    pending=[]
    seal=hashlib.sha256()
    calls=titles=candidates=0
    for x,row,group in (later(test,path) if path else old(test)):
        screen,geometry=layout(x)
        if group=="development":
            screens.add(screen)
            shapes.add(geometry)
        prop,kind,words=evaluate(x,native)
        calls+=len(words)
        candidates+=len(x.nodes)
        titles+=sum(len(n.titles) for n in x.nodes)
        check(all(i==-1 or (0<=i<len(x.nodes) and x.nodes[i].hit) for i in prop.values()),"invalid proposal")
        seal.update(pack([digest(pack(x.representation())),prop,kind,words]))
        pending.append((x,group,row,screen,geometry,prop,kind))
    before_answers=seal.hexdigest()
    check(len(pending)==(12624 if path else 8417),"incomplete scan")
    stats=defaultdict(Counter)
    reports=defaultdict(lambda:defaultdict(Counter))
    families=defaultdict(lambda:defaultdict(Counter))
    pair=defaultdict(lambda:defaultdict(Counter))
    for x,group,row,screen,geometry,proposals,kind in pending:
        groups=["all",group]
        if group in ("reserved","new_group"):
            if screen not in screens:groups.append("different_screen")
            if geometry not in shapes:groups.append("different_geometry")
        point=label(row)
        good=set() if point is None else {i for i,n in enumerate(x.nodes) if n.hit and within(n.box,point)}
        for g in groups:
            stats[g].update(n=1,positive=int(point is not None),reachable=int(bool(good)))
        outcome={}
        for arm,i in proposals.items():
            state="abstain" if i<0 else "false" if point is None else "hit" if i in good else "wrong"
            close=state=="hit" and marked(x.nodes[i].box,point,x.bounds,5)
            outcome[arm]=state
            for g in groups:
                count(reports[g][arm],state,close)
                if arm=="hia" and kind is not None:
                    count(families[g][kind],state,close)
        if group in ("reserved","new_group","development"):
            for arm,s in outcome.items():
                pair[group][arm][outcome["hia"]+"_"+s]+=1
    formatted={}
    for g,counted in sorted(stats.items()):
        arms={a:summarize(c) for a,c in reports[g].items()}
        check(arms["hia"]==arms["same_rule"],"not paired")
        formatted[g]=dict(denominator=dict(counted),arms=arms,
                          by_role={a:summarize(c) for a,c in families[g].items()})
    if not path:
        check(stats["all"]==dict(n=8417,positive=4536,reachable=2644),"changed source metrics")
        check(stats["development"]["n"]==5143 and stats["reserved"]["n"]==3274,"split")
    else:
        check(stats["new_group"]["n"]==6210,"new split")
    return dict(frozen=fixed,corpus=OBJ["lfs"]["sha256"] if path else SHA,decisions=before_answers,
                calls=calls,candidates=candidates,titles=titles,native=identity,groups=formatted,pairs=pair)


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("test")
    a.add_argument("deps")
    a.add_argument("--last")
    p=a.parse_args()
    print(json.dumps(evaluate_partition(p.test,p.deps,p.last),sort_keys=True,indent=2))
