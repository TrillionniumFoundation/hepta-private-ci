"""Delayed counterfactual loss updates. All methods see the same resolved outcomes, including review."""
import json,collections,bisect,itertools,csv,hashlib,inspect,sys
from pathlib import Path
import model
p=Path(__file__).resolve().parent
# Instrument the already checked forecast clock. Neither callbacks receives the complete stream.
source=inspect.getsource(model.simulate).replace('ids=False','issue,settle,ids=False').replace('        if u in data:', '        settle(u,data.get(u))\n        if u in data:').replace('    assert n==','        issue(target,waiting[target])\n    assert n==')
ns=dict(vars(model));exec(source,ns);sim=ns['simulate']
class State:
    def __init__(self):
        self.scores=[];self.history=collections.deque()
    def add(self,x):
        if len(self.history)==96:
            old=self.history.popleft();self.scores.pop(bisect.bisect_left(self.scores,old))
        bisect.insort(self.scores,x);self.history.append(x)
    def radius(self,pct):
        return self.scores[(len(self.scores)*pct-1)//100] if self.scores else None
class Limit:
    def __init__(self,lock,joint=False):
        self.joint=joint;self.hold=0;self.peak=0
        self.lock=lock;self.n=self.cost=self.reviews=self.err=self.reserved=self.force=self.excess=self.finite_score=0
    def left(self):return self.n-10*self.err-9*self.reserved
    def cash(self):return 1050*self.n-self.cost-self.hold
    def pledge(self,r,scale):return 0 if r is None else 8950+min(1000,r*1000//scale)
    def send(self,r,scale):
        if self.joint and r is not None:
            if self.cash()<self.pledge(r,scale) or r>=scale:r=None;self.force+=1
        if self.lock and r is not None and self.left()<9:
            r=None;self.force+=1
        if self.joint:self.hold+=self.pledge(r,scale);assert self.cash()>=0
        self.reserved+=int(r is not None)
        assert not self.lock or self.left()>=0
        return r
    def settle(self,r,error,scale):
        if self.joint:self.hold-=self.pledge(r,scale)
        self.reserved-=int(r is not None)
        if error is not None:
            self.n+=1
            self.reviews+=int(r is None)
            self.err+=int(r is not None and error>r)
            self.cost+=loss(error,r,scale)
            if r is not None:self.finite_score+=min(1000,r*1000//scale)
            self.excess=max(self.excess,10*self.err-self.n)
        if self.joint:assert self.cash()>=0 and self.hold>=0
        assert self.reserved>=0 and (not self.lock or self.left()>=0)
def loss(e,r,scale):
    if r is None:return 1000
    return min(1000,r*1000//scale)+10000*int(e>r)
def panel(data,h,d):
    # Same fixed 2% envelope as R9. Scale depends only on past settled persistence errors.
    saved=spent=reserve=0
    fixed=State();hist=State();ref=State();openq={}
    modes=['review','anchor90','raw90','cap90','cap95','adapt','adapt_cap','cap99','filtered','joint']
    gates={k:Limit(k.startswith('cap') or k in ('adapt_cap','filtered','joint'),k=='joint') for k in modes}
    values=[0]*5
    def issue(u,v):
        nonlocal reserve
        b=v[7];want=v[10];cash=102*saved//100-spent-reserve
        a=max(b-cash,min(b+cash,want));reserve+=abs(b-a)
        assert reserve+spent<=102*saved//100
        scale=max(1,2*(fixed.radius(95)or 0))
        radii=[None]+[hist.radius(i)for i in (80,90,95,99)]
        best=min(range(len(values)),key=values.__getitem__)
        proposed=[None,ref.radius(90),radii[2],radii[2],radii[3],radii[best],radii[best],radii[4],radii[4]if radii[4]is not None and radii[4]<scale else None,radii[4]]
        openq[u]=(a,b,v[0],scale,radii,[gates[m].send(r,scale)for m,r in zip(modes,proposed)])
    def resolve(u,y):
        nonlocal reserve,saved,spent
        if u not in openq:return
        a,b,last,scale,options,actions=openq.pop(u);reserve-=abs(a-b)
        ea=eb=None
        if y is not None:
            ea=abs(y-a);eb=abs(y-b)
            fixed.add(abs(y-last));ref.add(eb);hist.add(ea)
            saved+=eb;spent+=ea
            for i,r in enumerate(options):values[i]+=loss(ea,r,scale)
        for m,r in zip(modes,actions):gates[m].settle(r,eb if m=='anchor90' else ea,scale)
        assert reserve+spent<=102*saved//100
    ans,_=sim(dict(data),h,d,issue,resolve)
    assert not openq and not reserve and ans[8]==saved
    for m,s in gates.items():
        assert s.n==ans[0]and s.reserved==s.hold==0
        yield [m,s.n,s.err,s.excess,s.reviews,s.force,s.finite_score,s.cost,saved,spent]
def run(datasets):
    lines=[]
    for tag,table in datasets.items():
        for i,(name,rows) in enumerate(sorted(table.items())):
            for h,d in itertools.product([1,6,24],[0,6]):
                for r in panel(rows,h,d):lines.append([tag,i,h,d,*r])
    return lines
def summary(lines):
    out={}
    for k in sorted(set(x[4]for x in lines)):
        rows=[r for r in lines if r[4]==k];g=list(zip(*rows))
        out[k]=[len(rows),sum(g[5]),sum(g[6]),max(g[7]),sum(g[8]),sum(g[9]),sum(g[10]),sum(g[11])]
    return dict(summary=out,sha256=hashlib.sha256(json.dumps(lines,separators=(',',':')).encode()).hexdigest())
if __name__=='__main__':
    datasets={k:json.loads((p/(k+'.json')).read_text())for k in ['colab','kaggle','m4']}
    lines=run(datasets)
    with (p/'panels.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('set seq h delay method arrived misses max_excess_x10 reviewed forced width_milli cost_milli baseline_abs point_abs'.split());w.writerows(lines)
    r=summary(lines);print(r);(p/'summary.json').write_text(json.dumps(r,sort_keys=True))
