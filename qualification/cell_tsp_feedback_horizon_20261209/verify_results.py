"""Read-only verifier for new graph geometry, scalar decision information and endpoint effects."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import gzip,hashlib,json,math,random,sys,time
from pathlib import Path
def dump(v):return json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()
def dig(v):return hashlib.sha256(dump(v)).hexdigest()
def rng(*key):
    z=int.from_bytes(hashlib.sha256(dump(key)).digest()[:8],'big');m=2**64
    while True:
        z=(z+0x9e3779b97f4a7c15)%m
        q=((z^(z>>30))*0xbf58476d1ce4e5b9)%m
        q=((q^(q>>27))*0x94d049bb133111eb)%m
        yield q^(q>>31)
def generate(salt,i):
    n=(48,96)[(i//4)%2];domain=i%4
    stream=rng('metric-feedback-v1',salt,i)
    def sample(bound):return next(stream)%bound
    ids=list(range(n))
    for p in range(n-1,0,-1):
        q=sample(p+1);ids[p],ids[q]=ids[q],ids[p]
    weights={};cycles=[];bridges=[]
    def put(x,y,w):
        u,v=sorted((ids[x],ids[y]));assert u!=v and (u,v) not in weights
        weights[u,v]=w;return [u,v,w]
    if domain==0:
        cycles.append([put(k,(k+1)%n,8+sample(5)) for k in range(n)])
    else:
        nc=n//8
        for c in range(nc):
            cycles.append([put(8*c+k,8*c+(k+1)%8,8+sample(5 if domain==1 else 28)) for k in range(8)])
        for c in range(1,nc):
            parent=sample(c);u=8*c+sample(8);v=8*parent+sample(8);bridges.append(put(u,v,26+sample(39)))
        if domain>=2:
            for c in range(nc):
                done=0
                while done<2:
                    u=sample(8);v=(u+2+sample(5))%8;a=8*c+u;b=8*c+v
                    if tuple(sorted((ids[a],ids[b]))) not in weights:
                        put(a,b,6+sample(31));done+=1
            done=0
            while done<(nc+1)//2:
                u,v=sample(n),sample(n)
                if u//8!=v//8 and tuple(sorted((ids[u],ids[v]))) not in weights:
                    put(u,v,20+sample(61));done+=1
    return [[a,b,w] for (a,b),w in sorted(weights.items())],cycles,bridges
def measure(t,d):
    v=list(bytes.fromhex(t));assert sorted(v)==list(range(len(d)))
    return sum(d[a][b] for a,b in zip(v,v[1:]+v[:1]))
def mutation(e,q,t):
    a=int(t[0]>2*(e//5));h=1+int(t[1]>2*(e%5))
    v=list(divmod(q,5));opts=[j for j in range(5) if abs(j-v[a])==h];v[a]=(max if t[2] else min)(opts);return 5*v[0]+v[1]
def floyd(n,edges):
    d=[[0 if i==j else 10**12 for j in range(n)] for i in range(n)]
    for a,b,w in edges:d[a][b]=d[b][a]=w
    for k in range(n):
        for row in d:
            v=row[k];other=d[k]
            for j in range(n):
                cost=v+other[j]
                if cost<row[j]:row[j]=cost
    return d
def main(path):
    raw=json.loads(gzip.decompress(Path(path).read_bytes()));assert raw['ok'] and raw['completed_graphs']==48
    salt=raw['salt'];assert hashlib.sha256(bytes.fromhex(salt)).hexdigest()==raw['salt_commit']=='6ba4eae816fe221eff8953f1e21e3325d4dee7a0dfd1aacd743bce57532d5e77'
    info=defaultdict(Counter);arms=defaultdict(list);gap=defaultdict(list)
    rc=Counter();cost=Counter();primary=defaultdict(list);percase=[]
    for i,row in enumerate(raw['rows']):
        f=row['family'];n=row['n'];assert row['i']==i and f==('ring','cactus','chorded','chorded')[i%4] and n==(48,96)[(i//4)%2]
        edges,cycles,bridges=generate(salt,i);assert (edges,cycles,bridges)==(row['edges'],row['cycles'],row['bridges'])
        assert dig(edges)==row['graph_sha'];d=floyd(n,edges);nn=[0]
        while len(nn)<n:
            nn.append(min(set(range(n))-set(nn),key=lambda v:(d[nn[-1]][v],v)))
        assert bytes(nn).hex()==row['initial'];l0=measure(row['initial'],d);assert l0==row['L0']
        opt=None
        if f!='chorded':
            opt=sum(2*r[2] for r in bridges)
            for c in cycles:
                weights=[e[2] for e in c];p=sum(weights);opt+=min(p,2*(p-max(weights)))
            assert opt==row['opt']
            if f=='ring':assert l0==opt
        assert dig(row['live'])==row['sealed_live_sha']
        lc=[]
        for k,v in enumerate(row['live']):
            assert k==v['arm'] and v['cost'][0]==16384 and measure(v['tour'],d)==v['L']<=l0
            assert opt is None or v['L']>=opt
            expected=[('fixed',0,0,256),('reactive',1,3,256),('reactive',1,3,1024),('editor',4,1,256),('editor',4,1,1024),('editor',12,1,256),('editor',12,1,1024)]
            assert (v['mode'],v['param'],v['gate'],v['width'])==expected[k]
            for epoch,old,new,take,a,b in v['events']:assert take==int(b<a)
            lc.append(v['L']);arms[f,k].append(F(v['L'],l0));cost['live']+=v['cost'][0]
            if opt is not None:gap[f,k].append(v['L']-opt)
        h=row['diagnosis'];cost['diag']+=h['prefix_cost'][0];assert h['prefix_cost'][0]==4096
        state=h['prefix'];assert measure(state['cur'],d)==state['current'] and measure(state['best'],d)==state['value']
        assert dig([row['graph_sha'],state,h['tape'],h['codes']])==h['sealed_before_horizons']
        z=rng('metric-protected',i,'dispatch','offer',1);t=[next(z)%10,next(z)%10,next(z)%2]
        assert t==h['tape'] and h['codes']==[13,mutation(4,13,t),mutation(12,13,t)]
        scores=[]
        for branch in h['probes']:
            line=[]
            for j,(hor,paid,st) in enumerate(branch):
                assert hor==(256,1024,4096)[j] and hor==paid[0]
                assert measure(st['cur'],d)==st['current'] and measure(st['best'],d)==st['value']<=state['value']
                assert opt is None or st['value']>=opt
                cost['diag']+=paid[0];line.append(st['value'])
            assert line[0]>=line[1]>=line[2];scores.append(line)
        for p,code in enumerate(h['codes']):
            for q in range(p):
                if h['codes'][q]==code:assert h['probes'][q]==h['probes'][p]
        for j,e in enumerate((4,12),1):
            a,b=scores[0],scores[j]
            for hi,k in enumerate((3,4) if e==4 else (5,6)):
                assert len(row['live'][k]['events'])==3
                assert row['live'][k]['events'][0]==[1,13,h['codes'][j],int(b[hi]<a[hi]),a[hi],b[hi]]
            s=info[f,e]
            s['graphs']+=1;s['tie256']+=a[0]==b[0];s['tie1024']+=a[1]==b[1];s['tie4096']+=a[2]==b[2]
            s['tie256_hides_better4096']+=a[0]==b[0] and b[2]<a[2]
            s['tie256_hides_worse4096']+=a[0]==b[0] and b[2]>a[2]
            s['full_better']+=b[2]<a[2];s['full_worse']+=b[2]>a[2]
            for jh,horizon in enumerate((256,1024)):
                chosen=b[2] if b[jh]<a[jh] else a[2]
                s['excess'+str(horizon)]+=F(chosen-min(a[2],b[2]),l0)
        if f=='chorded':
            for control,k in [('offspring_narrow',3),('ordinary_narrow',1)]:primary[control].append((n,F(lc[4]-lc[k],l0)))
        percase.append([i,f,n,l0,opt,lc,h['codes'],scores])
    assert len(percase)==48 and len(primary['offspring_narrow'])==len(primary['ordinary_narrow'])==24
    assert cost=={'live':5505024,'diag':970752}
    x=random.Random(40961024);boot=defaultdict(list)
    for _ in range(20000):
        # Common sampled graph indices for both comparisons, stratified by graph size.
        strata=[[k for k,(n,v) in enumerate(primary['offspring_narrow']) if n==s] for s in (48,96)]
        idx=[ids[x.randrange(len(ids))] for ids in strata for _ in ids]
        for role,arr in primary.items():boot[role].append(sum(float(arr[k][1]) for k in idx)/24)
    inference={}
    for role,arr in primary.items():
        vals=[v for _,v in arr];q=sorted(boot[role])[math.ceil(.975*len(boot[role]))-1]
        inference[role]=dict(mean=float(sum(vals)/len(vals)),upper=q,pass_quality=q<-.002,
                              wins=sum(a<0 for a in vals),ties=sum(a==0 for a in vals),losses=sum(a>0 for a in vals))
    diagnostics={}
    for (f,e),s in info.items():
        diagnostics[f+'_'+str(e)]={k:float(v/s['graphs']) if k.startswith('excess') else v for k,v in s.items()}
    return dict(cost=cost,primary=inference,diagnostic=diagnostics,
                normalized_lengths={f+'_'+str(k):float(sum(v)/len(v)) for (f,k),v in arms.items()},
                certified_opt_hits={f+'_'+str(k):sum(x==0 for x in v) for (f,k),v in gap.items()},
                archived_data_rows=percase,verified_live_tours=336,verified_diagnostic_prefix_tours=96,
                verified_diagnostic_checkpoint_tours=864,original_solve_calls=0)
if __name__=='__main__':print(json.dumps(main(sys.argv[1]),sort_keys=True,separators=(',',':')))
