"""One irreversible advance under every later nonnegative mixture of seven observed tasks."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from market_pool import BASE,IDS,NAMES,PEOPLE,ROOT,STATES,blend,body,budget,read,require,validate,verify

GOOD=tuple(k for k in NAMES if k!=BASE)
SCENARIOS=(BASE,*GOOD)
CASES=tuple(product(("fixed","joining"),("fraction","units")))
PAIRS=tuple((s,p,j) for s,p in IDS for j in PEOPLE if not j&s)
N=len(IDS)
DIMENSION=N*(1+len(SCENARIOS))+1


def interval_games(v,f):
    for name in SCENARIOS:
        mix={BASE:F(1)}
        if name!=BASE:
            mix[name]=F(2,budget(v[name]))
        w,h=blend(v,f,mix)
        yield name,w,h,F(name==BASE)


def rows(v,f,mode,scale):
    """Each pair yields a sparse row, lower bound and unique label. Variables nonnegative."""
    require((mode,scale) in CASES,"advance mode")
    y={a:i for i,a in enumerate(IDS)}
    loss=DIMENSION-1
    for s in STATES:
        r={y[s,p]:1 for p in PEOPLE if s&p}
        yield {j:-1 for j in r},-v[BASE][s],("available",s)
        r[loss]=v[BASE][s] if scale=="fraction" else 1
        yield r,v[BASE][s],("min",s)
    if mode=="joining":
        for s,p,j in PAIRS:
            yield {y[s|j,p]:1,y[s,p]:-1},0,("grow",s,p,j)
    for k,(name,w,h,r) in enumerate(interval_games(v,f),1):
        x={a:N*k+i for i,a in enumerate(IDS)}
        for s in STATES:
            members=[p for p in PEOPLE if s&p]
            yield {x[s,p]:-1 for p in members},-w[s],(name,"cap",s)
            for sub in STATES:
                if not sub&~s:
                    yield {x[s,p]:1 for p in members if sub&p},w[sub],(name,"core",s,sub)
            for p in members:
                if len(members)>=3:
                    yield {x[s,p]:1},h,(name,"floor",s,p)
                yield {x[s,p]:1,y[s,p]:-1},0,(name,"paid",s,p)
        for s,p,j in PAIRS:
            yield {x[s|j,p]:1,x[s,p]:-1},-r,(name,"step",s,p,j)


def verify_pair(v,f,mode,scale,proof):
    require(set(proof)=={"primal","dual"},"format")
    values=list(map(F,proof["primal"]))
    require(len(values)==DIMENSION and min(values)>=0,"advance values")
    cons=list(rows(v,f,mode,scale))
    dual={int(i):F(z) for i,z in proof["dual"].items()}
    require(len(dual)==len(proof["dual"]) and all(0<=i<len(cons) and p>0 for i,p in dual.items()),
            "dual support")
    costs=[F(0)]*DIMENSION
    paid=F()
    for i,(a,b,description) in enumerate(cons):
        require(sum(values[j]*q for j,q in a.items())>=b,"primal "+str(description))
        if i in dual:
            for j,q in a.items():
                costs[j]+=dual[i]*q
            paid+=dual[i]*b
    require(max(costs[:-1])<=0 and costs[-1]<=1 and paid==values[-1],"dual bound")
    plan=dict(zip(IDS,values[:N],strict=True))
    finals={}
    for k,(name,w,h,r) in enumerate(interval_games(v,f),1):
        final=dict(zip(IDS,values[k*N:(k+1)*N],strict=True))
        validate(w,h,r,final)
        finals[name]=final
    return paid,plan,finals


def certificates():
    v,f=read()
    proof=json.loads((ROOT/"market_advance_proof.json").read_bytes())
    require(set(proof)=={m+"_"+s for m,s in CASES},"four problems")
    winners={}
    for mode,scale in CASES:
        amount,advance,plans=verify_pair(v,f,mode,scale,proof[mode+"_"+scale])
        peak=F(1,2) if mode=="fixed" else F(2)
        require(amount==(peak/4 if scale=="fraction" else peak),"sharp optimum")
        for s in STATES:
            pre=sum(advance[s,p] for p in PEOPLE if s&p)
            require(pre==v[BASE][s]-(peak if s==9 else 0),"statewise frontier")
        if scale=="fraction":
            winners[mode]=(advance,plans)
    singles=verify(json.loads((ROOT/"market_pool_basis.json").read_bytes()))
    return v,f,singles,winners


def known_end(v,f,singles,winners,mode,later):
    require(mode in winners and set(later)<=set(NAMES) and
            all(type(q) in (int,F) and q>=0 for q in later.values()),"future")
    y,plans=winners[mode]
    weights={k:F(later.get(k,0))+int(k==BASE) for k in NAMES}
    w,floor=blend(v,f,weights)
    cover=sum(weights[k]*budget(v[k])/2 for k in GOOD)
    fraction=min(F(1),weights[BASE]/cover) if cover else F(0)
    remaining=weights[BASE]-fraction*cover
    coeff={k:weights[k]*fraction*budget(v[k])/2 for k in GOOD}
    require(remaining>=0 and remaining+sum(coeff.values())==weights[BASE],"prefix units")
    final={i:remaining*plans[BASE][i]+sum(
        coeff[k]*plans[k][i]+(1-fraction)*weights[k]*singles[k][i] for k in GOOD)
           for i in IDS}
    validate(w,floor,remaining,final)
    require(all(final[i]>=y[i] for i in IDS),"individual retention")
    if mode=="joining":
        require(all(final[t,p]>=y[s,p] for s,p in IDS for t in STATES if not s&~t),
                "end after arbitrary joins")
    return w,remaining,final


def payout(v,f,singles,winners,mode,start,end,later):
    require(type(start) is int and type(end) is int and start in STATES and end in STATES
            and (start==end or (mode=="joining" and not start&~end)),"population path")
    w,r,x=known_end(v,f,singles,winners,mode,later)
    y=winners[mode][0]
    early={p:y.get((start,p),F(0)) for p in PEOPLE if end&p}
    after={p:x[end,p]-early[p] for p in early}
    require(min(after.values())>=0 and sum(early.values())+sum(after.values())==w[end],
            "no recall and exact budget")
    amount=v[BASE][start]-sum(early.values())
    require(amount>=0 and amount+w[end]-v[BASE][start]==sum(after.values()),"unreleased value")
    return dict(early={str(p):str(z) for p,z in early.items()},reserve=str(amount),
                final_extra={str(p):str(z) for p,z in after.items()},loss=str(r),worth=str(w[end]))


def run(requests):
    state=certificates()
    out=[]
    for row in requests:
        require(set(row)=={"mode","start","end","future"} and isinstance(row["future"],dict),
                "request format")
        later={k:F(q) for k,q in row["future"].items() if type(q) in (int,str)}
        require(len(later)==len(row["future"]),"exact amounts")
        out.append(payout(*state,row["mode"],row["start"],row["end"],later))
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(json.load(sys.stdin)))+b"\n")
