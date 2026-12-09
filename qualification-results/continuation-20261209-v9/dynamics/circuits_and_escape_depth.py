"""Enumerate all Farkas circuits and exact weak-escape radii on measured 6 x 3 conditional Jacobians."""
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
import json,hashlib,os,sys,time,struct
BASE=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
SRC=BASE/'native_same_cut_conditional_word_review_verified_v1/MATRICES.json'
PIN='5adbd6c235fbb367c57fc88e647925fd11c9f61a036fbb2c8886caaba802407d'
OUT=BASE/'native_same_cut_circuit_and_escape_depth_root_v1'
ROWS=['J','risk_0_0','risk_0_1','risk_1_0','risk_1_1','mesh']
def dot(x,y):return sum(a*b for a,b in zip(x,y,strict=True))
def enc(x):return (json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def save(p,b):
    with p.open('xb') as s:
        assert s.write(b)==len(b);s.flush();os.fsync(s.fileno())
    assert p.read_bytes()==b
def sol(A,b):
    n=len(b);assert all(len(r)==n for r in A)
    t=[[F(u) for u in r]+[F(v)] for r,v in zip(A,b,strict=True)]
    for j in range(n):
        k=next((i for i in range(j,n) if t[i][j]),None)
        if k is None:return None
        t[k],t[j]=t[j],t[k];q=t[j][j];t[j]=[a/q for a in t[j]]
        for i in range(n):
            if i!=j:
                q=t[i][j];t[i]=[a-q*b for a,b in zip(t[i],t[j],strict=True)]
    return tuple(a[-1] for a in t)
def vertices(G,count):
    n=len(G);m=len(G[0])+1
    E=[[F(1)]*n]+[list(c) for c in zip(*G,strict=True)];rhs=[1]+[0]*(m-1)
    vs=[]
    for k in range(1,min(m,n)+1):
        for supp in combinations(range(n),k):
            count['circuit_supports']+=1
            for eqs in combinations(range(m),k):
                count['circuit_minors']+=1
                y=sol([[E[r][j] for j in supp] for r in eqs],[rhs[r] for r in eqs])
                if y is None:continue
                vector=tuple(y[supp.index(j)] if j in supp else F(0) for j in range(n))
                if min(y)>0 and [dot(r,vector) for r in E]==rhs:vs.append(vector)
                break # every other nonsingular equality minor must give same full-system solution, if it exists
    assert len(vs)==len(set(vs));return vs
def ineq_lps_face(A,j,s,count):
    # x = two remaining coordinates, z upper bound; put everything in Mv<=b
    k,t=[q for q in range(3) if q!=j]
    M=[[r[k],r[t],F(-1)] for r in A];b=[-s*r[j] for r in A]
    M+=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0]];b +=[1]*4
    best=None
    for I in combinations(range(len(M)),3):
        count['face_bases']+=1
        v=sol([M[i] for i in I],[b[i] for i in I])
        if v is None or (best and v[2]>=best[0]):continue
        if all(dot(r,v)<=h for r,h in zip(M,b,strict=True)):
            d=[None]*3;d[j]=F(s);d[k],d[t]=v[:2];best=(v[2],tuple(d))
    assert best is not None;z,d=best
    assert max(dot(r,d) for r in A)==z and max(map(abs,d))==1 and d[j]==s
    # dual lower bound v = max_i -b_i*lambda_i, M.T lambda = (0,0,-1)
    act=[i for i,(r,h) in enumerate(zip(M,b,strict=True)) if dot(r,[d[k],d[t],z])==h]
    for I in combinations(act,3):
        l=sol([[M[i][p] for i in I] for p in range(3)],[0,0,-1])
        if l is None or min(l)<0:continue
        assert -dot(l,[b[i] for i in I])==z
        return {'j':j,'sign':s,'z':str(z),'d':list(map(str,d)),'dual_support':I,'dual_weights':list(map(str,l))}
    raise AssertionError('face optimum lacks dual certificate')
def analyze(G,count):
    n=len(G);V=vertices(G,count)
    # Every normalized exact original row is nonzero. Nonphysical controls test only the proof/compiler.
    L=[sum(map(abs,r)) for r in G];assert all(L)
    A=[[x/l for x in r] for r,l in zip(G,L,strict=True)]
    face=[ineq_lps_face(A,j,s,count) for j,s in product(range(3),[-1,1])]
    radius=min(F(f['z']) for f in face)
    for q in ([1,0,0],[0,1,0],[0,0,1],[2,-3,5]):
        assert all(dot(y,[dot(r,q) for r in G])==0 for y in V)
    # For mixed original J strictly decreasing, every dual with yJ>0 must be cut.
    # Removing a protector is diagnostic only, never adoption. Minimal hitting sets prove exactly which constraints bind.
    j_sp=[{i for i in range(1,n) if y[i]} for y in V if y[0]>0]
    hits=[]
    for size in range(n):
        for sub in combinations(range(1,n),size):
            S=set(sub)
            if all(S & supp for supp in j_sp) and not any(t<=S for t in hits):hits.append(S)
    return {'vertices':[{'support':[ROWS[i] for i in range(n) if y[i]],'weights':list(map(str,y))} for y in V],
        'objective_positive_vertices':len(j_sp),'minimal_protector_deletion_diagnostics':[[ROWS[i] for i in sorted(s)] for s in hits],
        'faces':face,'min_face_value':str(radius),'approx_min_face_value':float(radius),
        'weak_escape_relative_distance':str(max(F(0),radius)),'status':'ROBUST_STRICT_POSITIVE_SPAN' if radius>0 else ('ALL_STRICT_DIRECTION_EXISTS' if radius<0 else 'BOUNDARY')}
def main():
    start=time.perf_counter_ns();cpu=time.process_time_ns();raw=SRC.read_bytes();assert hashlib.sha256(raw).hexdigest()==PIN
    S=json.loads(raw);assert S['row_order']==ROWS and len(S['points'])==12
    OUT.mkdir(mode=0o700);save(OUT/'analysis.py',Path(__file__).read_bytes()) if __file__!='<string>' and Path(__file__).exists() else None
    save(OUT/'INTENT.json',enc({'kind':'exploratory mathematical analysis of existing measurements','input':str(SRC),'sha256':PIN,'estimands':['extreme points of raw nonnegative zero mixtures, sum=1','six L-infinity faces minimax normalized regression','diagnostic minimal relaxations for strict J not an authority to remove protections'],'new_physical_samples':0,'adoption':False}))
    c={'face_bases':0,'circuit_supports':0,'circuit_minors':0};reports=[]
    # hand-solvable independent controls in 1 and 3 dimensions
    assert vertices([[-1],[1]],c)==[(F(1,2),F(1,2))]
    assert set(vertices([[0],[0],[1],[-1]],c))=={(F(1),0,0,0),(0,F(1),0,0),(0,0,F(1,2),F(1,2))}
    controls=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]
    assert analyze(controls,c)['min_face_value']=='1'
    assert analyze([[1,0,0]]*6,c)['min_face_value']=='-1'
    assert analyze([[1,0,0],[-1,0,0]]*3,c)['min_face_value']=='0'
    controls_counts=c.copy();c={k:0 for k in c}
    for p in S['points']:
        G=[[F.from_float(struct.unpack('<d',bytes.fromhex(u))[0]) for u in r] for r in p['six_by_three_fp64_le']]
        assert len(G)==6 and all(len(r)==3 for r in G)
        reports.append({'point':p['point'],'input_words':p['six_by_three_fp64_le'],**analyze(G,c)})
    r={'schema':'hepta.conditional.raw-farkas-circuits-and-weak-escape.v1','input_sha256':PIN,'rows':reports,
        'research_operations':c,'control_operations':controls_counts,'wall_before_output_ns':time.perf_counter_ns()-start,
        'cpu_before_output_ns':time.process_time_ns()-cpu,'new_integrations':0,'scientific_task_samples':0,'adoption':False}
    b=enc(r);save(OUT/'CIRCUITS.json',b)
    print(json.dumps({'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'wall_ns':time.perf_counter_ns()-start,'cpu_ns':time.process_time_ns()-cpu,'operations':c,'rows':[[v['point'],len(v['vertices']),v['approx_min_face_value'],v['minimal_protector_deletion_diagnostics']] for v in reports]},allow_nan=False))
if __name__=='__main__':main()
