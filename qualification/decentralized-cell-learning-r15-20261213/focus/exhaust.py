"""Factor all tied bindings by the observed sequence of four-byte frames."""
from collections import defaultdict,Counter
from functools import lru_cache
from pathlib import Path
from itertools import combinations,product
import hashlib,json,sys,tempfile
from proof import (D,World,DOMAINS,problem,ground,applicable,env_step,lift,History,select,choose,
                   encode,receive,fit,collect,eligible,certify,fingerprint)
from compose import source
from solver import Rule

class NoDraw:
    def choice(self,items):
        raise AssertionError('only accepted top bindings should be reached')

def positions(pr,s,codes,v,initial):
    # Every tied maximizer can be the original random draw. No other case is needed.
    values=eligible(s,codes) if initial else None
    if values is None:
        focus=set()
        if pr<=s:
            pivots={f[1] for f in s-pr if len(f)==2}
            for f in s:
                if len(f)==3:
                    if f[1] in pivots:focus.add(f[2])
                    if f[2] in pivots:focus.add(f[1])
        values=[(len(lift(s,args)),-len(focus.intersection(args))) for name,args in codes]
    opts=[i for i,(name,args) in enumerate(codes) if name==v]
    best=min(values[i] for i in opts)
    for i in opts:
        if values[i]==best:
            if not initial or eligible(s,codes) is None:
                assert select(pr,s,codes,i,'join',NoDraw())==i
            yield i

def run(base,d,fn,stress=False,recovery=False):
    w=World(base,d)
    _,_,target,_=source(base,d)
    assert fingerprint(target) in json.loads((D/'results.json').read_text())['panel'][d]['models']
    ids={k:i for i,k in enumerate(w.symbols)}
    tasks=[problem(p) for _,p in w.files[:8]]
    pools=[list(ground(w.env,obj,s)) for obj,s,_ in tasks]
    stats=Counter()
    @lru_cache(None)
    def menu(j,s):
        return [(k,s,v) for k,op in pools[j] if applicable(op,s) and (v:=env_step(op,s))!=s]
    @lru_cache(None)
    def frame(j,s):
        return encode([k for k,_,_ in menu(j,s)],ids,s)
    @lru_cache(None)
    def nexts(j,prev,s,a,initial):
        opts=menu(j,s)
        codes=[key for key,_,_ in opts]
        r=[]
        for k in positions(prev,s,codes,a,initial):
            code,_,out=opts[k]
            event=fit(collect([opts[k]]))[a]
            assert event.add==target[a].add and event.delete==target[a].delete
            assert target[a].pre<=event.pre
            r.append((out,event.pre))
        assert r
        return tuple(r)

    # Local state records retain the last two worlds, cumulative count and
    # a union of possible lingering extra preconditions per action.
    @lru_cache(None)
    def extend(j,script):
        if not script:
            s=tasks[j][1]
            return {(s,s):(1,{})}
        b,a=script[-1]
        old=extend(j,script[:-1])
        new={}
        for (p,s),(count,flags) in old.items():
            if frame(j,s)!=b:continue
            for after,pre in nexts(j,p,s,a,len(script)==1):
                extras=pre-target[a].pre
                mark=flags.get(a,extras)&extras
                key=s,after
                n,possible=new.get(key,(0,{}))
                for name,u in dict(flags,**{a:mark}).items():
                    possible[name]=possible.get(name,frozenset())|u
                new[key]=(n+count,possible)
        assert new
        return new
    @lru_cache(None)
    def view(j,script):
        return tuple(sorted({frame(j,s) for p,s in extend(j,script)}))
    @lru_cache(None)
    def report(j,script):
        total=0
        union={}
        for n,values in extend(j,script).values():
            total+=n
            for name,z in values.items():
                union[name]=union.get(name,frozenset())|z
        return total,union
    def visit(group,r,paths,history,cap):
        t=len(history)
        if t>=4 or (stress and t in (2,3)):
            count=1
            final={}
            for j,script in zip(group,paths):
                freq,optional=report(j,script)
                count*=freq
                for k,e in optional.items():
                    final[k]=final.get(k,e)&e
            bad=bool(set(final)!=set(target) or any(final.values()))
            if stress and t<=4:
                stages[t][0]+=1
                stages[t][1]+=int(bad)
            if t==4:
                stats['frame_leaves']+=1
                stats['concrete_paths']+=count
                if bad:
                    stats['bad_frame_leaves']+=1
            if recovery and bad:
                worst[0]=max(worst[0],t)
                if t>=4:
                    stats['unresolved_'+str(t)]+=1
            if t>=4 and (not recovery or not bad or t>=7):
                return
        h=History()
        for row in history:
            for j,symbol in enumerate(row):h.observe(j,symbol)
        for fields in product(*(view(j,path) for j,path in zip(group,paths))):
            stats['menu_nodes']+=1
            rows=receive(bytes(fields),len(w.symbols))
            use,_,_,_=choose(rows,h,[(r+t+j)%4 for j in range(4)],'past',cap,fn)
            updated=cap.copy()
            for j,v in enumerate(use):
                if rows[j][v]:
                    updated[v]=min(updated.get(v,7),rows[j][v])
            q=tuple(path+((b,w.symbols[v]),) for path,b,v in zip(paths,fields,use,strict=True))
            visit(group,r,q,history+[use],updated)
    stats['bad_frame_leaves']=0
    bins=defaultdict(Counter)
    for group in (product(range(8),repeat=4) if stress else combinations(range(8),4)):
        bin0='sorted' if tuple(sorted(set(group)))==group else str(len(set(group)))
        for r in range(4):
            worst=[0]
            stages={t:[0,0] for t in (2,3,4)}
            visit(group,r,((),)*4,[],{})
            stats['roots']+=1
            if recovery:stats['worst_unresolved_'+str(worst[0])]+=1
            if stress:
                bins[bin0]['roots']+=1
                for t,(total,bad) in stages.items():
                    assert total>=1
                    bins[bin0][f'all_good_{t}']+=int(bad==0)
                    bins[bin0][f'all_bad_{t}']+=int(bad==total)
    if stress:
        stats['groups']=bins
    for name,method in [('local_prefixes',extend),('local_states',menu),('transitions',nexts)]:
        stats[name]=method.cache_info().currsize
        method.cache_clear()
    for method in (view,frame,report):method.cache_clear()
    return dict(stats)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    result={}
    with tempfile.TemporaryDirectory() as td:
        fn,_=certify(sys.argv[2],Path(td))
        recover='--recover' in sys.argv
        for d in (('blocks','miconic') if recover else DOMAINS):
            result[d]=run(sys.argv[1],d,fn,recover or '--stress' in sys.argv,recover)
            print(d,result[d],file=sys.stderr,flush=True)
    print(json.dumps(result,sort_keys=True,indent=2))
