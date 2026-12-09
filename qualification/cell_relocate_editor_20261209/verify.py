"""Original outputs and independently reconstructed geometry, selection and paired effects."""
from collections import Counter,defaultdict
from decimal import Decimal,ROUND_HALF_UP
from fractions import Fraction as F
import gzip,hashlib,json,math,random,sys
from pathlib import Path
from source_8268_reader import independent_vertices,mutation
from source_8274_reader import generate,floyd

ROOT=Path(__file__).resolve().parent
def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(v):return hashlib.sha256(enc(v)).hexdigest()
def unpack(n):return json.loads(gzip.decompress((ROOT/n).read_bytes()))
def raw_rng(*parts):
    x=int.from_bytes(hashlib.sha256(enc(parts)).digest()[:8],'big')
    while True:
        x=(x+0x9e3779b97f4a7c15)%(2**64);z=x
        z=((z^(z>>30))*0xbf58476d1ce4e5b9)%(2**64);z=((z^(z>>27))*0x94d049bb133111eb)%(2**64)
        yield z^(z>>31)
def draws(*a):
    z=raw_rng(*a);return [next(z)%10,next(z)%10,next(z)%2]
def geom(salt,i):
    j=4*(i//4)+(0,1,3,2)[i%4];n=(48,96)[i//4%2]
    if i%4<3:
        g=independent_vertices(salt,j)
        def w(a,b):return int(Decimal(sum((x-y)**2 for x,y in zip(a,b))).sqrt().to_integral_value(rounding=ROUND_HALF_UP))
        d=[[w(a,b) for b in g] for a in g]
    else:g,_,_=generate(salt,j);d=floyd(n,g)
    t=[0];unseen=set(range(1,n))
    while unseen:
        k=min(unseen,key=lambda c:(d[t[-1]][c],c));unseen.remove(k);t.append(k)
    return d,sha(g),t
def getlen(d,t):
    assert sorted(t)==list(range(len(d)))
    return sum(d[a][b] for a,b in zip(t,t[1:]+t[:1]))
def checkdev():
    s=unpack('development.json.gz');assert s['ok'];f=s['frozen'];assert sha(f)==s['frozen_sha'] and sha(s['generations'])==f['events_sha']
    led=s['ledger'];idx=0;obj=s['graphs'];assert len(obj)==32 and len(led)==1488
    for i,n,fam,identity,l0,_ in obj:
        d,dig,t=geom(f['dev_salt'],i);assert n==len(d) and identity==dig and l0==getlen(d,t)
    def rank(tag,ids,q,kind,parm):
        nonlocal idx
        ar=[]
        for i in ids:
            row=led[idx];idx+=1
            assert row[:5]==[tag,i,q,kind,parm] and row[6][1]==122880+3*obj[i][1]
            assert row[6][9]==3 and row[5]<=obj[i][4]
            ar.append(F(row[5],obj[i][4]))
        return sum(ar)/len(ar)
    first=range(8);values=[]
    for k,q,p in s['primer']:values.append(rank('ordinary-primer',first,q,k,p))
    assert len(values)==42 and list(map(str,values))==s['primer_scores']
    select=lambda ids:min(ids,key=lambda i:(values[i],i))
    q=select(range(25));assert f['q']==q
    ordinary=f['champions'];assert ordinary['ordinary']==s['primer'][select(range(42))]
    assert ordinary['greedy']==s['primer'][select(range(10,15))]
    for k in ('pure2','pureR','vnd'):assert ordinary[k]==s['primer'][select([i for i,x in enumerate(s['primer']) if x[0]==k])]
    tips=defaultdict(lambda:12);takeovers=Counter();changed_births=Counter()
    for r in s['generations']:
        li,g,role=r['lineage'],r['generation'],r['role'];parent=r['parent'];p=r['proposer']
        assert parent==tips[li,role] and r['tapes']==[draws('reloc-v1','gen',li,g,j) for j in range(2)]
        if role=='ordinary_search':
            z=raw_rng('reloc-v1','uniform',li,g);pool=[v for v in range(25) if v!=parent]
            opts=[parent]+[pool.pop(next(z)%len(pool)) for _ in range(2)];assert p is None
        else:
            assert p==(parent if role in ('self','ignored_fitness') else 12)
            opts=[parent]+[mutation(p,parent,x) for x in r['tapes']]
        assert r['opts']==opts
        scores=[rank('generation',range(8+8*g,16+8*g),q,'edit',v) for v in opts]
        assert list(map(str,scores))==r['scores']
        j=next(raw_rng('reloc-v1','ignore-fitness',li,g))%3 if role=='ignored_fitness' else min(range(3),key=lambda j:(scores[j],j))
        assert j==r['selection'] and opts[j]==r['born']
        changed_births[role]+=opts[j]!=parent
        if p is not None and p!=12:
            takeovers[role]+=1
        tips[li,role]=opts[j]
    assert idx==len(led) and all(v==f['tips'][li][role] for (li,role),v in tips.items())
    assert s['distance_queries']==sum(r[6][1] for r in led)==183166848
    return dict(frozen=f,frozen_sha=s['frozen_sha'],cost=s['distance_queries'],takeovers=takeovers,changed_births=changed_births,n=idx)
def confirm(dev):
    source=unpack('confirmation.json.gz');assert source['ok'] and source['frozen']==dev['frozen'] and len(source['rows'])==64
    salt=source['salt'];plan=json.loads((ROOT/'PLAN.json').read_bytes())
    assert hashlib.sha256(bytes.fromhex(salt)).hexdigest()==plan['salt_commit']==source['commitment']
    roles=['self','ancestor','ordinary_search','ignored_fitness','compiled','shadow','ordinary','pure2','pureR','greedy','vnd']
    assert roles==source['roles'];store=defaultdict(list);ops=defaultdict(Counter);by_family=defaultdict(list);same=0
    comp=[('ordinary','pure2'),('self','ordinary'),('self','ancestor'),('self','ordinary_search'),('self','ignored_fitness')]
    counts=Counter();role_q={};row_summary=[]
    for i,row in enumerate(source['rows']):
        li=(i//8)%4;n=(48,96)[i//4%2];fa=('uniform','two','jitter','chorded')[i%4]
        assert [i,li,n,fa]==[row[k] for k in ('i','lineage','n','family')]
        d,gh,t=geom(salt,i);l0=getlen(d,t);assert gh==row['gsha'] and l0==row['L0'] and bytes(t).hex()==row['initial']
        assert row['order']==roles[i%len(roles):]+roles[:i%len(roles)];out=row['outputs'];assert set(out)==set(roles)
        f=dev['frozen'];q=f['q'];tips=f['tips'][li]
        for role in roles:
            v=out[role];w=v['work'];assert getlen(d,list(bytes.fromhex(v['tour'])))==v['L']<=l0
            assert getlen(d,list(bytes.fromhex(v['cur'])))==v['current']
            assert w[1]==122880+3*n==4*w[2]+6*w[3]+n*w[9] and w[9]==3
            assert 0<=w[4]<=w[2] and 0<=w[5]<=w[3] and w[6]<=w[4]+w[5]+w[9]
            if role in tips:kind,base,par='edit',q,tips[role]
            elif role in ('compiled','shadow'):kind,base,par=role,q,tips['self']
            else:kind,base,par=f['champions'][role]
            if kind in ('edit','compiled','shadow','ordinary'):
                assert len(v['events'])==3
                for e,z in enumerate(v['events'],1):
                    epoch,x,new,raw,old_best,new_best,take=z
                    assert e==epoch and x==base and raw==draws('reloc-v1','protected',i,'offer',e)
                    if kind!='ordinary':assert new==mutation(par,x,raw)
                    else:
                        last_gain=(v['trace'][0][2]<l0 if e==1 else v['trace'][e-1][2]<v['trace'][e-2][2])
                        a,b=divmod(x,5)
                        expected=5*((max(0,a-1) if last_gain else min(4,a+1)))+b if par==0 else 5*(4-a)+(min(4,b+1) if not last_gain else max(0,b-1))
                        assert new==expected
                    assert take==int(kind!='shadow' and new_best<old_best)
                    base=new if take else x;assert v['trace'][epoch][0]==base
                    counts[role+'_adopted']+=take;counts[role+'_offered']+=1
            else:assert not v['events']
            ops[role].update({j:x for j,x in enumerate(w)})
            by_family[fa,role].append(F(v['L'],l0))
        a,b=out['self'],out['compiled'];assert {k:v for k,v in a.items() if k!='wall_ns'}=={k:v for k,v in b.items() if k!='wall_ns'};same+=1
        for x,y in comp:store[x,y].append((fa,n,F(out[x]['L']-out[y]['L'],l0)))
        row_summary.append([i,li,fa,n,l0,[out[k]['L'] for k in roles]])
    rng=random.Random(7619420);sample=defaultdict(list)
    ix=[[j for j,(a,b,_) in enumerate(store[comp[0]]) if (a,b)==(f,n)] for f in ('uniform','two','jitter','chorded') for n in (48,96)]
    assert all(len(v)==8 for v in ix)
    arrays={k:[float(v) for _,_,v in a] for k,a in store.items()}
    for _ in range(20000):
        jj=[choices[rng.randrange(8)] for choices in ix for _ in range(8)]
        for k,v in arrays.items():sample[k].append(sum(v[j] for j in jj)/64)
    inference={}
    for k,v in store.items():
        vals=[x for _,_,x in v];b=sorted(sample[k])[19799]
        inference['_vs_'.join(k)]=dict(mean=float(sum(vals)/64),upper99=b,pass_gate=b<-.002,
                                       wins=sum(x<0 for x in vals),ties=sum(x==0 for x in vals),losses=sum(x>0 for x in vals))
    assert sum(s[1] for s in ops.values())==86659584
    return dict(inference=inference,by_family_normalized={f+'_'+k:float(sum(a)/len(a)) for (f,k),a in by_family.items()},
                all_work={k:[v[j] for j in range(12)] for k,v in ops.items()},events=counts,rows=row_summary,compiled_equal=same)
if __name__=='__main__':
    d=checkdev()
    if len(sys.argv)>1 and sys.argv[1]=='dev':print(json.dumps(d,sort_keys=True))
    else:print(json.dumps(dict(development=d,confirmation=confirm(d)),sort_keys=True))
