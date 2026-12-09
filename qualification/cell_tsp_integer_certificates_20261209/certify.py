"""Exact primal/dual certificate construction on prior archived graphs. Does not import a solver."""
import ctypes as C
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from collections import Counter,defaultdict

HERE=Path(__file__).resolve().parent
DATA=HERE.parent
PLAN=json.loads((HERE/'PLAN.json').read_bytes())
assert hashlib.sha256((DATA/'independent.py').read_bytes()).hexdigest()==PLAN['reader_sha256']
sys.path.insert(0,str(DATA))
from independent import independent_vertices, digest

lib=C.CDLL(str(HERE/'one_tree.so'))
lib.optimize.argtypes=[C.c_int,C.POINTER(C.c_int),C.c_int,C.c_int64,C.POINTER(C.c_int64)]
lib.optimize.restype=None

def length(d,t):return sum(d[t[j]][t[(j+1)%len(t)]] for j in range(len(t)))
def perm(d,t):
    assert sorted(t)==list(range(len(d)))
    return length(d,t)
def two(t,i,j):return t[:i+1]+t[i+1:j+1][::-1]+t[j+1:]
def relocate(t,i,j):
    u=t[i];anchor=t[j];a=[x for x in t if x!=u];at=a.index(anchor)+1
    return a[:at]+[u]+a[at:]
def scan(d,t,full):
    n=len(t);orig=length(d,t);out=[]
    for mode in ('two_opt','one_relocate'):
        tested=improving=0;best=0;choice=None
        for i,u in enumerate(t):
            a=t[i-1];b=t[(i+1)%n]
            for j,v in enumerate(t):
                w=t[(j+1)%n]
                if mode=='two_opt':
                    if j<=i+1 or (i==0 and j==n-1):continue
                    dd=d[u][v]+d[b][w]-d[u][b]-d[v][w]
                    op=two
                else:
                    if v==u or w==u:continue
                    dd=d[a][b]-d[a][u]-d[u][b]+d[v][u]+d[u][w]-d[v][w]
                    op=relocate
                if full:assert perm(d,op(t,i,j))==orig+dd
                tested+=1;improving+=dd<0
                if dd<best:best=dd;choice=(i,j)
        assert tested==(n*(n-3)//2 if mode=='two_opt' else n*(n-2))
        witness=(two if mode=='two_opt' else relocate)(t,*choice) if choice is not None else t
        assert perm(d,witness)==orig+best
        out.append(dict(kind=mode,tested=tested,improving=improving,delta=best,indices=choice,tour=bytes(witness).hex()))
    return out

def kruskal(d,root,p):
    n=len(d);v=[i for i in range(n) if i!=root]
    w=lambda i,j:d[i][j]*1024+p[i]+p[j]
    links=sorted((w(i,j),i,j) for k,i in enumerate(v) for j in v[:k])
    ds=list(range(n))
    def find(i):
        while ds[i]!=i:
            ds[i]=ds[ds[i]];i=ds[i]
        return i
    weight=0;used=0
    for c,i,j in links:
        a,b=find(i),find(j)
        if a!=b:
            ds[a]=b;weight+=c;used+=1
            if used==n-2:break
    assert used==n-2
    return weight+sum(sorted(w(root,i) for i in v)[:2])-2*sum(p)

def cycle(edges,n):
    nei=defaultdict(list)
    for a,b in edges:nei[a].append(b);nei[b].append(a)
    assert len(nei)==n and all(len(v)==2 and len(set(v))==2 for v in nei.values())
    t=[0];prev=-1;now=0
    while True:
        nxt=next(j for j in nei[now] if j!=prev)
        if nxt==0:break
        assert nxt not in t;t.append(nxt);prev,now=now,nxt
    assert len(t)==n
    return t

def root_bound(d,root,upper):
    n=len(d);arr=(C.c_int*(n*n))(*(v for row in d for v in row))
    result=(C.c_int64*(3*n+3))();lib.optimize(n,arr,root,upper,result)
    dual=result[0];pi=list(result[2:2+n])
    assert all(abs(q)<=2**34 for q in pi)
    assert kruskal(d,root,pi)==dual and dual<=1024*upper
    t=None
    if result[2+n]:
        ee=list(result[3+n:3+3*n]);t=cycle(list(zip(ee[::2],ee[1::2])),n)
        assert perm(d,t)*1024==dual
    return dict(root=root,dual_numerator=dual,iterations=result[1],pi=pi,
                hamiltonian_tour=bytes(t).hex() if t else None,search_upper=upper)

def run():
    raw=(DATA/'rog-confirmation-v1/tsp-confirmation.json.gz').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==PLAN['packet_sha256']
    orig=json.loads(gzip.decompress(raw));salt=orig['salt_hex']
    assert hashlib.sha256(bytes.fromhex(salt)).hexdigest()==orig['commitment']
    wall=time.monotonic();cpu=time.process_time();cases=[]
    for row in orig['rows']:
        i=row['i'];pts=independent_vertices(salt,i);n=len(pts)
        assert digest(pts)==row['coordinates_sha']
        def dist(a,b):
            sq=(a[0]-b[0])**2+(a[1]-b[1])**2
            r=math.isqrt(sq);return r+int(4*sq>=(2*r+1)**2)
        d=[[dist(a,b) for b in pts] for a in pts]
        archived={}
        for role,v in row['outputs'].items():
            t=list(bytes.fromhex(v['tour']));archived[role]=perm(d,t);assert archived[role]==v['L']
        role=min(archived,key=lambda k:(archived[k],k));u=archived[role]
        base=list(bytes.fromhex(row['outputs']['rec_all']['tour']));L=length(d,base)
        neighbors=scan(d,base,i%6==0)
        feasible=min([u]+[L+r['delta'] for r in neighbors])
        roots=(0,max(range(1,n),key=lambda j:(d[0][j],-j)))
        cert=[]
        for root in roots:
            c=root_bound(d,root,feasible);cert.append(c)
            if c['hamiltonian_tour']:feasible=min(feasible,c['dual_numerator']//1024)
        lb=max(-(-c['dual_numerator']//1024) for c in cert)
        assert lb<=feasible<=u<=L
        cases.append(dict(i=i,n=n,family=row['family'],lineage=row['lineage'],digest=row['coordinates_sha'],
                          finite=L,L0=row['L0'],archived_feasible=u,archived_role=role,
                          best_feasible=feasible,integer_lower=lb,gap_lower=L-feasible,gap_upper=L-lb,
                          one_move=neighbors,certificates=cert))
    assert len(cases)==96
    def stats(rows):
        avg=lambda fn:sum(fn(r) for r in rows)/len(rows)
        return dict(n=len(rows),finite_proven_nonoptimal=sum(r['gap_lower']>0 for r in rows),
            finite_proven_optimal=sum(r['finite']==r['integer_lower'] for r in rows),
            global_optimum_certified=sum(r['best_feasible']==r['integer_lower'] for r in rows),
            archived_better=sum(r['archived_feasible']<r['finite'] for r in rows),
            two_opt_strict=sum(r['one_move'][0]['improving']>0 for r in rows),
            relocate_strict=sum(r['one_move'][1]['improving']>0 for r in rows),
            locally_optimal_both=sum(all(v['improving']==0 for v in r['one_move']) for r in rows),
            local_both_and_known_nonoptimal=sum(all(v['improving']==0 for v in r['one_move']) and r['gap_lower']>0 for r in rows),
            mean_lower_gap_over_L0=avg(lambda r:r['gap_lower']/r['L0']),
            mean_upper_gap_over_L0=avg(lambda r:r['gap_upper']/r['L0']))
    return dict(schema='tsp-structural-certificates-v1',cases=cases,panel=stats(cases),
        changed_24=stats([r for r in cases if r['lineage']==1]),
        by_family={f:stats([r for r in cases if r['family']==f]) for f in ('uniform','two','multi','jitter')},
        priced_one_trees=sum(c['iterations'] for r in cases for c in r['certificates']),
        independent_kruskal_evaluations=192,
        operator_evaluations=sum(v['tested'] for r in cases for v in r['one_move']),
        full_neighbor_permutation_reconstructions=sum(v['tested'] for r in cases if r['i']%6==0 for v in r['one_move']),
        original_learners=0,new_training=0,new_protected_tasks=0,archive_only=True,
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall)

if __name__=='__main__':
    out=run();raw=json.dumps(out,sort_keys=True,separators=(',',':')).encode()
    (HERE/'CERTIFICATES.json.gz').write_bytes(gzip.compress(raw,mtime=0))
    summary={k:v for k,v in out.items() if k!='cases'}
    (HERE/'SUMMARY.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
    print(json.dumps(summary,sort_keys=True),flush=True)
