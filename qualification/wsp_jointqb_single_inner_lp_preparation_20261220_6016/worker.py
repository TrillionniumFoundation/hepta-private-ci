"""One joint Q147+B49 LP proposal. Never deploys or changes the parent."""
from array import array
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import math
import os
import platform
import resource
import struct
import sys
import time
import traceback

START, CPU = time.monotonic(), time.process_time()
KEY = 'wsp601614-jointqb-inner-colab-20261220-v1'
N, D, V = 2288, 196, 392
TAU, ETA, MU = F(1,20), F(1,4), F(1,1 << 30)
COUNTS = {
 'actual_H':0, 'actual_float_head':0, 'Actor':0, 'represent':0, 'DP':0,
 'backward':0, 'new_world':0, 'new_label':0, 'gradient_optimizer':0,
 'saved_score_argmax_checks':0, 'initial_exact_output_forms':0,
 'tangent_calls_started':0, 'tangent_calls_completed':0,
 'literal_round_selfcheck_calls':0, 'literal_round_checks_completed':0,
 'LP_calls_started':0, 'LP_calls_returned':0, 'finite_solver_endpoints':0,
 'candidate_RN32_started':0, 'candidate_RN32_completed':0,
 'posterior_exact_output_forms':0, 'posterior_comparisons':0,
 'candidate_checkpoint_files':0,
}
WRITTEN, OUTPUTS = 0, []

def need(v, msg):
    if not v:
        raise ValueError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def budget():
    need(time.process_time()-CPU <= 39, 'internal CPU39 mathematical guard')
    need(time.monotonic()-START <= 49, 'internal wall49 mathematical guard')

def json_bytes(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def save_bytes(name, raw, guard=True):
    global WRITTEN
    if guard:
        budget()
    need(len(raw) <= 4194304 and WRITTEN+len(raw) <= 8388608, 'output byte contract')
    with (OUT/name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    WRITTEN += len(raw)
    pin={'name':name,'bytes':len(raw),'sha256':sha(raw)}
    OUTPUTS.append(pin)
    return pin

def save_json(name, obj, guard=True):
    raw=json_bytes(obj)
    if name.endswith('.gz'):
        raw=gzip.compress(raw,compresslevel=6,mtime=0)
    return save_bytes(name,raw,guard)

def read_pin(p):
    name=p['name']
    need(Path(name).name == name and name not in ('.','..'), 'flat input')
    path=INPUT/name
    need(path.is_file() and not path.is_symlink(), 'regular input')
    b=path.read_bytes()
    need(len(b)==p['bytes'] and sha(b)==p['sha256'], 'input identity '+name)
    return b

def f64(raw, count):
    need(len(raw)==count*8, 'F64 extent')
    v=struct.unpack('<'+str(count)+'d',raw)
    need(all(math.isfinite(x) for x in v), 'finite saved doubles')
    return v

def tensors(raw):
    n=struct.unpack('<Q',raw[:8])[0]
    need(8+n<=len(raw),'safetensors header extent')
    head=json.loads(raw[8:8+n])
    shapes={'network.w1':[48,85],'network.b1':[48],
            'network.w2':[4,48],'network.b2':[4]}
    need(set(head)==set(shapes),'actual tensor names')
    net, extents={},{}
    for name, shape in shapes.items():
        item=head[name]
        need(item['dtype']=='F32' and item['shape']==shape,'F32 shape')
        lo,hi=item['data_offsets']
        need(0<=lo<=hi<=len(raw)-8-n and hi-lo==4*math.prod(shape),'tensor extent')
        b=raw[8+n+lo:8+n+hi]
        v=struct.unpack('<'+str(math.prod(shape))+'f',b)
        need(all(math.isfinite(x) for x in v),'finite checkpoint')
        net[name]=tuple(F.from_float(x) for x in v)
        extents[name]=(8+n+lo,8+n+hi)
    return net,extents

def head196(net):
    return [x for c in range(4) for x in
            list(net['network.w2'][c*48:(c+1)*48])+[net['network.b2'][c]]]

def exact_forms(h, theta, counter):
    ans=[]
    for c in range(4):
        ans.append(sum((h[j]*theta[c*49+j] for j in range(49)),F(0)))
        COUNTS[counter]+=1
    return ans

def observed_resources():
    limits={name:list(resource.getrlimit(kind)) for name,kind in
            [('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),
             ('FSIZE',resource.RLIMIT_FSIZE),('NOFILE',resource.RLIMIT_NOFILE)]}
    need(0<limits['CPU'][0]<=45 and 0<limits['CPU'][1]<=46,'external CPU')
    for name,cap in [('AS',1073741824),('FSIZE',4194304),('NOFILE',64)]:
        need(0<limits[name][0]<=cap and 0<limits[name][1]<=cap,'external '+name)
    need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)>=15,'single affinity/nice')
    return {'limits':limits,'affinity':sorted(os.sched_getaffinity(0)),
            'nice':os.getpriority(os.PRIO_PROCESS,0),
            'scope':'process limits, not cgroup or aggregate'}

class SparseRows:
    def __init__(self):
        self.ri=array('i');self.ci=array('i');self.data=array('d')
        self.rhs=array('d');self.rows=0
    def add(self, coefficients, rhs):
        for j,value in coefficients:
            need(0<=j<V,'column extent')
            if value:
                fv=float(value)
                need(math.isfinite(fv),'finite approximate coefficient')
                self.ri.append(self.rows);self.ci.append(j);self.data.append(fv)
        fr=float(rhs)
        need(math.isfinite(fr),'finite approximate RHS')
        self.rhs.append(fr);self.rows+=1
    def lower(self, coefficients, rhs):
        self.add([(j,-v) for j,v in coefficients],-rhs)
    def csr(self,np,sparse):
        need(self.ri.itemsize==4 and self.data.itemsize==8,'native array widths')
        return sparse.coo_matrix((np.frombuffer(self.data,dtype=np.float64),
                (np.frombuffer(self.ri,dtype=np.int32),
                 np.frombuffer(self.ci,dtype=np.int32))),
                shape=(self.rows,V)).tocsr()
    def identity(self):
        return {'rows':self.rows,'nonzeros_before_CSR':len(self.data),
                'row_index_sha256':sha(self.ri.tobytes()),
                'column_index_sha256':sha(self.ci.tobytes()),
                'coefficient_F64_native_sha256':sha(self.data.tobytes()),
                'RHS_F64_native_sha256':sha(self.rhs.tobytes()),
                'byteorder':sys.byteorder,
                'array_i_itemsize':self.ri.itemsize,
                'array_d_itemsize':self.data.itemsize}

BETA=[0,0,0,0,-1,1]

def ell(base,a):
    return base[a-1] if 1<=a<=3 else F(0)

def q_delta_coefficients(h,a,b):
    coeff=[]
    if 1<=a<=3:
        coeff.extend(((a-1)*49+j,h[j]) for j in range(49))
    if 1<=b<=3:
        coeff.extend(((b-1)*49+j,-h[j]) for j in range(49))
    return coeff

def build_system(H,base,intervals,round_errors,theta0,R,masks,labels):
    ub,eq=SparseRows(),SparseRows()
    qres,bres,zero_rows=[],[],[]
    for s,h in enumerate(H):
        budget()
        qr=[sum((abs(h[j])*round_errors[c*49+j] for j in range(49)),F(0))
            for c in range(3)]
        br=sum((abs(h[j])*round_errors[147+j] for j in range(49)),F(0))
        need(br<TAU,'storage reserve must fit frozen tau')
        qres.append(qr);bres.append(br)
        bcoeff=[(147+j,h[j]) for j in range(49)]
        ub.add(bcoeff,TAU-br)
        ub.add([(j,-v) for j,v in bcoeff],TAU-br)
        a=labels[s]
        legal=[b for b in range(6) if masks[s*6+b]]
        exact_zero=(a==0 and 4 in legal and 5 in legal)
        if exact_zero:
            eq.add(bcoeff,-base[s][3])
            zero_rows.append(s)
        interval=intervals[s]
        remainder=interval['eps0']+TAU*interval['eps1']+TAU*TAU/F(10)
        er=[F(0)]+qr+[F(0),F(0)]
        for b in legal:
            if b==a:
                continue
            strict=b<a
            beta=BETA[a]-BETA[b]
            if a in (0,4,5) and b in (0,4,5):
                if exact_zero and b in (4,5):
                    continue
                sign=1 if beta>0 else -1
                ub.lower([(147+j,sign*h[j]) for j in range(49)],
                         (MU if strict else F(0))+br-sign*base[s][3])
            else:
                coeff=q_delta_coefficients(h,a,b)
                constant=ell(base[s],a)-ell(base[s],b)
                if beta:
                    coeff.extend((147+j,beta*interval['g_mid']*h[j]) for j in range(49))
                    constant+=beta*interval['t_mid']
                reserve=er[a]+er[b]+abs(beta)*br/F(2)
                rhs=(MU if strict else F(0))+abs(beta)*remainder+reserve-constant
                ub.lower(coeff,rhs)
    for i in range(D):
        ub.add([(i,F(1)),(D+i,F(-1))],F(0))
        ub.add([(i,F(-1)),(D+i,F(-1))],F(0))
    delta0=[a-b for a,b in zip(theta0,R)]
    E=14*max(round_errors)
    rho=F(4)-E
    need(rho>0,'positive inward radius')
    norm0=sum((d*d for d in delta0),F(0))
    ub.add([(i,2*delta0[i]) for i in range(D)]+[(D+i,ETA) for i in range(D)],
           rho*rho-norm0)
    need(ub.rows+eq.rows<=16409 and len(ub.data)+len(eq.data)<=1346520,
         'frozen sparse size upper bound')
    return ub,eq,{'zero_equality_rows':zero_rows,
                  'round_errors':list(map(str,round_errors)),
                  'Euclidean_storage_error_upper':str(E),
                  'planning_radius':str(rho),'BP4_squared_R_distance':str(norm0),
                  'BP4_inside_original_radius':norm0<=16,
                  'trust_reserve_max':str(max(bres)),
                  'all_comparisons_use_existing_fixed_labels':True}

def serialize_once(raw,extents,theta0,delta):
    from round_f32 import fraction_word
    out=bytearray(raw)
    for i in range(D):
        budget()
        c,j=divmod(i,49)
        start=extents['network.w2'][0]+4*(c*48+j) if j<48 else extents['network.b2'][0]+4*c
        oldword=struct.unpack_from('<I',raw,start)[0]
        exact=theta0[i]+F.from_float(float(delta[i]))
        COUNTS['candidate_RN32_started']+=1
        word=fraction_word(exact,oldword)
        COUNTS['candidate_RN32_completed']+=1
        struct.pack_into('<I',out,start,word)
    out=bytes(out)
    for name in ('network.w1','network.b1'):
        lo,hi=extents[name]
        need(out[lo:hi]==raw[lo:hi],'first layer preserved byte-for-byte')
    net,layout=tensors(out)
    need(layout==extents,'stored checkpoint layout preserved')
    return out,head196(net)

def posterior(H,base,intervals,theta_hat,R,masks,labels):
    norm2=sum(((a-b)**2 for a,b in zip(theta_hat,R)),F(0))
    result={'squared_R_distance':str(norm2),'radius4_exact_pass':norm2<=16,
            'actual_FP_certified':False,'NDU_quality_certified':False,
            'deployment_allowed':False,'rows':[],
            'failed_comparisons':0,'trust_failed_rows':[],
            'minimum_score_lower_bound':None,'minimum_signed_logit_margin':None}
    if norm2>16:
        result['ideal_inner_certified']=False
        result['status']='RADIUS_REJECTED_NO_ELIGIBLE_CHECKPOINT'
        return result
    minscore,minlogit=None,None
    for s,h in enumerate(H):
        budget()
        vals=exact_forms(h,theta_hat,'posterior_exact_output_forms')
        d=vals[3]-base[s][3]
        trust=abs(d)<=TAU
        if not trust:
            result['trust_failed_rows'].append(s)
        a=labels[s]
        iv=intervals[s]
        rem=iv['eps0']+TAU*iv['eps1']+TAU*TAU/F(10)
        row={'row':s,'stored_logit':str(vals[3]),'Belief_shift':str(d),
             'trust_pass':trust,'comparisons':[]}
        for b in range(6):
            if b==a or not masks[s*6+b]:
                continue
            COUNTS['posterior_comparisons']+=1
            strict=b<a
            beta=BETA[a]-BETA[b]
            if a in (0,4,5) and b in (0,4,5):
                margin=(1 if beta>0 else -1)*vals[3]
                kind='exact_ideal_logit_sign'
                minlogit=margin if minlogit is None else min(minlogit,margin)
                passed=margin>0 if strict else margin>=0
            elif beta and not trust:
                margin=None;kind='invalid_Taylor_trust';passed=False
            else:
                margin=ell(vals,a)-ell(vals,b)
                if beta:
                    margin+=beta*(iv['t_mid']+iv['g_mid']*d)-abs(beta)*rem
                kind='rigorous_ideal_score_lower_bound'
                minscore=margin if minscore is None else min(minscore,margin)
                passed=margin>0 if strict else margin>=0
            if not passed:
                result['failed_comparisons']+=1
            row['comparisons'].append({'winner':a,'competitor':b,'strict':strict,
                         'kind':kind,'margin':None if margin is None else str(margin),
                         'pass':bool(passed)})
        result['rows'].append(row)
    result['minimum_score_lower_bound']=None if minscore is None else str(minscore)
    result['minimum_signed_logit_margin']=None if minlogit is None else str(minlogit)
    result['ideal_inner_certified']=(result['failed_comparisons']==0 and not result['trust_failed_rows'])
    result['status']='IDEAL_INNER_CERTIFIED_ONLY' if result['ideal_inner_certified'] else 'UNQUALIFIED_IDEAL_CHECK_FAILURES'
    return result

def load_problem(P):
    data={k:read_pin(v) for k,v in P['inputs'].items()}
    net,layout=tensors(data['BP4'])
    rnet,rext=tensors(data['R'])
    for name in ('network.w1','network.b1'):
        lo,hi=layout[name];rlo,rhi=rext[name]
        need(data['BP4'][lo:hi]==data['R'][rlo:rhi],'same original first-layer words')
    Hflat=f64(data['H_current'],N*48)
    need(all(abs(v)<=1 for v in Hflat),'bounded saved H')
    one=F(1)
    H=[[F.from_float(v) for v in Hflat[s*48:(s+1)*48]]+[one] for s in range(N)]
    masks,labels=data['masks'],data['labels']
    need(len(masks)==N*6 and all(v in (0,1) for v in masks),'frozen masks')
    need(len(labels)==N and all(v<6 for v in labels),'frozen labels')
    ids=json.loads(data['row_identities'])['rows']
    need(len(ids)==N and all(x['domain']==('design161' if i<1387 else 'fresh128') for i,x in enumerate(ids)),'full row order')
    prev=json.loads(data['current_H_result'])
    need(prev['status']=='FINITE_BASELINE_H_MISMATCH_DO_NOT_ADOPT_RUNTIME' and prev['counts']['hidden_rows_completed']==N,'same prior H readback')
    outputs={x['path']:x for x in prev['outputs']}
    need(outputs['ACTUAL_H48.f64le']['sha256']==sha(data['H_current']),'saved H identity')
    Q=f64(data['Q_original'],N*6)
    changed=[]
    for s in range(N):
        legal=[a for a in range(6) if masks[s*6+a]]
        need(legal and labels[s] in legal,'legal existing target')
        a=max(legal,key=lambda a:Q[s*6+a])
        COUNTS['saved_score_argmax_checks']+=1
        if a!=labels[s]:
            changed.append(s)
    need(changed==P['target_rows'] and len(changed)==21,'same predeclared targets')
    return data,layout,head196(net),head196(rnet),H,masks,labels,ids

def main():
    global INPUT,OUT
    need(len(sys.argv)==2,'one exact protocol SHA argument')
    INPUT=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']).resolve()
    OUT=Path.cwd()
    raw=(INPUT/'PROTOCOL_FROZEN.json').read_bytes()
    need(sha(raw)==sys.argv[1],'protocol SHA')
    P=json.loads(raw)
    need(P['scientific_key']==KEY and P['schema']=='hepta.jointqb.single-inner-lp-proposal.v1','fixed protocol key/schema')
    need(P['configuration']=={'tau':'1/20','eta':'1/4','strict_mu':'1/1073741824'},'fixed parameters')
    need(len(P['inputs'])+len(P['sources'])+2==15,'complete15 private inputs')
    specs=list(P['inputs'].values())+list(P['sources'].values())+[P['method']]
    need(all(v['bytes']<=4194304 for v in specs) and len(raw)<=4194304 and sum(v['bytes'] for v in specs)+len(raw)<=8388608,'ordinary input limits')
    need(sys.float_info.radix==2 and sys.float_info.mant_dig==53,'binary64 interpreter')
    resources=observed_resources()
    sys.dont_write_bytecode=True
    save_json('JOINT_EXECUTION_CLAIM.json',{'scientific_key':KEY,'protocol_sha256':sha(raw),
              'resources':resources,'retry':False,'pid':os.getpid(),'python':sys.version,
              'machine':platform.machine(),'platform':platform.platform(),
              'old_numpy_profile_adopted':False,'mode':'one proposal only, no deployment'})
    exit_code=0
    answer={}
    try:
        for p in P['sources'].values():
            read_pin(p)
        read_pin(P['method'])
        sys.path.insert(0,str(INPUT))
        from rigorous_tanh import tangent_interval,encode_interval
        from round_f32 import literal_selfcheck
        for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
            os.environ[name]='1'
        import numpy as np
        import scipy
        from scipy import sparse
        from scipy.optimize import linprog
        data,layout,theta0,R,H,masks,labels,ids=load_problem(P)
        COUNTS['literal_round_selfcheck_calls']+=1
        COUNTS['literal_round_checks_completed']=literal_selfcheck()
        need(COUNTS['literal_round_checks_completed']==15,'fixed literal selfchecks')
        B0_l1=sum(map(abs,theta0[147:]),F(0))
        R_B_l1=sum(map(abs,R[147:]),F(0))
        need(B0_l1<64 and R_B_l1+28<700,'baseline interval and candidate clip domains')
        base,intervals=[],[]
        for s,h in enumerate(H):
            budget()
            row=exact_forms(h,theta0,'initial_exact_output_forms')
            base.append(row)
            COUNTS['tangent_calls_started']+=1
            iv=tangent_interval(row[3])
            COUNTS['tangent_calls_completed']+=1
            intervals.append(iv)
        round_errors=[F(1,1 << 24)*(abs(v)+4)+F(1,1 << 150) for v in R]
        ub,eq,geometry=build_system(H,base,intervals,round_errors,theta0,R,masks,labels)
        need(COUNTS['initial_exact_output_forms']==9152 and COUNTS['tangent_calls_completed']==2288,'full exact planning scope')
        Aub,Aeq=ub.csr(np,sparse),eq.csr(np,sparse)
        options={'time_limit':20.0,'maxiter':20000,'presolve':True,
                 'primal_feasibility_tolerance':1e-9,
                 'dual_feasibility_tolerance':1e-9,
                 'simplex_dual_edge_weight_strategy':'steepest-devex'}
        need(options==P['solver_options'],'frozen solver options')
        save_json('JOINT_BUILD_SPEC.json',{'variables':V,'ub':ub.identity(),'eq':eq.identity(),
              'geometry':geometry,'numpy_version':np.__version__,
              'scipy_version':scipy.__version__,'solver_method':'highs-ds',
              'solver_options':options,'B0_L1':str(B0_l1),
              'candidate_global_ideal_logit_upper':str(R_B_l1+28),
              'input_H_is_saved_current_surrogate':True,'original_LP_replaced':False})
        save_json('JOINT_BASELINE_RATIONAL_TANGENTS.json.gz',
              {'rows':[{'row':s,'identity':ids[s],'base_four_exact_forms':list(map(str,base[s])),
                        'interval':encode_interval(intervals[s])} for s in range(N)]})
        budget()
        need(time.process_time()-CPU<=12,'setup CPU12 allocation; no solver if exhausted')
        objective=np.r_[np.zeros(D),np.ones(D)]
        bounds=[(-.25,.25)]*D+[(0.,.25)]*D
        before_cpu,before_wall=time.process_time(),time.monotonic()
        COUNTS['LP_calls_started']+=1
        solved=linprog(objective,A_ub=Aub,b_ub=np.asarray(ub.rhs),
                      A_eq=Aeq if eq.rows else None,
                      b_eq=np.asarray(eq.rhs) if eq.rows else None,
                      bounds=bounds,method='highs-ds',options=options)
        COUNTS['LP_calls_returned']+=1
        solver_cpu=time.process_time()-before_cpu
        solver_wall=time.monotonic()-before_wall
        nominal_fun=None if solved.fun is None else float(solved.fun)
        if nominal_fun is not None and not math.isfinite(nominal_fun):
            nominal_fun=None
        endpoint=(solved.x is not None and len(solved.x)==V and
                  all(math.isfinite(float(x)) for x in solved.x))
        solver_record={'status':int(solved.status),'message':str(solved.message),
              'success':bool(solved.success),'nit':None if solved.nit is None else int(solved.nit),
              'objective_nominal':nominal_fun,'CPU_seconds':solver_cpu,
              'wall_seconds':solver_wall,'finite_endpoint_returned':bool(endpoint),
              'no_exact_LP_optimality_or_infeasibility_certificate_claimed':True}
        save_json('JOINT_SOLVER_RESULT.json',solver_record,guard=False)
        budget()
        candidate_pin=None
        if endpoint and int(solved.status) in (0,1):
            COUNTS['finite_solver_endpoints']+=1
            x=[float(v) for v in solved.x]
            save_bytes('JOINT_SOLVER_ENDPOINT_F64LE.bin',struct.pack('<392d',*x))
            candidate,theta_hat=serialize_once(data['BP4'],layout,theta0,x[:D])
            checked=posterior(H,base,intervals,theta_hat,R,masks,labels)
            save_json('JOINT_EXACT_POSTERIOR.json.gz',checked)
            if checked['radius4_exact_pass']:
                candidate_pin=save_bytes('PROPOSAL_F32.safetensors',candidate)
                COUNTS['candidate_checkpoint_files']+=1
            answer={'status':checked['status'],'candidate':candidate_pin,
                    'ideal_inner_certified':checked['ideal_inner_certified'],
                    'radius4_exact_pass':checked['radius4_exact_pass'],
                    'failed_comparisons':checked['failed_comparisons'],
                    'trust_failed_rows':checked['trust_failed_rows'],
                    'minimum_score_lower_bound':checked['minimum_score_lower_bound'],
                    'minimum_signed_logit_margin':checked['minimum_signed_logit_margin'],
                    'retained_for_separately_reviewed_actual_validation':candidate_pin is not None}
        else:
            answer={'status':'NO_FINITE_ELIGIBLE_SINGLE_LP_ENDPOINT',
                    'candidate':None,'ideal_inner_certified':False,
                    'scope':'No claim about other tau/eta/labels/joint edits or first-layer repairs.'}
        need(COUNTS['LP_calls_started']==1 and COUNTS['LP_calls_returned']==1,'unique solve')
        need(COUNTS['finite_solver_endpoints']<=1 and COUNTS['candidate_checkpoint_files']<=1,'unique candidate')
        need(COUNTS['posterior_comparisons']<=11440,'posterior comparison cap')
        for p in specs:
            read_pin(p)
        need(sha((INPUT/'PROTOCOL_FROZEN.json').read_bytes())==sha(raw),'protocol unchanged after')
        answer.update({'solver':solver_record,'input_pins_rechecked_after':True,
                       'original_checkpoint_changed':False,'actual_FP_certified':False,
                       'NDU_quality_certified':False,'deployment_allowed':False,
                       'old147_native_KKT_qualification_inherited':False})
    except BaseException as exc:
        exit_code=1
        answer={'status':'JOINT_PREPARATION_OR_SOLVE_FAILURE_NO_RETRY',
                'error':type(exc).__name__+': '+str(exc),'traceback':traceback.format_exc(),
                'candidate_adopted':False,'deployment_allowed':False}
    answer.update({'schema':'hepta.jointqb.single-inner-lp-proposal-result.v1',
                   'scientific_key':KEY,'protocol_sha256':sha(raw),'counts':COUNTS,
                   'CPU_seconds_before_final_result':time.process_time()-CPU,
                   'wall_seconds_before_final_result':time.monotonic()-START,
                   'outputs_before_result':OUTPUTS.copy(),'output_bytes_before_result':WRITTEN,
                   'exit_code':exit_code,'automatic_retry':False})
    save_json('JOINT_RESULT.json',answer,guard=False)
    print(json.dumps({'status':answer['status'],'counts':COUNTS,
                      'outputs':OUTPUTS,'exit_code':exit_code},sort_keys=True))
    return exit_code

if __name__=='__main__':
    sys.exit(main())
