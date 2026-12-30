"""Compile positive Horn-style action guards to independent bit planes."""
import csv,hashlib,json,sys
from collections import defaultdict,Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'native'))
from runtime import DOMAINS,source,problem,ground,decode_task,env_step

class Index:
    def __init__(self,pool,start):
        self.width=len(pool)
        self.mask=(1<<self.width)-1
        self.planes=[self.mask]*max(len(r.pre) for r in pool.values())
        groups=defaultdict(dict)
        for j,r in enumerate(pool.values()):
            assert not r.forbid and r.delete.isdisjoint(r.add)
            for i,f in enumerate(sorted(r.pre)):
                groups[f][i]=groups[f].get(i,0)|(1<<j)
        self.links={f:tuple(v.items()) for f,v in groups.items()}
        for f in self.links.keys()-start:
            self.change(f,False)
    def change(self,f,on):
        for i,m in self.links.get(f,()):
            if on:
                self.planes[i]|=m
            else:
                self.planes[i]&=~m
    def active(self):
        x=self.mask
        for p in self.planes:
            x&=p
        return x
    def step(self,add,delete,drop=None):
        for f in delete:
            if f!=drop:
                self.change(f,False)
        for f in add:
            if f!=drop:
                self.change(f,True)
        return self.active()

def plan_layers(rules,initial):
    """Preserve original order on every read/write or write/write conflict."""
    last=defaultdict(int)
    written=defaultdict(int)
    rounds=defaultdict(list)
    for r in rules:
        w=r.add|r.delete
        k=max([0]+[last[f] for f in w]+[written[f] for f in r.pre])+1
        rounds[k].append(r)
        for f in w:
            written[f]=k
        for f in w|r.pre:
            last[f]=max(last[f],k)
    state=initial
    for k in range(1,len(rounds)+1):
        assert rounds[k]
        writes=set()
        reads=set()
        remove=set()
        add=set()
        for r in rounds[k]:
            assert r.pre<=state and not r.pre&writes
            assert not (r.delete|r.add)&(reads|writes)
            reads.update(r.pre)
            writes.update(r.delete|r.add)
            remove.update(r.delete)
            add.update(r.add)
        state=(state-remove)|add
    return state,len(rounds),max(map(len,rounds.values()),default=0)

def prepare(base):
    with (HERE.parent/'native/paths.csv').open() as f:
        saved={(r['domain'],r['file']):r for r in csv.DictReader(f)}
    for d in DOMAINS:
        files,_,m,_=source(base,d)
        for _,p in files[8:]:
            task=problem(p)
            obj,s,g=task
            if len(obj)>32:
                continue
            gold=saved[d,p.name]
            seq=decode_task(m,task)
            assert hashlib.sha256(repr(seq).encode()).hexdigest()==gold['plan_sha256']
            pool=dict(ground(m,obj,s))
            yield d,p.name,pool,s,g,[pool[c] for c in seq],gold

def measure(pool,start,g,rules,gold):
    bits=Index(pool,start)
    damaged=Index(pool,start)
    freq=Counter(f for r in pool.values() for f in r.pre)
    dynamic=set().union(*(r.add|r.delete for r in pool.values()))
    omit=min(dynamic,key=lambda f:(-freq[f],f))
    state=start
    messages=updates=flips=stale=wrong=bits_changed=0
    def scan(state):
        return sum(1<<j for j,r in enumerate(pool.values()) if r.pre<=state)
    active=scan(state)
    assert active==bits.active()==damaged.active()
    for r in rules:
        after=env_step(r,state)
        add,delete=after-state,state-after
        flips+=len(add)+len(delete)
        for f in add|delete:
            messages+=freq[f]
            updates+=len(bits.links.get(f,()))
        expected=scan(after)
        assert bits.step(add,delete)==expected
        bits_changed+=(expected^active).bit_count()
        diff=damaged.step(add,delete,omit)^expected
        wrong+=diff.bit_count()
        stale+=int(bool(diff))
        state,active=after,expected
    end,depth,peak=plan_layers(rules,start)
    assert g<=state==end
    assert hashlib.sha256(repr(sorted(state)).encode()).hexdigest()==gold['state_sha256']
    calls=len(rules)
    return dict(tasks=1,steps=calls,guards=len(pool),edges=sum(freq.values()),
        guard_tests=calls*len(pool),full_slots=calls*sum(freq.values()),
        changed_facts=flips,notifications=messages,plane_changes=updates,
        plane_ands=len(bits.planes)*calls,enabled_deltas=bits_changed,
        ablated_disagree_steps=stale,ablated_wrong_bits=wrong,ablated_cases=int(stale>0),
        layers=depth,peak=peak)

def audit(base):
    out={}
    for d,p,pool,s,g,rules,gold in prepare(base):
        row=measure(pool,s,g,rules,gold)
        for key in (d,'all'):
            a=out.setdefault(key,Counter())
            peak=max(row['peak'],a['peak'])
            a.update(row)
            a['peak']=peak
    assert out['all']['tasks']==127
    return out

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(audit(sys.argv[1]),sort_keys=True,indent=2))
