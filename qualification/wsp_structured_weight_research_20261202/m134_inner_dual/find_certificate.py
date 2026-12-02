"""New fixed M134 INNER dual-certificate study, never a second primal solve.

Exact zero/pair/single-row scans precede one fixed nonnegative coordinate ladder.
Only a stored exact Cauchy/Farkas certificate acquires mathematical authority.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def read(pin):
    b=Path(pin['path']).read_bytes()
    need(len(b)==pin['bytes'] and sha(b)==pin['sha256'], 'whole pinned file: '+pin['path'])
    return b


def save(path, x, binary=False):
    b=x if binary else canonical(x)+b'\n'
    with path.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':str(path),'bytes':len(b),'sha256':sha(b)}


def frac(x):
    return F(int(x['numerator_hex'],16),int(x['denominator_hex'],16))


def pack(x):
    return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}


def exact(x):
    need(type(x) in (float,int) and math.isfinite(x),'finite scalar')
    return F.from_float(float(x))


def load_fixed_system(p,work,guard):
    read(p['M_source']);mp=json.loads(read(p['M_protocol']))
    need(mp['source']==p['M_source'] and mp['review_status']=='APPROVED_FIXED_METHOD','executed fixed M source/protocol')
    failure=json.loads(read(p['M_failure']))
    need(failure['work']['solver_calls']==1 and failure['work']['unique_INNER_rows']==3247 and
         failure['work']['witness_floor_equations_verified']==8688 and failure['work']['new_policy_DP_solves']==0,
         'one failed primal proposal after all witnesses; no reinterpretation as primal success')
    with zipfile.ZipFile(io.BytesIO(read(mp['model_archive']))) as z:
        anchor=z.read('ORIGINAL_KEEP.MODEL.json')
    need(sha(anchor)==mp['model_sha256']=='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b','original norm anchor bytes')
    network=json.loads(anchor)['network']
    need(len(network['w2'])==len(network['b2'])==4 and all(len(v)==48 for v in network['w2']),'anchor shape')
    q=[exact(v) for a in range(3) for v in network['w2'][a]+[network['b2'][a]]]
    radius=sum((v*v for v in q),F())/4
    c=json.loads(gzip.decompress(read(p['constraints'])))
    floor=json.loads(gzip.decompress(read(p['floor_proof'])))
    need(c['variable']=='stored_q_minus_original_cce6_q' and frac(c['original_radius_squared'])==radius and 0<radius<1,'same original variable and ball')
    need(frac(c['margin'])==F(1,2**30) and frac(c['solver_guard'])==F(1,2**36),'fixed INNER and separate numeric guard')
    need(floor['scope']=='original16_M134_target_U_else_current0cc' and floor['all_witnesses_exactly_floor_safe'] and floor['all_roots_in_M'] and floor['no_optimal_tie_boundary'],'original pre-solver proof receipt')
    rows=[]
    for r in c['rows']:
        guard()
        a=tuple(frac(v) for v in r['a']);need(len(a)==147,'row length')
        rows.append((a,frac(r['inner'])))
    need(len(rows)==3247 and len(c['memberships'])==3725,'fixed complete M system')
    members=[[] for _ in rows]
    for m in c['memberships']:
        need(type(m['row']) is int and 0<=m['row']<len(rows),'membership row')
        members[m['row']].append(m)
    need(all(members),'all dedup rows witnessed')
    Araw=read(p['A']);braw=read(p['b_solver'])
    need(len(Araw)==len(rows)*147*8 and len(braw)==len(rows)*8,'existing A/b complete shape')
    for i,(a,b) in enumerate(rows):
        if i%64==0:guard()
        values=struct.unpack_from('<147d',Araw,i*147*8)
        need(tuple(exact(v) for v in values)==a,'all original A words match exact coefficients')
        numeric=struct.unpack_from('<d',braw,i*8)[0]
        target=b+F(1,2**36)
        x=float(target)
        if exact(x)<target:x=math.nextafter(x,math.inf)
        need(struct.pack('<d',numeric)==struct.pack('<d',x),'fixed original numerical guard only admitted, never certificate RHS')
    work['fixed_rows_admitted']=len(rows);work['fixed_memberships_admitted']=len(c['memberships'])
    return rows,members,radius,Araw,floor


def certificate(rows,members,lam,radius,work,guard):
    need(len(lam)==len(rows) and all(math.isfinite(v) and v>=0 for v in lam),'complete nonnegative finite multipliers')
    beta,g=F(),[F()]*147
    support=[];scope_counts=Counter();worlds=Counter()
    for i,(raw,(a,b)) in enumerate(zip(lam,rows)):
        if i%64==0:guard()
        if not raw:continue
        l=exact(raw);beta+=l*b
        for j,x in enumerate(a):
            if x:g[j]+=l*x;work['exact_dual_nonzero_terms']+=1
        support.append({'row':i,'lambda':pack(l),'memberships':members[i]})
        where={bool(m['in_mandatory_region']) for m in members[i]}
        scope_counts['mixed' if len(where)==2 else ('M_only' if True in where else 'outside_M_only')]+=1
        for m in members[i]:worlds[m['world']]+=1
    g2=sum((x*x for x in g),F())
    strict=beta>0 and beta*beta>radius*g2
    linear_empty=beta>0 and g2==0
    work['exact_certificates_checked']+=1
    return {'strict_original_ball_exclusion':strict,'fixed_linear_INNER_empty_at_any_radius':linear_empty,
            'beta':pack(beta),'g':list(map(pack,g)),'g_squared':pack(g2),'R0_squared':pack(radius),
            'raw_weak_dual':pack(beta-g2/2),
            'ray_optimized_weak_dual':pack(beta*beta/(2*g2)) if beta>0 and g2 else None,
            'linear_required_norm_squared':pack(beta*beta/g2) if beta>0 and g2 else None,
            'support':support,'support_rows':len(support),'support_membership_world_counts':dict(sorted(worlds.items())),
            'support_row_scope_counts':dict(sorted(scope_counts.items())),
            'scope':'Only the frozen conservative M134 witness INNER system, inside original cce6 R0 for neural safety interpretation. Does not exclude all true floor-safe parameters or root-optimality. Non-exclusion is not feasibility.'}


def run(p,out,work,guard):
    rows,members,radius,Araw,floor=load_fixed_system(p,work,guard)
    m=len(rows);checkpoints=[]
    def check_and_save(name,lam):
        guard()
        lp=save(out/(name+'.LAMBDA.f64le'),struct.pack('<'+'d'*m,*lam),True)
        cert=certificate(rows,members,lam,radius,work,guard)
        cert['lambda_file']=lp;cert['proposal_stage']=name
        cp=save(out/(name+'.CERTIFICATE_PRIVATE.json'),cert)
        item={'stage':name,'certificate':cp,'lambda_file':lp,'strict_original_ball_exclusion':cert['strict_original_ball_exclusion'],
              'linear_empty':cert['fixed_linear_INNER_empty_at_any_radius'],'support_rows':cert['support_rows'],
              'support_row_scope_counts':cert['support_row_scope_counts'],'support_membership_world_counts':cert['support_membership_world_counts']}
        checkpoints.append(item)
        save(out/(name+'.SUMMARY.json'),item)
        print(json.dumps(item),flush=True)
        return cert['strict_original_ball_exclusion']
    for i,(a,b) in enumerate(rows):
        guard();work['exact_zero_rows_scanned']+=1
        if b>0 and not any(a):
            lam=[0.]*m;lam[i]=1.
            need(check_and_save('ZERO_ROW_'+str(i),lam),'zero row certificate must prove')
            return {'status':'EXACT_INNER_ORIGINAL_BALL_EXCLUDED','checkpoints':checkpoints}
    strongest={}
    for i,(a,b) in enumerate(rows):
        guard();work['exact_opposite_rows_scanned']+=1
        opposite=tuple(-x for x in a)
        if opposite in strongest:
            j,other=strongest[opposite]
            if b+other>0:
                lam=[0.]*m;lam[i]=lam[j]=1.
                need(check_and_save('OPPOSITE_PAIR_'+str(j)+'_'+str(i),lam),'opposite pair certificate must prove')
                return {'status':'EXACT_INNER_ORIGINAL_BALL_EXCLUDED','checkpoints':checkpoints}
        if a not in strongest or b>strongest[a][1]:strongest[a]=(i,b)
    for i,(a,b) in enumerate(rows):
        guard();work['exact_single_rows_scanned']+=1
        if b>0 and b*b>radius*sum((v*v for v in a if v),F()):
            lam=[0.]*m;lam[i]=1.
            need(check_and_save('SINGLE_ROW_'+str(i),lam),'single Cauchy certificate must prove')
            return {'status':'EXACT_INNER_ORIGINAL_BALL_EXCLUDED','checkpoints':checkpoints}
    import numpy as np
    need(np.__version__=='2.3.5','fixed proposal numpy')
    A=np.frombuffer(Araw,dtype='<f8').reshape(m,147)
    b=np.asarray([float(rhs) for a,rhs in rows],dtype=np.float64)
    need(np.isfinite(A).all() and np.isfinite(b).all(),'finite proposal matrix')
    save(out/'B_DUAL_NEAREST.f64le',b.astype('<f8').tobytes(),True)
    norms=np.einsum('ij,ij->i',A,A)
    lam=np.zeros(m,dtype=np.float64);x=np.zeros(147,dtype=np.float64)
    work['nonnegative_dual_coordinate_runs']+=1
    for sweep in range(1,257):
        for i in range(m):
            if i%64==0:guard()
            work['dual_coordinate_visits']+=1
            if norms[i]==0:continue
            proposal=max(0.,float(lam[i]+(b[i]-A[i]@x)/norms[i]))
            need(math.isfinite(proposal),'finite coordinate multiplier')
            change=proposal-float(lam[i]);lam[i]=proposal
            if change:
                x+=change*A[i];work['dual_nonzero_coordinate_updates']+=1
        x=A.T@lam;work['canonical_AT_recomputations']+=1
        need(np.isfinite(lam).all() and np.isfinite(x).all(),'finite checkpoint coordinates')
        if sweep in (1,4,16,64,256):
            if check_and_save('HILDRETH_SWEEP_'+str(sweep),[float(v) for v in lam]):
                return {'status':'EXACT_INNER_ORIGINAL_BALL_EXCLUDED','checkpoints':checkpoints}
    return {'status':'NO_EXCLUSION_CERTIFICATE_WITHIN_FIXED_LADDER_NOT_A_FEASIBILITY_RESULT','checkpoints':checkpoints}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
    raw=Path(a.protocol).read_bytes();need(sha(raw)==a.protocol_sha256,'stage protocol pin');p=json.loads(raw)
    need(p['review_status']=='APPROVED_FIXED_METHOD' and read(p['source'])==Path(__file__).read_bytes(),'actual approved fixed source')
    need(str(Path(a.output).absolute())==p['output'],'fixed new method output identity')
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    started,cpu=time.monotonic(),time.process_time()
    def guard():need(time.process_time()-cpu<20 and time.monotonic()-started<30,'fixed dual-study budget exhausted')
    def timeout(signum,frame):raise TimeoutError('fixed dual-study time limit')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(30);resource.setrlimit(resource.RLIMIT_CPU,(19,20))
    work={'fixed_rows_admitted':0,'fixed_memberships_admitted':0,'exact_zero_rows_scanned':0,'exact_opposite_rows_scanned':0,'exact_single_rows_scanned':0,
          'exact_dual_nonzero_terms':0,'exact_certificates_checked':0,'nonnegative_dual_coordinate_runs':0,'dual_coordinate_visits':0,
          'dual_nonzero_coordinate_updates':0,'canonical_AT_recomputations':0,'new_neural_forward':0,'new_RN':0,'new_policy_DP':0,
          'new_primal_solver':0,'neural_backpropagation':0,'neural_training_steps':0,'model_mutations':0,'witness_changes':0}
    save(out/'CLAIM.json',{'protocol_sha256':a.protocol_sha256,'source':p['source'],'new_method_not_primal_retry':True})
    try:
        for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):need(os.environ.get(key)=='1','single-thread proposal')
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        result=run(p,out,work,guard);guard()
        result.update(source=p['source'],protocol_sha256=a.protocol_sha256,work=work,
            mathematical_scope='Only fixed conservative INNER branch; never all root-optimal weights; no candidate or deployment produced')
        save(out/'RESULT.json',result)
    except BaseException as error:
        signal.alarm(0);save(out/'FAILURE.json',{'type':type(error).__name__,'message':str(error),'work':work,'no_automatic_retry':True});raise
    finally:
        signal.alarm(0);save(out/'COMPLETE_COST.json',{'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})


if __name__=='__main__':main()
