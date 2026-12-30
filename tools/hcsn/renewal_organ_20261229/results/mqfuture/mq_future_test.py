"""Small, corpus-free exhaustive tests of closure, coloring and lineage."""
from pathlib import Path
import sys,json,random
from itertools import product
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_branch as b,mq_branch_patch as p
from mq_future import Envelope,Common,preserve_change
from mq_future_opt import reduce,one_child
from mq_future_tree import profile,crossing,prefix

WORDS=tuple(q for j in (2,3,4) for q in product((0,1),repeat=j))

def direct(mapping,s,word):
    x=s;reads={};trace=[x]
    for r in word:
        key=x,r
        x=mapping.get(key)
        reads[key]=x;trace.append(x)
        if x is None:break
    return trace,reads

def pairs():
    domain=list(product((0,1),repeat=2))
    graphs=[dict(zip(domain,vals)) for vals in product((None,0,1),repeat=len(domain))]
    tests=0
    for old,new in product(graphs,repeat=2):
        edits={k:v for k,v in new.items() if old[k]!=v}
        env=Envelope(old,edits,[{}])
        for s in (0,1):
            slots,subjects=env.requirements(0,s,4)
            shadow=preserve_change(old,new,subjects)
            b.check(shadow==slots,'negative evidence')
            answer={**new,**shadow};seen=set();worst=0
            for word in WORDS:
                tr,used=direct(old,s,word)
                b.check(tr==direct(answer,s,word)[0],'restored trace')
                fixes={k for k,v in used.items() if new[k]!=v}
                b.check((tr==direct(new,s,word)[0])==(not fixes),'necessity')
                seen|=fixes;worst=max(worst,len(fixes))
                tests+=1
            b.check(seen==set(shadow),'tight guard')
            b.check((len(seen),worst)==env.path_adaptation(0,s,4,new,{}),'path budget')
    return dict(pairs=len(graphs)**2,origin_pairs=2*len(graphs)**2,sequence_checks=tests)

def partitions(n):
    def go(v,m):
        if len(v)==n:yield v;return
        for c in range(m+1):yield from go(v+(c,),max(m,c+1))
    return tuple(go((),0))

def optimizer(rows,base,options):
    best=None
    for colors in options:
        claims={};valid=True
        for i,row in enumerate(rows):
            for k,v in row.items():
                if claims.setdefault((colors[i],k),v)!=v:valid=False;break
            if not valid:break
        if valid:
            candidate=len(set(colors)),sum(v!=base.get(k) for (color,k),v in claims.items())
            best=min(best,candidate) if best else candidate
    return best

def common():
    rng=random.Random(301);stats=Counter();options=partitions(5)
    keys=list(product(range(3),range(2)));targets=(None,0,1,2)
    for _ in range(300):
        D={k:rng.choice(targets) for k in keys}
        E={k:rng.choice([y for y in targets if y!=D[k]]) for k in keys}
        cases=[{k:v for k,v in E.items() if rng.randrange(5)==0} for j in range(5)]
        env=Envelope(D,E,cases)
        old=[{**{k:v for k,v in D.items() if rng.randrange(4)==0},**e} for e in cases]
        c=b.solve(old)
        if c['upper']>3:continue
        anchor=Common(env,old,c['colors'])
        for s in range(3):
            for h in (2,3,4):
                expanded=[];signatures=set()
                for i,e in enumerate(cases):
                    row=dict(old[i]);traces=[]
                    for w in WORDS:
                        if len(w)>h:continue
                        tr,access=direct({**D,**e},s,w)
                        row.update(access);traces.append(tuple(tr))
                    signatures.add(tuple(traces))
                    expanded.append(row)
                answer=anchor.solve(s,h)
                k,m=optimizer(expanded,E,options)
                b.check(len(signatures)==answer['signatures'] and k==answer['branches'],'sum of colors')
                b.check(answer['entry_floor']<=m<=answer['entries'],'entry bounds')
                ids=[None]*5
                for j,mask in enumerate(answer['assignment']):
                    for i in b.bits(mask):
                        b.check(ids[i] is None,'one branch')
                        ids[i]=j
                b.check(sum(map(len,p.shadows(E,expanded,ids).values()))==answer['entries'],'achievable')
                stats['optimization_checks']+=1;stats['partitions']+=len(options)
                stats['tight']+=answer['entry_floor']==answer['entries']
                if c['upper']==3 and len(c['clique'])==3 and h==4:
                    result=one_child(env,old,c['colors'],expanded)
                    observed=Counter()
                    for i,update in enumerate(expanded):
                        single=list(old);single[i]=update
                        observed[optimizer(single,E,options)[0]]+=1
                    b.check(result.get('three',0)==observed[3] and result.get('four',0)==observed[4],'reassignment')
                    stats['one_child_checks']+=5
    return dict(stats)

def counterexamples():
    old={(0,1):1}
    _,subjects=Envelope(old,{},[{}]).requirements(0,0,4)
    later={**old,(1,2):3}
    b.check(preserve_change(old,later,subjects)=={(1,2):None},'novel mutation')
    b.check(direct(later,0,(1,2))[0]!=direct(old,0,(1,2))[0],'hole')
    x=[1,2,3,6,7]
    mst=profile(0,x)
    low,pairs=crossing(x)
    b.check(low<=mst['entries'] and low<=prefix(x) and pairs>=1,'Steiner gap')
    return dict(unseen_slot_requires_tombstone=True,crossing_bound=low)

if __name__=='__main__':print(json.dumps(dict(finite=pairs(),choices=common(),examples=counterexamples()),sort_keys=True,separators=(',',':')))
