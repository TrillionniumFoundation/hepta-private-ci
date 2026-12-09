"""Verify shared-family-gain risk obstructions over the two archived training materials."""
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import time
import traceback
import numpy as np

ROOT=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
PARENT=ROOT/'native_two_train_parent_transfer_diagnostic_v1'
ORIGINAL=ROOT/'native_finite_risk_separator_exact_root_v1/driver.py'
OUT=Path(__file__).resolve().parent
T,CPU=time.perf_counter_ns(),time.process_time_ns()
rows=[]
proofs={}
def pinned(p,d):
    b=p.read_bytes()
    if hashlib.sha256(b).hexdigest()!=d:
        raise ValueError(str(p))
    return b
def put(name,data):
    b=(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    with (OUT/name).open('xb') as f:
        if f.write(b)!=len(b):raise OSError('short write')
        f.flush();os.fsync(f.fileno())
    if (OUT/name).read_bytes()!=b:raise OSError('readback')
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def dec(x):return Decimal(x.numerator)/Decimal(x.denominator)
def sign(x):return (x>0)-(x<0)
def bounds(coeff):
    a,b,c=coeff
    disc=b*b-4*a*c
    if disc<0:return None
    with localcontext() as ctx:
        ctx.prec=80
        mid=-dec(b)/(2*dec(a));rad=dec(disc).sqrt()/(2*dec(a))
        return [mid-rad,mid+rad]

def describe(case,proofs):
    lo,hi=Decimal(-1)/64,Decimal(1)/64
    roots={}
    expanded={}
    for key in case:
        p=proofs[key];a,b,c=map(Fraction,p['coefficients_exact'])
        margin=Fraction(p['rounding_bound_exact'])
        # Expanding each cap by its own worst FP envelope gives a necessary risk box.
        coeff=(a,b,c-margin)
        roots[key]=bounds(coeff)
        expanded[key]=coeff
        if roots[key] is None:
            return {'status':'ONE_POLYNOMIAL_STRICT_ABOVE_ROUNDING_BOUND','witness':key,'discriminant':str(b*b-4*a*(c-margin))}
        lo=max(lo,roots[key][0]);hi=min(hi,roots[key][1])
    intervals={k:[str(v[0]),str(v[1])] for k,v in roots.items()}
    if lo<=hi:
        return {'status':'NONEMPTY_NECESSARY_RISK_INTERVAL','lower':str(lo),'upper':str(hi),'root_estimates':intervals}
    cut=Fraction((lo+hi)/2)
    positive=[]
    for key,(a,b,c) in expanded.items():
        value=a*cut*cut+b*cut+c;der=2*a*cut+b
        if value>0:positive.append({'row':key,'gap_after_FP_bound':str(value),'slope':str(der),'sign':sign(der)})
    signs={x['sign'] for x in positive}
    ok=signs=={-1,1} or (cut>=Fraction(1,64) and -1 in signs) or (cut<=Fraction(-1,64) and 1 in signs) or 0 in signs
    return {'status':'CERTIFIED_EMPTY_COMMON_FAMILY_RISK_INTERVAL' if ok else 'UNRESOLVED','separator':str(cut),
            'positive_exact_at_separator':positive,'root_estimates':intervals,'estimated_lower':str(lo),'estimated_upper':str(hi)}
def main():
    parent=pinned(PARENT/'driver.py','26c33b4ea9f478d6c22a51244f149b326d9fc928b5646181ab491ccce01d7b7f')
    source=ast.parse(parent);halt=next(i for i,x in enumerate(source.body) if isinstance(x,ast.Try))
    binding={'__name__':'bound_parent','__file__':str(PARENT/'driver.py')}
    exec(compile(ast.Module(body=source.body[:halt],type_ignores=[]),str(PARENT/'driver.py'),'exec'),binding)
    exact=pinned(ORIGINAL,'89b3abe636c4fabe7251927cb218e509c0eb2d077beb9fc9c11a7ec9984ae159')
    check={'__name__':'bound_original','__file__':str(ORIGINAL)}
    exec(compile(exact,str(ORIGINAL),'exec'),check)
    parent_result=json.loads(pinned(PARENT/'RESULT.json','7a75813ea9dd4c616829f3327dbb72517ee9193ee0d6cdc042173dd40766a5e7'))
    own=binding['bundles']()
    count=0
    for model in (860201,860203):
        for donor in (930823,930827):
            for scope in ('context_local','fixed_donor'):
                pair=[r for r in parent_result['rows'] if r['model']==model and r['donor']==donor and r['scope']==scope]
                if len(pair)!=2:raise ValueError('paired TRAIN contexts')
                keys=[[],[]]
                for r in pair:
                    m=r['recipient'];theta=r['theta']
                    h=m if scope=='context_local' else donor
                    _,ha=own[h,model];_,ra=own[m,model]
                    x={'paired_actual_feature':ra['features'][theta],'original_target':ra['original_target'],
                       'center_six':np.asarray(r['six']['baseline']),**{k:ha[k] for k in ('original_w','original_s','original_u','original_q')}}
                    for f in (0,1):
                        stem=f'{model}:{m}:{h}:{theta:.8g}:{f}:'
                        if stem+'0' not in proofs:
                            c=check['certificate'](x,f,Fraction(0));count+=1
                            for p in c['view_proofs']:proofs[stem+str(p['view'])]=p
                        keys[f].extend(stem+str(v) for v in (0,1))
                fam=[describe(k,proofs) for k in keys]
                rows.append({'model':model,'donor':donor,'theta':pair[0]['theta'],'scope':scope,'families':fam,
                             'risk_proven_impossible':any(s['status'] in ('CERTIFIED_EMPTY_COMMON_FAMILY_RISK_INTERVAL','ONE_POLYNOMIAL_STRICT_ABOVE_ROUNDING_BOUND') for s in fam)})
    result=put('RESULT.json',{'schema':'hepta.cross_train_shared_gain_exact_risk_outer_bounds.v1','groups':rows,'exact_original_proofs':proofs,
               'source_reads':binding['reads'],'endpoint_bindings':binding['records'],'unique_family_polynomial_pairs':count,
               'arithmetic_scope':'Exact rational after original FP64 feature normalization. Each recorded original risk cap is expanded by its verified binary64 upper roundoff envelope for abs(family_gain_displacement)<=1/64. Root estimates only propose separators. Positive expanded polynomials and slope signs are recomputed exactly.',
               'domain':'Fixed ordinary-linear TRAIN endpoints, two shared gains. Every six-row success needs every material/view family risk to pass. Nonempty interval is only a necessary condition. Strict J and mesh have not been solved on its interior.',
               'new_evaluations':0,'new_trajectories':0,'fits':0,'new_teacher_labels':0,'blinded_six_read':0,
               'cpu_before_result_ns':time.process_time_ns()-CPU,'wall_before_result_ns':time.perf_counter_ns()-T,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    print(json.dumps({'result':result,'closed':sum(r['risk_proven_impossible'] for r in rows),'rows':len(rows),'cpu_ns':time.process_time_ns()-CPU,'wall_ns':time.perf_counter_ns()-T}))
if __name__=='__main__':
    try:main()
    except BaseException as e:
        put('FAILURE.json',{'error':repr(e),'traceback':traceback.format_exc(),'partial_rows':rows,'partial_proofs':proofs})
        raise
