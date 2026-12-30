"""Independent standard-library oracle and SQLite receipt checker for the bounded generation demo."""
from hashlib import sha256
import json
from collections import Counter

PROFILES=("main","alarm","calendar","lists","rotated","feedback")
CAP=65536
ZERO=[0,0,0,0]


def need(ok,why):
    if not ok:
        raise ValueError(why)


def canon(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)


def fp(x):
    return sha256(canon(x).encode()).hexdigest()


def evidence(plan,source,op):
    require_int(source,0,5)
    require_int(op,0,2)
    log=plan["settings"][PROFILES[source]]["log"][op]
    result=[]
    for phase in ("proposal","audit"):
        for score,w,u,g in log[phase]:
            need(score==g-6*w,"archive utility")
            result.extend((w,u,g))
    need(len(result)==78,"evidence length")
    return result


def require_int(x,lo,hi):
    need(type(x) is int and lo<=x<=hi,"range")


def state(values):
    need(type(values) is list and len(values)==4,"state")
    for x,limit in zip(values,(CAP,12,12,12)):
        require_int(x,0,limit)


def ballot(raw,inc):
    def stage(start):
        terms=[raw[j:j+3] for j in range(start,start+39,3)]
        ranks=[(6*w-g,w,j) for j,(w,u,g) in enumerate(terms)]
        flags=[int(rank[0]<ranks[inc][0] and w<=terms[inc][0] and u<=terms[inc][1])
               for rank,(w,u,g) in zip(ranks,terms)]
        return ranks,flags
    ranks,proposal=stage(0)
    _,audit=stage(39)
    winner=min((r for r,bit in zip(ranks,proposal) if bit),default=ranks[inc])[-1]
    status="fixed" if winner==inc else "apply" if audit[winner] else "veto"
    return status,[inc,winner]+proposal+audit


def judge(plan,live,method,request):
    state(live)
    state(request[:4])
    if method=="advance":
        source,op=request[4:6]
        raw=request[6:]
        need(len(raw)==78,"counts")
        for x in raw:
            require_int(x,0,CAP)
        frozen=evidence(plan,source,op)
        status,witness=ballot(raw,live[op+1])
        target=live.copy()
        target[op+1]=witness[1]
        if raw!=frozen:
            status="mismatch"
    else:
        need(method=="restore","kind")
        archive,target=request[4:8],request[8:]
        state(archive)
        state(target)
        witness=[]
        status="apply" if archive[1:]!=live[1:] else "fixed"
        if archive!=target or archive[0]>=live[0]:
            status="target"
    if live[0]==CAP:
        status="cap"
    if live!=request[:4]:
        status="stale"
    new=[live[0]+1]+target[1:] if status=="apply" else live.copy()
    return dict(status=status,witness=witness,state=new)


def inspect(plan,source,op,inc):
    # Non-target fields range across nonzero sentinels.
    live=[17,3,8,11]
    live[1+op]=inc
    request=live+[source,op]+evidence(plan,source,op)
    answer=judge(plan,live,"advance",request)
    again=judge(plan,answer["state"],"advance",answer["state"]+request[4:])
    need(answer["state"]==again["state"],"same evidence fixed point")
    return live,request,answer


def grid(plan,execute=None):
    counts=Counter()
    rows=[]
    ticks=[]
    for source in range(len(PROFILES)):
        for op in range(3):
            for inc in range(13):
                live,request,answer=inspect(plan,source,op,inc)
                if execute:
                    report=execute(live,request)
                    ticks.append(report.pop("ticks"))
                    need(report==answer,"grid row")
                rows.append([source,op,inc,answer])
                counts[answer["status"]]+=1
    return dict(rows=len(rows),outcomes=dict(counts),outputs=fp(rows)),ticks


def receipt(root,prev,method,request,report):
    return fp(["hia.generation.commit.v1",root,prev,method,request,report])


def origin(core,plan):
    return fp(["hia.generation.boot.v1",core,fp(plan),ZERO])


def validate(core,plan,entries):
    root=origin(core,plan)
    head=root
    history=[ZERO]
    seen=set()
    for pos,row in enumerate(entries,1):
        method,request,out,tip=row
        live=history[-1]
        need(out==judge(plan,live,method,request) and out["status"]=="apply","journal vote")
        need(out["state"][0]==pos and request[:4]==live,"sequence")
        if method=="restore":
            need(history[request[4]]==request[4:8],"target lineage")
        key=fp([method,request])
        need(key not in seen,"duplicate commit")
        seen.add(key)
        head=receipt(root,head,method,request,out)
        need(head==tip,"journal link")
        history.append(out["state"])
    return head,history,seen
