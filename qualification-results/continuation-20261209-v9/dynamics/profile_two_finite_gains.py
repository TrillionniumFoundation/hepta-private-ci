"""One predeclared readout gain, actual archived head and 36 original evaluations."""
import ast,hashlib,io,json,os,resource,struct,sys,tarfile,time,traceback
from fractions import Fraction as F
from pathlib import Path
import numpy as np
BASE=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
CJ=BASE/'native_same_cut_conditional_jacobian_v1'; R=CJ/'results'
OUT=BASE/'native_same_cut_actual_fourth_readout_gain_root_v1'
FUN=CJ/'source/original/qualification/hcsn_continuation_20261207/clock_sensitivity/native_kinetics_v1/kinetic_readout.py'
PINS={'result':'cfae7476e026b4b5614e93d9088a901657791116ca73500b5173c7f55bccc844','function':'0e999ca1c132cadc894ed7b7146df207bac594da82d8c8620f429c5c5ceecdc2','circuit':'8bf487d27346cb50022150ee5766cdf3cfed8c3ad9ff43d95e1133b85b1c13a8'}
NAMES=['J','risk_0_0','risk_0_1','risk_1_0','risk_1_1','mesh'];H=2**-10
cost=dict(source_bytes=0,stage_archive_bytes=0,stage_records=0,tars_read=0,npy_read=0,npy_file_bytes=0,npy_raw_bytes=0,stage_npz=0,stage_npz_bytes=0,stage_output_arrays=0,stage_output_raw_bytes=0,matched_center_head_arrays=0,matched_center_array_bytes=0,changed_weight_multiplications=0,analytic_cohort_rows=0,analytic_output_positions=0,dual_vertex_products=0,center_reproductions=0)
def sha(b):return hashlib.sha256(b).hexdigest()
def body(path,pin,size=None):
    raw=path.read_bytes();cost['source_bytes']+=len(raw);assert sha(raw)==pin and (size is None or len(raw)==size),str(path);return raw
def enc(x):return (json.dumps(x,allow_nan=False,indent=2,sort_keys=True)+'\n').encode()
def save(p,b):
    with p.open('xb') as f:assert f.write(b)==len(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
def exact(a,b):return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
def word(v):return struct.pack('<d',float(v)).hex()
def six(a):return np.asarray([a['J'],*np.asarray(a['risk_view_family']).flat,a['mesh']],dtype='<f8')
def archive(path,vals):
    f=io.BytesIO();np.savez_compressed(f,**vals);b=f.getvalue();save(path,b)
    with np.load(io.BytesIO(b),allow_pickle=False) as z:
        assert set(z.files)==set(vals) and all(exact(vals[k],z[k]) for k in vals)
    cost['stage_npz']+=1;cost['stage_npz_bytes']+=len(b);cost['stage_output_arrays']+=len(vals);cost['stage_output_raw_bytes']+=sum(a.nbytes for a in vals.values())
    return {'file':path.name,'sha256':sha(b),'bytes':len(b),'arrays':len(vals)}

from decimal import Decimal as D,localcontext
def dec(v):return D.from_float(float(v))
def qp(constant,l,q,x):return constant+sum(v*y+w*y*y for v,w,y in zip(l,q,x,strict=True))
def guard(x):return max(dec(abs(np.spacing(x))*128),dec(abs(x)*1e-12),dec(1e-18))
def as_json(x):
    if isinstance(x,D):return str(x)
    if isinstance(x,dict):return {k:as_json(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [as_json(v) for v in x]
    return x
def fit(A,rec,c):
    W=A['original_w'];Y=A['original_target'];U=A['original_u'];Q=A['original_q'];P=A['state_only__normalized_prediction'];V=A['state_only__prediction'];E=A['state_only__objective_residual'];M=A['state_only__mesh_delta']
    sc=A['state_only_six'];cc=A['center_six'];K=dec(1/64);box=[];bind=[];JL=[];JQ=[];ML=[];MQ=[]
    discrepancy={};target=dec(cc[-1])-guard(cc[-1])
    # These are the original physical/algebraic quadratics in per-family gain displacement, in original units.
    for f in range(2):
        sl=slice(2*f,2*f+2);pp=P[...,sl];ee=E[...,sl];ww=W[...,sl];mm=M[...,sl]
        m=10*float(np.sum(mm*mm)/256);r=1e-4*float(np.sum(ww*ww))
        JL.append(dec(2*float(np.sum(ee*pp)/512)+2*r+2*m));JQ.append(dec(float(np.sum(pp*pp)/512)+r+m));ML.append(dec(2*m));MQ.append(dec(m))
        lo,hi=-K,K;vr=[]
        for v in range(2):
            idx=1+2*v+f;rr=(V[v,...,sl]-Y[...,sl])/Q[sl];v0=V[v,...,sl]/Q[sl];q=dec(np.mean(v0**2));l=dec(2*np.mean(rr*v0));off=dec(sc[idx])-dec(cc[idx])+guard(cc[idx]);c['scalar_risk_constraints']+=1
            assert q>0
            disc=l*l-4*q*off;vr.append({'view':v,'q':q,'l':l,'offset':off,'discriminant':disc})
            if disc<0:return {'status':'EMPTY_RISK_SUBLEVEL','family':f,'views':vr,'prior_families':bind}
            rad=disc.sqrt();lo=max(lo,(-l-rad)/(2*q));hi=min(hi,(-l+rad)/(2*q))
        bind.append(vr);box.append([lo,hi])
        if lo>hi:return {'status':'DISJOINT_VIEW_INTERVALS','family':f,'box':box,'risk_roots':bind}
    m0=dec(sc[-1]);j0=dec(sc[0])
    def opt(lam):
        c['dual_minimizers']+=1
        return tuple(max(a,min(b,-(u+lam*l)/(2*(q+lam*m)))) for (a,b),u,l,q,m in zip(box,JL,ML,JQ,MQ,strict=True))
    lows=[a for a,b in box];mmin=qp(m0,ML,MQ,lows)
    if mmin>target:return {'status':'MESH_SUBLEVEL_DISJOINT','min_mesh_at_box_lower':mmin,'mesh_cap':target,'box':box,'risk_roots':bind}
    lam=D(0);d=opt(lam)
    if qp(m0,ML,MQ,d)>target:
        lo,hi=D(0),D(1)
        for k in range(160):
            if qp(m0,ML,MQ,opt(hi))<=target:break
            hi*=2;c['dual_expansions']+=1
        else:return {'status':'DUAL_SEARCH_LIMIT','box':box,'mesh_cap':target}
        for _ in range(96):
            mid=(lo+hi)/2
            if qp(m0,ML,MQ,opt(mid))<=target:hi=mid
            else:lo=mid
            c['dual_bisections']+=1
        lam=hi;d=opt(lam)
    mj=qp(j0,JL,JQ,d);mm=qp(m0,ML,MQ,d);assert mm<=target and all(a<=u<=b for (a,b),u in zip(box,d,strict=True))
    return {'status':'PROPOSAL','box':box,'risk_roots':bind,'d':d,'state_J':j0,'center_J':dec(cc[0]),'center_mesh':dec(cc[-1]),'mesh_cap':target,
        'predicted_J':mj,'predicted_mesh':mm,'mesh_lambda':lam,'modeled_lower_bound_with_decimal_arithmetic':mj+lam*(mm-target),
        'min_mesh':mmin,'J_linear':JL,'J_quad':JQ,'mesh_linear':ML,'mesh_quad':MQ}
def main():
    scheme=sys.argv[2];inputpin=sys.argv[3];assert scheme in ('theta','recurrence')
    source=BASE/('native_finite_joint_'+scheme+'_readout_root_v1')
    out=BASE/('native_finite_profile_two_gain_'+scheme+'_root_v1');out.mkdir(mode=0o700)
    save(out/'driver.py',Path(__file__).read_bytes());save(out/'PROTOCOL.md',Path(sys.argv[1]).read_bytes());t=time.perf_counter_ns();cpu=time.process_time_ns();rows=[];cc={'dual_minimizers':0,'dual_bisections':0,'dual_expansions':0,'scalar_risk_constraints':0,'bounded_two_gain_fits':0,'fitted_scalar_count':0};cur={};hc={}
    try:
        prior=json.loads(body(source/'RESULT.json',inputpin));expected=4 if scheme=='theta' else 12
        chosen=[r for r in prior['rows'] if r['actual_evaluations']];assert len(chosen)==expected
        fr=body(FUN,PINS['function']);T=ast.parse(fr,filename=str(FUN));terms=[v for v in T.body if (isinstance(v,ast.FunctionDef) and v.name in ('evaluate','empty_head_cost')) or (isinstance(v,ast.Assign) and any(isinstance(q,ast.Tuple) and [getattr(i,'id','') for i in q.elts]==['RIDGE','MESH'] for q in v.targets))]
        ns={'np':np,'time':time};assert len(terms)==3;exec(compile(ast.Module(body=terms,type_ignores=[]),str(FUN),'exec'),ns);hc=ns['empty_head_cost']()
        for row in chosen:
            cur={'point':row['point'],'axis':row['axis']};z=row['originals'];raw=body(source/z['file'],z['sha256'],z['bytes'])
            with np.load(io.BytesIO(raw),allow_pickle=False) as f:
                A={k:f[k] for k in f.files}
            assert np.array_equal(A['center_six'],row['center_six']) and np.array_equal(A['state_only_six'],row['state_only_six']) and np.array_equal(A['coupled_six'],row['coupled_six']) and exact(six(row['metrics']['state_only']),A['state_only_six'])
            cc['bounded_two_gain_fits']+=1;cc['fitted_scalar_count']+=2
            with localcontext() as ctx:ctx.prec=90;sol=fit(A,row,cc)
            rec={**cur,'solution':as_json(sol),'original_fixed_proposal_passed':row['coupled_mixed_vs_center'],'origin':z}
            if sol['status']=='PROPOSAL':
                d=np.asarray([float(x) for x in sol['d']]);g=np.repeat(1+d,2);wn=A['original_w']*g
                h={'weights':wn,'scale':A['original_s'],'units':A['original_u']};cap={};m=ns['evaluate'](A['paired_actual_feature'],A['original_target'],h,A['original_q'],cap,hc)
                arr=six(m);delta=arr-A['center_six'];cap.update(changed_weights=wn,gains=g,center_six=A['center_six'],state_only=A['state_only_six'],original_first_order=A['coupled_six'],calibrated=arr,delta=delta)
                ar=archive(out/(row['point']+'-'+row['axis']+'.npz'),cap)
                rec.update(actual_metrics=m,actual_gains=g.tolist(),delta_vs_center=delta.tolist(),actual_mixed_pass=bool(delta[0]<0 and max(delta[1:])<=0),actual_strict_pass=bool(max(delta)<0),
                    actual_minus_predicted_J=float(arr[0]-float(sol['predicted_J'])),actual_minus_predicted_mesh=float(arr[-1]-float(sol['predicted_mesh'])),originals=ar)
            else:rec['actual_mixed_pass']=None
            rows.append(rec)
        b=enc({'schema':'hepta.finite-endpoint-fitted-two-family-gains.v1','scheme':scheme,'source_sha256':inputpin,'rows':rows,'fit_cost':cc,'head_cost':hc,'other_cost':cost,
            'uses_TRAIN_targets_for_selection':True,'readout_fitting':True,'original_free_weights_refit':0,'new_task_evaluations':0,'outside_training_claim':False,'adoption':False,'wall_before_write_ns':time.perf_counter_ns()-t,'cpu_before_write_ns':time.process_time_ns()-cpu})
        save(out/'RESULT.json',b);print(json.dumps({'bytes':len(b),'sha256':sha(b),'rows':[[r['point'],r['axis'],r['solution']['status'],r['original_fixed_proposal_passed'],r['actual_mixed_pass'],r.get('delta_vs_center')] for r in rows],'cost':cc,'evaluations':hc['evaluations'],'wall_ns':time.perf_counter_ns()-t,'cpu_ns':time.process_time_ns()-cpu}))
    except BaseException as e:
        failure={'error':repr(e),'traceback':traceback.format_exc(),'current':cur,'rows':rows,'fit_cost':cc,'head':hc,'other':cost,'wall_ns':time.perf_counter_ns()-t,'cpu_ns':time.process_time_ns()-cpu};save(out/'FAILURE.json',enc(failure));print(json.dumps({'where':cur,'error':repr(e),'traceback':failure['traceback']}));raise
if __name__=='__main__':main()
