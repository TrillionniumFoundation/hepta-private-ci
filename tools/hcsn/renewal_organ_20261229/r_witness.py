"""Self-maintained witness weights. Only a bank delta can trigger writes."""
from pathlib import Path
import sys,time,json,struct
from hashlib import sha256
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_runner import file,mem,hia,check
import r_guard as g

class Witness:
    """Finite-depth reachability after removing every committed edit key.
    The control graph changes autonomously when a relation is overwritten or restored.
    """
    def __init__(self,old,engine):
        self.all={(x,r):y for x,r,y in old}
        self.child=defaultdict(dict)
        self.parents=defaultdict(set)
        self.ends=Counter()
        for x,r,y in old:
            self.child[x][r]=y
            self.parents[y].add((x,r))
            self.ends[y]+=1
        self.layers=[{} for i in range(5)]
        self.db=mem.Parent({},engine)
        self.stats=Counter()
        self.absent=set()
        self.serial=0
        self.rebuilds=0
        touched=set(self.child)
        self.update(touched)
        self.initial=self.db.fingerprint()
    @staticmethod
    def key(x,y):
        # State 1 represents fallback, ordinary sources are shifted by one.
        return ('Q'+str(x+1),'P'+str(y))
    def ink(self,x,y,present):
        k=self.key(x,y)
        block,slot=mem.address(k)
        before=self.db.lookup(block)
        after=mem.write(before,slot,int(present))
        check(before!=after,'nonminimal write')
        if after==mem.ZERO:self.db.pages.pop(block,None)
        else:self.db.pages[block]=after
        self.stats['added' if present else 'removed']+=1
    def terms(self,x,depth):
        if depth==1:return frozenset(self.child.get(x,{}).values())
        previous=self.layers[depth-1]
        return frozenset(t for y in self.child.get(x,{}).values() for t in previous.get(y,()))
    def support(self,x):
        return frozenset().union(*(self.layers[d].get(x,()) for d in (2,3,4)))
    def update(self,roots):
        old={}
        active=roots.copy()
        for depth in range(1,5):
            changed=set()
            for x in active:
                self.stats['recomputed']+=1
                new=self.terms(x,depth)
                if self.layers[depth].get(x,frozenset())==new:continue
                if x not in old:old[x]=self.support(x)
                self.layers[depth][x]=new
                changed.add(x)
            active=roots|{z for x in changed for z,r in self.parents.get(x,())}
        count=0
        for x,prev in old.items():
            now=self.support(x)
            for y in prev^now:
                self.ink(x,y,y in now)
                count+=1
        if self.serial==0:
            for y in self.ends:self.ink(0,y,True)
            self.stats['initial_entries']=count+len(self.ends)
            self.serial+=1
    def edit(self,ops,clear=False):
        check(len(set(ops))==len(ops),'repeat operation')
        check(all((k in self.absent)==clear for k in ops),'generation mismatch')
        roots=set()
        endpoints={}
        for k in ops:
            if clear:self.absent.remove(k)
            else:self.absent.add(k)
            if k not in self.all:continue
            x,r=k;y=self.all[k]
            roots.add(x)
            endpoints.setdefault(y,self.ends[y]>0)
            if clear:
                self.child[x][r]=y;self.parents[y].add(k);self.ends[y]+=1
            else:
                del self.child[x][r];self.parents[y].remove(k);self.ends[y]-=1
        for y,before in endpoints.items():
            if (self.ends[y]>0)!=before:self.ink(0,y,not before)
        self.update(roots)
        self.serial+=1
        self.stats['transactions']+=1
    def retain(self,before,heads):
        y=int(before[1:])
        values=set(heads) or {0}
        return any(self.db.get(self.key(x,y))=='Q1' for x in sorted(values))
    def audit(self):
        # Independent full rebuild from intact root triples at this version.
        graph=defaultdict(set)
        for (x,r),y in self.all.items():
            if (x,r) not in self.absent:graph[x].add(y)
        frontier={k:set(v) for k,v in graph.items()}
        for step in range(1,5):
            check({k:v for k,v in self.layers[step].items() if v}==frontier,'level')
            if step==4:break
            frontier={x:targets for x,s in graph.items()
                      if (targets:={z for y in s for z in frontier.get(y,())})}
        self.rebuilds+=1
    def inspect(self):
        # Check every selected and absent slot packed in the actual matrices.
        rows=Counter()
        for (prop,block),page in self.db.pages.items():
            y=int(prop[1:])
            for j in range(10):
                x=10*block+j-1
                need=self.ends[y]>0 if x==0 else y in self.support(x)
                check(page[2*j:2*j+2]==mem.pack(int(need)),'physical')
                rows['units']+=1
                rows['set']+=need
        expected=sum(self.ends[k]>0 for k in self.ends)+sum(len(self.support(x)) for x in self.child)
        check(rows['set']==expected,'complete')
        return dict(rows,pages=len(self.db.pages),fingerprint=self.db.fingerprint())
REQUIRED={"100":"47c2d8e859118c9ee3153f4ebbbe1bb50ab7f0805e0e670093c36077ca89a0bc","1000":"e299408e0d501fd95b3ebedd756381481dd6c23a82b4ddc1b60b1406c0500051","3000":"cd149b9a810d21b3bd41eeaa8c769689d660f971c3b1cc062c757de73dcac34f","6334":"cdca08a8b2911b411308db0c5cfbdd00b2b39f4bc31383e348d4b51028f6b9fc","base":"9c256d85aee407059bc5e2555d35268db9fdeae055d44edfe3e0be37bc136520","queries":"b4e72471fd34bee687b3d32fb4d07caa3bfe25620b1c030186d65242e043feed"}
LOCK={"100":["dc69a257b10bd72203ff7071fd4e46b004353fdce45e190bea9945f62f81e8cb","0113bef3f17727faee69d57a3bf888e99646b79f0eb8a53e62b3111d96916c41"],"1000":["30ad154caaa9244e04f30a9f4361d8640a98dbd2e5fff96d142157119f69671a","ac09ae39545795684282e4bcc16703276e5c40589f08c3f4a6371d69656cbce3"],"3000":["2e6f2eee1c9fcdec8e6d559764473a074d31d8a1495f4499c657bb604494780f","acc4fd3d794c318f1499bcf0afc22f25e0551ebb59611added1cee2d32cc85a1"],"6334":["7465dc421fa3f6f174d15876972f22a2c10184d93ac11d97edabdda666ba8cbf","32cd45bbc4c72ee048e960ff92c40c821af65725fe1189419d7cc6eaf72a36d8"]}
def replay(bundle,prior,guard):
    check(json.loads((bundle/'owner.json').read_bytes())['blobs']==REQUIRED,'projection')
    read=g.checked
    old,names=read(bundle/'base.json',REQUIRED['base'])
    q=read(bundle/'queries.json',REQUIRED['queries'])
    # Only the owner-validated public bank is used for online triggers, not test roles.
    text=g.Unchanged(old,names,[])
    subjects=[text.mention(v)[0] for v in q]
    engine=hia.CarryNative()
    t0=time.monotonic()
    w=Witness(old,engine)
    w.audit()
    initial=w.inspect()
    runs={}
    for k in g.o.src.K:
        t=time.monotonic()
        edits,_=read(bundle/(str(k)+'.json'),REQUIRED[str(k)])
        a=prior/(str(k)+'.jsonl');b=guard/(str(k)+'.jsonl')
        check([file(a),file(b)]==LOCK[str(k)],'predictions')
        ops=[(x,r) for x,r,y in edits]
        check(len(ops)==len(set(ops)),'overlap')
        batches=[ops[i:i+128] for i in range(0,len(ops),128)]
        before=w.stats.copy()
        for batch in batches:
            w.edit(batch)
            w.audit()
        active=w.inspect()
        once=w.stats-before
        state=w.db.fingerprint()
        try:w.edit(batches[0])
        except ValueError:pass
        else:raise ValueError('accepted duplicate edit')
        check(w.db.fingerprint()==state,'partial rejection')
        start=engine.calls
        changed=Counter()
        with a.open() as f,b.open() as h:
            for heads,row,prior_decisions in zip(subjects,map(json.loads,f),map(json.loads,h),strict=True):
                parent=row['parent'][0];new=row['primary'][0]
                if parent is None or parent==new:value=parent
                elif w.retain(parent,heads):value=parent;changed['protected']+=1
                else:value=new;changed['take_child']+=1
                check(value==prior_decisions[1],'semantic drift')
                changed['checked']+=1
        check(changed['checked']==27513,'complete')
        for batch in reversed(batches):
            w.edit(batch,True)
            w.audit()
        check(not w.absent and w.db.fingerprint()==w.initial,'rollback')
        # A single transaction in a different order must match all batched writes.
        w.edit(ops[::-1])
        check(w.db.fingerprint()==state,'reverse')
        w.edit(ops,True)
        check(not w.absent and w.db.fingerprint()==w.initial,'reverse rollback')
        runs[k]=dict(active=active,batches=len(batches),apply=once,readout=changed,repeats_blocked=True,
                     restored=True,reverse_equal=True,hias=engine.calls-start,seconds=time.monotonic()-t)
    check(w.inspect()==initial,'final equality')
    return dict(boot=initial,results=runs,gpu=False,program=file(__file__),check_rebuilds=w.rebuilds,
            native_calls=engine.calls,stats=w.stats,serial=w.serial,seconds=time.monotonic()-t0)
if __name__=='__main__':
    print(json.dumps(replay(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
