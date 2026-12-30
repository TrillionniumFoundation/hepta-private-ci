"""Two independent values in each HIA row, selected by object scope, not question."""
from pathlib import Path
import sys,json,time
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_temporal as t
from mq_temporal import mem,facts,r,hia,file,check
from hia_q38 import S,Q
class Array:
    def __init__(self,parent,edits):
        self.parent=parent
        self.edits=edits.copy()
        self.rows={}
        self.odd=0
        self.hits=0
        pages={}
        for k,v in sorted(self.edits.items()):
            block,slot=mem.address(k)
            prev=parent.lookup(block)
            pages[block]=mem.write(pages.get(block,prev),slot,mem.qid(v))
        for block,new in pages.items():
            old=parent.lookup(block)
            self.rows[block]=tuple((j//2,10+j//2,a//2,b//2,0) for j,(a,b) in enumerate(zip(old,new,strict=True)))
    def view(self,scope):
        return View(self,scope)
    def read(self,k,bit):
        block,slot=mem.address(k)
        if block not in self.rows:
            check(not bit,'absent patch')
            return self.parent.get(k)
        self.hits+=1
        x=[0]*32
        x[slot+10*int(bit)]=Q
        y,c=self.parent.engine.step(x,self.rows[block],[0]*20)
        check(all((j//2==slot or (a==b==0)) and b in (0,S//2) for j,(a,b) in enumerate(zip(y,c,strict=True))),'separation')
        self.odd+=sum(bool(a) for a in c)
        hi,lo=[2*y[j]+int(c[j]!=0) for j in (2*slot,2*slot+1)]
        check(hi<Q and lo<Q,'range')
        u=hi*Q+lo
        return 'Q'+str(u) if 0<u<mem.MAX else None
class View:
    def __init__(self,owner,scope):
        self.owner=owner
        keys=frozenset(scope)
        check(all(owner.edits.get(k)==scope[k] and scope[k] for k in keys),'scope mismatch')
        self.keys=keys
    def get(self,k):
        check(self.owner is not None,'retired')
        return self.owner.read(k,k in self.keys)
    def close(self):
        self.owner=None
        self.keys=frozenset()
def edge_cases(engine):
    k=('Q1','P1')
    vs=(1,Q-1,Q,Q+1,mem.MAX-2,mem.MAX-1)
    n=0
    for old in (0,*vs,mem.MAX):
        table={} if not old else {k:({'Q1','Q2'} if old==mem.MAX else {'Q'+str(old)})}
        base=mem.Parent(table,engine)
        for new in vs:
            d={k:'Q'+str(new)}
            a=Array(base,d)
            check(a.view({}).get(k)==base.get(k) and a.view(d).get(k)==d[k],'extrema')
            n+=2
    return n
def paths(task,view,active,selected):
    if not task:return ()
    u,path=task
    stream=[]
    for k in path:
        key=(u,k)
        u=view.get(key)
        stream.append((k,'own' if key==selected else 'other' if key in active else 'old',u is not None))
        if u is None:break
    return tuple(stream)

def execute(src,cap):
    start=time.monotonic()
    pred=cap/'outputs.jsonl'
    check(file(pred)=='95bc7618e042dbfd66f54a1e2ed56b5e0685af32a227ee93f8fb99530273420d','predictions')
    check(r.sources()==t.LOCK,'freeze')
    items=t.load(src)
    table,names,_=facts.graph(items)
    rels=Counter()
    edits={}
    labels={}
    for c in items:
        edit,l,conflict=r.requests(c)
        check(not conflict and len(edit)==1,'format')
        for dest,val in edit.items():
            check(edits.setdefault(dest,val)==val,'conflict')
        for k,v in l.items():check(labels.setdefault(k,v)==v,'name conflict')
    engine=hia.CarryNative()
    limits=edge_cases(engine)
    base=mem.Parent(table,engine)
    arr=Array(base,edits)
    child=arr.view(edits)
    old=arr.view({})
    counts=Counter()
    for k,v in table.items():
        check(old.get(k)==mem.single(v) and child.get(k)==edits.get(k,mem.single(v)),'matrix')
        counts['prior_checks']+=1
    pilots=list(edits.items())
    for j,(k,v) in enumerate(pilots):
        for bad in ({k:base.get(k)},{('Q1','P999999'):v}):
            try:arr.view(bad)
            except ValueError:counts['invalid_scopes']+=1
            else:raise ValueError('invalid scope')
        ed=arr.view({k:v})
        for other,target in pilots:
            check(ed.get(other)==(target if other==k else mem.single(table[other])),'crosstalk')
            counts['grid']+=1
        ed.close()
    checks=engine.calls
    control=[]
    run=time.monotonic()
    with pred.open() as f:
        for c,line in zip(items,f,strict=True):
            snap,_=json.loads(line)
            edit,l,conflict=r.requests(c)
            single=arr.view(edit)
            key=next(iter(edit))
            def solve(task,frozen,kind):
                before,tail,exact=frozen
                y=r.votes(task,old,single,names,l)
                check([list(x) for x in y]==frozen,'single equality')
                counts[kind+'_votes']+=len(y)
                joint=r.votes(task,old,child,names,labels)[-1]
                scope=y[-1]
                if joint[0]!=scope[0]:
                    counts[kind+'_different']+=1
                    seq=paths(task,single,edits,key)
                    tac=paths(task,child,edits,key)
                    if kind=='structured':
                        control.append(dict(length=len(task[1]),isolated=seq,shared=tac))
                    if any(tag=='own' for _,tag,_ in seq):
                        rels[str((seq,tac))]+=1
                        counts[kind+'_affected_own_edit']+=1
                return scope[0],joint[0]
            solve(r.baseline(c),snap['structured'],'structured')
            for row in snap['english']:solve(row['parse'],row['votes'],'english')
            single.close()
            try:single.get(key)
            except ValueError:counts['revoked']+=1
            else:raise ValueError('active after retirement')
            check(child.get(key)==edit[key] and old.get(key)==mem.single(table[key]),'unrelated view')
    counts['previous_world_coefficient_bytes']=len(items)*20*8
    counts['selected_key_indices_uint8_bytes']=len(items)
    counts['paired_numeric_bytes']=len(arr.rows)*20*2*8
    check(len(edits)<=256,'index')
    check(base.start==base.fingerprint(),'base')
    child.close()
    old.close()
    return dict(program=file(__file__),claims=len(edits),pages=len(arr.rows),counts=counts,
        parent=base.start,odd_residues=arr.odd,extreme_checks=limits,hits=arr.hits,
        faults=control,own_changes=rels,prior_predictions=file(pred),
        private_votes_equal=True,full_calls=engine.calls,before_replay=checks,
        replay_seconds=time.monotonic()-run,seconds=time.monotonic()-start)
if __name__=='__main__':
    print(json.dumps(execute(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
