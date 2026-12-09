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
    import io,tarfile,ast
    t=time.perf_counter_ns();cpu=time.process_time_ns()
    root=BASE/'native_fd_three_axis_geometry_review_root_v1';root.mkdir(mode=0o700);save(root/'analysis.py',Path(__file__).read_bytes())
    def read(path,pin):
        raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==pin;return raw
    truth=json.loads(read(SRC,PIN))
    orig=json.loads(read(BASE/'native_same_cut_circuit_and_escape_depth_root_v1/CIRCUITS.json','8bf487d27346cb50022150ee5766cdf3cfed8c3ad9ff43d95e1133b85b1c13a8'))
    old=BASE/'native_theta_full64_fd_two_scale_v1';idx=json.loads(read(old/'ARCHIVE-INDEX.json','ab20a4609c29e84078440a4824371e796548da6eb69cafae62a50a818f44c085'))['members']
    rroot=BASE/'native_recurrence_epoch_full64_fd_v1';rwords=json.loads(read(rroot/'HEAD-ORIGINAL-WORDS.json','5d2a186042b553628172540e692ac45cfc12441e7a8c4279d84f28930de941bb'));assert rwords['all_288_sampled_six_fd_words_verified'] and rwords['raw_words']==720
    R=rwords['words'];rows=[];ops={'face_bases':0,'circuit_supports':0,'circuit_minors':0};nfiles=nbytes=0
    val=lambda x:F.from_float(struct.unpack('<d',bytes.fromhex(x))[0])
    acquire=lambda m:[[val(x) for x in v] for v in m]
    for i,(a,p) in enumerate(zip(truth['points'],orig['rows'],strict=True)):
        point=a['point'];assert point==p['point'];G=acquire(a['six_by_three_fp64_le'])
        key=f'results/{14+12*i:03d}-{point}-two-scale/RECORD.json';r0=json.loads(read(old/key,idx[key]['sha256']));ann=r0['archive'];ar='results/'+ann['path'];assert ann['sha256']==idx[ar]['sha256'];tarraw=read(old/ar,idx[ar]['sha256']);nbytes+=len(tarraw)
        wanted=['fixed_head__six__'+x for x in ('analytic','central_h','central_half')];des={v['name']:v for v in r0['captures']};theta={}
        with tarfile.open(fileobj=io.BytesIO(tarraw),mode='r:gz') as f:
            for n in wanted:
                d=des[n];m=f.getmember(d['member']);b=f.extractfile(m).read();assert m.isfile() and len(b)==d['bytes'] and hashlib.sha256(b).hexdigest()==d['sha256'] and b[:8]==b'\x93NUMPY\x01\x00'
                z=10+int.from_bytes(b[8:10],'little');hdr=ast.literal_eval(b[10:z].decode('ascii').strip());ab=b[z:];assert hdr['descr']=='<f8' and tuple(hdr['shape'])==(6,) and len(ab)==48 and hashlib.sha256(ab).hexdigest()==d['raw_sha256']
                theta[n.split('__')[-1]]=[ab[q:q+8].hex() for q in range(0,48,8)];nfiles+=1
        for k,ax in enumerate(('self','cross')):
            assert R[f'results/p{i:02d}-fd-head-{ax}/head_six__analytic']==[r[k] for r in a['six_by_three_fp64_le']]
        assert theta['analytic']==[r[2] for r in a['six_by_three_fp64_le']]
        for scale in ('h','half'):
            words=list(map(list,zip(R[f'results/p{i:02d}-fd-head-self/head_six__central_actual_'+scale],R[f'results/p{i:02d}-fd-head-cross/head_six__central_actual_'+scale],theta['central_'+scale],strict=True)))
            H=acquire(words);q=analyze(H,ops);err=[sum(abs(x-y) for x,y in zip(g,h,strict=True))/sum(map(abs,g)) for g,h in zip(G,H,strict=True)]
            threshold=abs(F(p['min_face_value']));c0={tuple(v['support']) for v in p['vertices']};c1={tuple(v['support']) for v in q['vertices']}
            rows.append({'point':point,'scale':scale,'real_FD_words_le':words,'full_fd_face_classification':q['status'],'analytic_classification':p['status'],'circuits_same_supports':c0==c1,'actual_FD_circuits':q['vertices'],'actual_FD_min_face_value':q['min_face_value'],'actual_FD_min_face_value_approx':q['approx_min_face_value'],'rowwise_l1_relative_difference':list(map(str,err)),'max_rowwise_l1_relative_difference':float(max(err)),'original_sign_depth':float(threshold),'empirical_fraction_of_sign_depth':float(max(err)/threshold),'observed_fd_inside_proved_sign_preserving_ball':max(err)<threshold})
    out={'schema':'hepta.observed-three-axis-FD-geometry.v1','rows':rows,'old_theta_npys':nfiles,'old_theta_comparison_archives_read_bytes':nbytes,'new_model_steps':0,'new_scientific_tasks':0,'operations':ops,'scope':'two meshes per physical point; derivative and FD agree only at recorded scales, not a uniform bound. One previously observed HCSN branch change remains.','adoption':False,'wall_before_output_ns':time.perf_counter_ns()-t,'cpu_before_output_ns':time.process_time_ns()-cpu}
    b=enc(out);save(root/'FD-GEOMETRY.json',b);print(json.dumps({'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'same_decisions':sum(r['full_fd_face_classification']==r['analytic_classification'] for r in rows),'same_circuit_supports':sum(r['circuits_same_supports'] for r in rows),'preserving_ball':sum(r['observed_fd_inside_proved_sign_preserving_ball'] for r in rows),'max_ratio':max(r['empirical_fraction_of_sign_depth'] for r in rows),'max_relative_gradient_difference':max(r['max_rowwise_l1_relative_difference'] for r in rows),'old_files':nfiles,'bytes_scanned':nbytes,'wall':time.perf_counter_ns()-t,'cpu':time.process_time_ns()-cpu}))
if __name__=='__main__':main()
