"""Replay fixed E6 guard routes under two explicit settlement clocks. No fitting."""
import sys,os,json,hashlib,itertools
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
D=Path(__file__).resolve().parent
G=D.parent/'e6_static_guard'
N=Path(os.environ.get('NDU_RECUR',D.parent/'ndu_recur'))
if not __debug__:raise ValueError('assertions required')
PINS={
  "bank.json": "c3acd2ccaf9d3d37ab653f61c0771cdc3e07bb5b22f2dacadcf3607239a1639b",
  "choices_plain.json": "55c1ea5f089185514994d81feb3609e73baf2cd2a0264728c972cf2e08e2a8ef",
  "choices_stress.json": "d1c8152f248c3ef52e4c67523943da2e889c8dab89c9e8f13fccd34952ce2c77",
  "route.py": "174f2cd5ed767e79723f2f62fdbc63d67783fc5cee86bc6e45e38637ed5c240c",
  "shared.py": "0023a97391b7826d6875edd696fa70d9a0f3e4d36ef422e994f7371d156b39da",
  "score.py": "ac12ddd534a117f6733c29b9f7e0590bedf20d54c36247d795c2ac885cad1b51",
  "finite.py": "8b2612bc4da76d704e63bc644ab7af2f727259354ac87a8d47917d1329fadcd9",
  "scores.json": "cb6c3d700cd80dfa9df79ff0d89492275a2f50c5fb15bbc494c8a7f2e44aedeb"
}
for filename,pin in PINS.items():
    assert hashlib.sha256((G/filename).read_bytes()).hexdigest()==pin
sys.path[:0]=[str(G),str(N)]
from shared import sample,TEST,load,present,check,tag
from route import Registry,link
from score import both_laws
from finite import measure,UNIT
from recur import Engine,Q
BINARY='247c35875bb1579a08b6dd0133c556ed364dd40fb4467b98f4ee853ff60c381f'
C=round(F(Q,100))
SETTING=((100,2),(99,2),(97,2),(90,2),(50,2),(90,1))

def fee(trace,states):
    path=trace.path
    z=[F(states[path[:k]]['charges']) for k in range(trace.n)]
    assert z[0]==0 and z[-1]==trace.fee and len(z)<=7
    diff=[a-b for a,b in zip(z,[F(0)]+z[:-1],strict=True)]
    assert min(diff)>=0
    return tuple(-C-round(x*Q) for x in diff)

def collect(panel,name,bank,laws):
    plan=load('choices_'+name+'.json')
    assert tag(panel)==plan['public']
    rows=[]
    total=0
    for p,choice in zip(panel,plan['routes']['greedy'],strict=True):
        old=present(p)
        cur=old
        if choice:
            cur=present(p,bank.actors[bank.offsets['greedy'][choice-1]])
            total+=1
        parent=check(p,old)[0]
        child=check(p,cur)[0]
        paired=link(old,cur)
        assert paired and bool(old!=cur)==bool(choice)
        weights=[measure(p,law,old)[0] for _,law in laws]
        world=[]
        for i,(a,b) in enumerate(zip(old,paired,strict=True)):
            x,y=fee(a,parent),fee(b,child)
            assert a.q==b.q and a.q in (0,1) and x[:len(y)]==y
            for k in range(len(y)):
                h=b.path[:k]
                assert F(parent[h]['charges'])==F(child[h]['charges'])
            for sign in (0,1):
                t=Q if sign==a.q else -Q
                world.append((x,y,t,tuple(w[2*i+sign] for w in weights)))
        for w in weights:assert sum(w)==UNIT
        rows.append(world)
    assert total==plan['counts']['greedy_hits']
    return rows,total

def path(x,t,d,h,clock):
    z=x if clock=='compressed' else x+(0,)*(7-len(x))
    return tuple((v,d) for v in z),t,-h*Q,h*Q

def reference(p):
    ev,t,lo,hi=p
    v=[t]
    k=0
    for x,r in reversed(ev):
        c=round(F(v[-1]*r,Q))+x
        v.append(max(lo,min(hi,c)))
        k+=int(v[-1]!=c)
    return v[::-1],k

def native(engine,keys):
    out={}
    count=steps=0
    for key,result in zip(keys,engine.batch(keys),strict=True):
        v,c=reference(key)
        assert result['values']==v and v[0]==result['root'] and c==result['projection_count']
        out[key]=v[0]
        count+=c
        steps+=len(v)-1
    return out,dict(distinct=len(keys),steps=steps,projections=count)

def tail(counts):
    # Mean of the largest 5% of losses, splitting at a mass point.
    n=sum(counts.values())
    remain=n
    total=0
    for utility in sorted(counts):
        use=min(20*counts[utility],remain)
        total-=utility*use
        remain-=use
        if not remain:break
    assert not remain
    return total

def aggregate(rows,j):
    parent,child=Counter(),Counter()
    mass_bad=mass_good=count_bad=count_good=0
    expectations=[]
    for world in rows:
        gain=0
        for a,b,weights,t in world:
            w=weights[j]
            parent[a]+=w
            child[b]+=w
            gain+=w*(b-a)
            if b<a:
                mass_bad+=w
                count_bad+=int(w>0)
            if b>a:
                mass_good+=w
                count_good+=int(w>0)
        expectations.append(gain)
    n=len(rows)*UNIT
    assert sum(parent.values())==sum(child.values())==n
    old=sum(k*v for k,v in parent.items())
    new=sum(k*v for k,v in child.items())
    assert new-old==sum(expectations)
    before,after=tail(parent),tail(child)
    return dict(negative_mass=mass_bad/n,positive_mass=mass_good/n,negative_support=count_bad,
                positive_support=count_good,world_losses=sum(x<0 for x in expectations),
                world_gains=sum(x>0 for x in expectations),min_world=min(expectations)/(UNIT*Q),
                max_world=max(expectations)/(UNIT*Q),mean_before=old/(n*Q),mean_after=new/(n*Q),
                delta=(new-old)/(n*Q),tail_before=before/(n*Q),tail_after=after/(n*Q),
                tail_saved=(before-after)/(n*Q),risk_delta=(4*(new-old)+before-after)/(4*n*Q),
                exact=[str(a) for a in (n*Q,new-old,before-after,mass_bad,mass_good)])

def analyze(engine,rows,laws,existing,pct,h,clock):
    d=round(F(pct*Q,100))
    pairs=[[(path(x,t,d,h,clock),path(y,t,d,h,clock),w,t) for x,y,t,w in row] for row in rows]
    keys=sorted({v for row in pairs for a,b,w,t in row for v in (a,b)})
    table,counts=native(engine,keys)
    seq=[[(table[a],table[b],w,t) for a,b,w,t in row] for row in pairs]
    changes=[(b-a,t) for row in seq for a,b,w,t in row]
    worst=min(changes)[0]
    assert all(t==-Q for z,t in changes if z<0)
    safe=clock=='fixed' or d>=Q-C
    if safe:assert worst>=0
    result={}
    for j,(name,law) in enumerate(laws):
        z=aggregate(seq,j)
        if safe:assert z['tail_saved']>=0 and z['world_losses']==z['negative_support']==0
        if pct==100:
            ref=existing[name]['arms']['greedy']['gain']
            z['unit_error']=z['delta']-(ref['mean']-.01*ref['calls'])
            assert abs(z['unit_error'])<1.e-8 and counts['projections']==0
        result[name]=z
    return dict(discount_word=d,lower=-h,clock=clock,guaranteed=safe,ref=counts,metrics=result,
                negative=sum(z<0 for z,t in changes),positive=sum(z>0 for z,t in changes),
                count=len(changes),min_delta=worst/Q,max_delta=max(changes)[0]/Q)

def main():
    engine=Engine(N,expected_binary=BINARY)
    book=load('bank.json')
    bank=Registry(book)
    laws=both_laws()
    answer={'binary':BINARY,'call_cost':C,'unit':Q,'domains':{}}
    for name,panel in sample(TEST,2048).items():
        rows,total=collect(panel,name,bank,laws)
        ref=load('scores.json')['domains'][name]['scores']
        runs={}
        for pct,h in SETTING:
            for mode in ('fixed','compressed'):
                run=analyze(engine,rows,laws,ref,pct,h,mode)
                runs[f'{mode}_{pct}_{h}']=run
        assert runs['fixed_100_2']['metrics']==runs['compressed_100_2']['metrics']
        answer['domains'][name]=dict(hits=total,worlds=len(rows),runs=runs)
    bank.verify(book)
    raw=(json.dumps(answer,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    if sys.argv[1:]==['--verify']:
        assert raw==(D/'clock_results.json').read_bytes()
    else:
        assert not sys.argv[1:]
        with (D/'clock_results.json').open('xb') as f:f.write(raw)
    print(len(raw),hashlib.sha256(raw).hexdigest())

if __name__=='__main__':main()
