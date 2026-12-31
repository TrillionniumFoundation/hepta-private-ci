"""Minimal supervision certificates for retroactive verification. Aggregate release only."""
from pathlib import Path
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pair_launch import actor,need,read
from pair_check import decode,ref,TRAIN
def bits(x):
    while x:
        b=x&-x;x-=b;yield b
def minimal(sets):
    # Remove duplicate and supersets. Every set must be hit.
    retained=[]
    for x in sorted(set(sets),key=lambda x:(x.bit_count(),x)):
        if not any(x&y==y for y in retained):retained.append(x)
    return tuple(retained)
def exact(values):
    need(all(values),'zero error set')
    original=set(values)
    forced=0
    for x in original:
        if x&(x-1)==0:forced|=x
    rest=tuple(x for x in original if not x&forced)
    family=minimal(rest)
    stats=Counter()
    @lru_cache(None)
    def solve(rows):
        stats['states']+=1
        if not rows:return 0
        scope=0
        for x in rows:scope|=x
        if len(rows)==1:return rows[0]&-rows[0]
        # Every singleton is necessary.
        take=0
        for x in rows:
            if x&(x-1)==0:take|=x
        if take:return take|solve(tuple(x for x in rows if not x&take))
        # Distinct components are additive.
        todo=set(rows);parts=[]
        while todo:
            cur={todo.pop()};m=next(iter(cur))
            while True:
                add={x for x in todo if x&m}
                if not add:break
                for x in add:m|=x
                cur.update(add);todo-=add
            parts.append(tuple(sorted(cur)))
        if len(parts)>1:
            result=0
            for part in parts:result|=solve(part)
            return result
        # Replace a candidate turn if every obligation it hits is hit by another.
        covers={}
        for i,row in enumerate(rows):
            for bit in bits(row):covers[bit]=covers.get(bit,0)|(1<<i)
        accepted=[];keep=0
        for z,cv in sorted(covers.items(),key=lambda p:(-p[1].bit_count(),p[0])):
            if not any(cv&v==cv for v in accepted):keep|=z;accepted.append(cv)
        if keep!=scope:
            stats['dominated_turns']+=(scope^keep).bit_count()
            return solve(minimal(x&keep for x in rows))
        # Any solution must hit this one row.
        row=min(rows,key=lambda q:(q.bit_count(),q))
        stats['branch_nodes']+=1
        return min((e|solve(tuple(y for y in rows if not y&e))for e in bits(row)),key=lambda x:(x.bit_count(),x))
    answer=forced|solve(family)
    need(all(x&answer for x in values),'uncovered')
    # A pairwise disjoint subfamily is a standalone packing lower bound.
    packing=[];total=0
    for x in sorted(original,key=lambda v:(v.bit_count(),v)):
        if not x&total:packing.append(x);total|=x
    need(len(packing)<=answer.bit_count(),'invalid lower bound')
    return dict(candidates=len(values),distinct_sets=len(original),forced_singletons=forced.bit_count(),
       residual_sets=len(family),minimal=answer.bit_count(),disjoint_lower=len(packing),solver=stats)
def collect(src,guards,inp,g6,key,gen):
    gold=[[ref(v)for v in json.loads(x)]for x in read(key,TRAIN).splitlines()]
    frames=actor(src,guards,inp,g6,gen)
    _,_,ops,links,start=next(frames)
    slots=0
    failed=[0]*len(links);known=0;runner=sha256()
    for i,x in enumerate(frames):
        if x[0]=='done':break
        _,_,_,base,edits=x
        alternate=[]
        for k,p in enumerate(base):
            bit=1<<slots;slots+=1;same=p==gold[i][k];u=edits[k]
            if same:known|=bit
            v=p
            for j in range(0,len(u),2):
                if same:
                    need(u[j+1]!=p,'collision')
                    failed[u[j]]|=bit
                if gen==1 and u[j]==start+6517:v=u[j+1]
            if gen==1:alternate.append(decode(v))
        if gen==1:runner.update((json.dumps(alternate,separators=(',',':'))+'\n').encode())
    need(list(frames)==[]and slots==12276,'population')
    cross=[v for v in failed[start:]if v]
    same=[v for v in failed[:start]if v]if gen==1 else[]
    need(len(cross)==(12372 if gen==1 else 11961)and len(same)==(1417 if gen==1 else 0),'rollout')
    return cross,same,known,runner.hexdigest()if gen==1 else None
def run(*args):
    a,b,r,h=collect(*args,1)
    c,_,s,_=collect(*args,2)
    need((r&s)==r and (s^r).bit_count()==8,'shared')
    return dict(cross_first=exact(a),same_first=exact(b),cross_second=exact(c),cross_joint=exact(a+c),
       all=exact(a+b+c),new_only_second=sum(not(v&r)for v in c),retained_joint=exact(a+b+[v&r for v in c if v&r]),
       runner_up_sha=h)
if __name__=='__main__':
    need(len(sys.argv)==6,'SRC GUARD INPUT G6 TRAIN_KEY')
    print(json.dumps(run(*[Path(s).resolve()for s in sys.argv[1:]]),separators=(',',':'),sort_keys=True))
