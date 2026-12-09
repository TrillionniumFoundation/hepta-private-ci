"""Independent verification, regenerating the integer graph without the search module."""
from collections import Counter,defaultdict
from decimal import Decimal,ROUND_HALF_UP
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import sys

def canonical(o):return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(o):return hashlib.sha256(canonical(o)).hexdigest()
def unpack(path):return json.loads(gzip.decompress(Path(path).read_bytes()))
def independent_vertices(salt,i):
    n=(48,96)[(i//4)%2];domain=i%4
    x=int.from_bytes(hashlib.sha256(canonical(['tsp-v1',salt,'confirmation',i])).digest()[:8],'big')
    mod=2**64
    def rand(bound):
        nonlocal x
        x=(x+0x9e3779b97f4a7c15)%mod
        y=((x^(x>>30))*0xbf58476d1ce4e5b9)%mod
        y=((y^(y>>27))*0x94d049bb133111eb)%mod
        return (y^(y>>31))%bound
    centers=[(1500+rand(7000),1500+rand(7000)) for _ in range(5)]
    out=[]
    while len(out)<n:
        if domain==0:a,b=rand(10000),rand(10000)
        elif domain==3:
            d=math.ceil(math.sqrt(n));row,col=divmod(len(out),d)
            a,b=1000*row+rand(301),1000*col+rand(301)
        else:
            k=rand(2 if domain==1 else 5)
            ax,by=([(2200,2500),(7400,7100)] if domain==1 else centers)[k]
            rad=700 if domain==1 else [150,350,650,950,1200][k]
            a,b=ax+rand(2*rad+1)-rad,by+rand(2*rad+1)-rad
        if (a,b) not in out:out.append((a,b))
    return out
def dp_len(edges,t):return sum(edges[a][b] for a,b in zip(t,t[1:]+t[:1]))
def mutation(e,tar,t):
    a=int(t[0]>2*(e//5));d=1+int(t[1]>2*(e%5))
    src=list(divmod(tar,5));opts=[i for i in range(5) if abs(src[a]-i)==d]
    src[a]=max(opts) if t[2] else min(opts)
    return 5*src[0]+src[1]
def dev_check(dev):
    assert dev['ok'] and digest(dev['frozen'])==dev['frozen_sha']
    f=dev['frozen']; ledger=dev['ledger']
    assert len(ledger)==888 and sum(a[6][0] for a in ledger)==888*16384
    lens=[g['L0'] for g in dev['graphs']]
    pos=0
    def rank(indices,q,mode,param,gate):
        nonlocal pos
        scores=[]
        for i in indices:
            r=ledger[pos];pos+=1
            assert (i,q,mode,param,gate)==tuple(r[:5])
            scores.append(F(r[5],lens[i]))
        return sum(scores)/len(scores)
    select=lambda rows:min(range(len(rows)),key=lambda i:(rows[i],i))
    q=select([rank(range(12),j,'fixed',0,0) for j in range(25)]);assert q==f['q']
    gate=select([rank(range(12),q,'editor',12,j) for j in range(4)]);assert gate==f['gate']
    ordinary=[('fixed',0,0)]+[('reactive',p,g) for p in range(4) for g in [1,2,3]]
    o=select([rank(range(12),q,*cfg) for cfg in ordinary]);assert ordinary[o]==tuple(f['ordinary'])
    tips=defaultdict(lambda:12);takeovers=0
    for li,gen,role,parent,proposer,tape,opts,vals,idx,born in dev['lineage']:
        assert tips[li,role]==parent
        if role!='ordinary_search':
            assert proposer==(12 if role=='ancestor' else parent)
            assert opts==([parent] if gen else [])+[mutation(proposer,parent,t) for t in tape]
            takeovers+=role=='recursive' and proposer!=12
        else:assert len(set(opts))==len(opts) and (bool(gen) or parent not in opts)
        scores=[rank(range(12+4*gen,16+4*gen),q,'editor',e,1) for e in opts]
        assert list(map(str,scores))==vals and select(scores)==idx and opts[idx]==born
        tips[li,role]=born
    assert pos==888 and takeovers>=4 and all(v==f['final'][l][r] for (l,r),v in tips.items())
    return dict(real_nonseed_recursive_proposer_events=takeovers,initial_q=q,common_gate=gate,ordinary=ordinary[o],
                frozen_sha=dev['frozen_sha'],development_trials=pos,development_candidate_attempts=pos*16384)
def check(dev,c):
    info=dev_check(dev);salt=c['salt_hex'];parents=dev['frozen']
    assert c['frozen_sha']==dev['frozen_sha'] and hashlib.sha256(bytes.fromhex(salt)).hexdigest()==c['commitment']=='474453231bc05221d7dc23b4a245fa2b0dd9cd49691f63518cee49f9dd23d6dc'
    gains=defaultdict(list);lens=defaultdict(list);status=defaultdict(Counter);times=defaultdict(list)
    costs=Counter();graphkeys=set();counts=Counter();lineage_matrix=Counter()
    onechecked=0;candidate_events=Counter()
    for i,row in enumerate(c['rows']):
        assert row['i']==i and row['lineage']==(i//8+(i//4)%2+i%4)%4
        pts=independent_vertices(salt,i);n=len(pts);assert row['coordinates_sha']==digest(pts)
        graphkeys.add(row['coordinates_sha']);lineage_matrix[i%4,n,row['lineage']]+=1
        D=[[int(Decimal((a-u)**2+(b-v)**2).sqrt().quantize(Decimal(1),rounding=ROUND_HALF_UP)) for u,v in pts] for a,b in pts]
        nn=[0]
        while len(nn)<n:
            nn.append(min(set(range(n))-set(nn),key=lambda j:(D[nn[-1]][j],j)))
        assert list(bytes.fromhex(row['initial']))==nn
        L0=dp_len(D,nn);assert L0==row['L0']
        for role,v in row['outputs'].items():
            t=list(bytes.fromhex(v['tour']));assert sorted(t)==list(range(n)) and dp_len(D,t)==v['L']<=L0
            onechecked+=1;lens[role].append(F(v['L'],L0))
            if 'cost' in v:
                assert v['cost'][0]==16384;costs[role]+=v['cost'][0]
                for d,old,new,take,s1,s2 in v['events']:
                    assert take==int(s2<s1)
                    if role in ('rec_all','ancestry_all','ordinary_search_all','seed_all','rec_gate','ancestry_gate'):
                        role2={'rec_all':'recursive','rec_gate':'recursive','ancestry_gate':'ancestor','ancestry_all':'ancestor','ordinary_search_all':'ordinary_search'}
                        ed=12 if role=='seed_all' else parents['final'][row['lineage']][role2[role]]
                        # Source SHA256 + standard SplitMix stream. Recompute the raw tape independently.
                        h=int.from_bytes(hashlib.sha256(canonical(['confirmation',i,'dispatch','offer',d])).digest()[:8],'big')
                        vals=[]
                        for mod in (10,10,2):
                            h=(h+0x9e3779b97f4a7c15)%(1<<64);z=h
                            z=((z^(z>>30))*0xbf58476d1ce4e5b9)%(1<<64);z=((z^(z>>27))*0x94d049bb133111eb)%(1<<64)
                            vals.append((z^(z>>31))%mod)
                        assert mutation(ed,old,vals)==new
                    candidate_events[role]+=take
                status[role]['before_deadline' if v['deadline_ok'] else 'late_fallback']+=1
                times[role].append(v['elapsed_ns']+row['setup_ns'])
            else:
                status[role][v['status']]+=1
                if 'owner_receipts' in v:
                    previous=L0
                    for sent,arrived,verified,offered in v['owner_receipts']:
                        assert 0<=sent<=arrived<=verified<=v['available_budget_ns'] and offered<previous
                        previous=offered
                    assert previous==v['L']
                    for sent,arrived,verified,offered in v['late_receipts']:
                        assert sent<=arrived<=verified and verified>v['available_budget_ns']
                if 'elapsed_ns' in v:times[role].append(v['elapsed_ns'])
        for baseline in ('ancestry_all','ordinary'):
            gains[baseline].append(float(lens['rec_all'][-1]-lens[baseline][-1]))
    assert len(graphkeys)==96 and set(lineage_matrix.values())=={3} and len(lineage_matrix)==32
    rng=random.Random(22822026);boot=defaultdict(list)
    for _ in range(20000):
        inds=[d+4*rng.randrange(24) for d in range(4) for k in range(24)]
        for b,x in gains.items():boot[b].append(sum(x[i] for i in inds)/96)
    primary={}
    for b,x in gains.items():
        vals=sorted(boot[b]);upper=vals[math.ceil(.975*len(vals))-1]
        primary[b]=dict(mean=sum(x)/96,upper_one_sided_bonferroni=upper,required_below=-.002,
                        pass_quality=upper<-.002,paired_wins=sum(a<0 for a in x),paired_ties=sum(a==0 for a in x),
                        family_means=[sum(x[d::4])/24 for d in range(4)])
    expected_roles={'fixed','ordinary','seed_all','ancestry_all','rec_all','ordinary_search_all','ancestry_gate','rec_gate','or_gls','any_rec','any_ordinary'}
    assert set(lens)==expected_roles and onechecked==96*len(expected_roles)
    return dict(development=info,confirmation_graphs=len(graphkeys),verified_tours=onechecked,all_lineage_family_size_cells=32,primary=primary,
                eligible_primary=all(status[b]=={'before_deadline':96} for b in ('rec_all','ancestry_all','ordinary')),
                mean_normalized_length={k:float(sum(x)/len(x)) for k,x in lens.items()},
                exact_integer_lengths_checked=True,finite_accepted_offers=dict(candidate_events),
                primary_both_quality=all(v['pass_quality'] for v in primary.values()),status={k:dict(v) for k,v in status.items()},
                mean_wall_including_common_setup_ms={k:sum(x)/len(x)/1e6 for k,x in times.items() if x},
                finite_candidate_attempts=costs,protected_solve_reruns=0)
if __name__=='__main__':
    data=unpack(sys.argv[1]);out=dev_check(data) if len(sys.argv)==2 else check(data,unpack(sys.argv[2]))
    print(json.dumps(out,sort_keys=True,indent=2))
