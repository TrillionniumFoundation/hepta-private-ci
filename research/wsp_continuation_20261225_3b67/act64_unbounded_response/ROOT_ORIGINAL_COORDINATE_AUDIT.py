"""Verify saved Farkas witnesses directly in the original 64 coordinates.

No solver, model, parameter proposal or geometry elimination is executed.
Also derive necessary PRICE-logit-gap drift from the same saved witnesses.
"""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json
import math
import struct
import sys
import time
import zipfile

HERE=Path(__file__).resolve().parent
if hasattr(sys,'set_int_max_str_digits'):sys.set_int_max_str_digits(50000)


def pin(raw):return {'bytes':len(raw),'sha256':sha256(raw).hexdigest()}
def q(rec):return F(int(rec['numerator']),int(rec['denominator']))
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F())
def decode(raw):
    vals=[x[0] for x in struct.iter_unpack('<f',raw)]
    assert all(math.isfinite(v) for v in vals)
    return [F.from_float(v) for v in vals]
def encoded(value):
    if isinstance(value,F):return {'numerator':str(value.numerator),'denominator':str(value.denominator)}
    if isinstance(value,dict):return {k:encoded(v) for k,v in value.items()}
    if isinstance(value,list):return [encoded(v) for v in value]
    return value
def read(path,identity):
    raw=Path(path).read_bytes();assert pin(raw)==identity
    return raw


start,cpu=time.perf_counter(),time.process_time()
p=json.loads((HERE/'ROOT_ORIGINAL_COORDINATE_PROTOCOL.json').read_bytes())
read(__file__,p['source'])
r=json.loads(read(p['result_path'],p['result']))
m=json.loads(read(p['matrix_path'],p['matrix']))
g=json.loads(read(p['geometry_path'],p['geometry']))
raw=read(p['noop_path'],p['noop'])
with zipfile.ZipFile(p['noop_path']) as z:
    manifest=json.loads(z.read('SOURCE_MANIFEST.json'))
    assert len(z.namelist())==len(set(z.namelist()))==len(manifest['files'])+1
    assert set(z.namelist())==set(manifest['files'])|{'SOURCE_MANIFEST.json'}
    for name,identity in manifest['files'].items():assert pin(z.read(name))==identity
    noop=json.loads(z.read('results/RESULT.json'))
    hs=decode(z.read('results/ACT256.private.f32le'))
    logits=decode(z.read('results/BASE_LOGITS.private.f32le'))
    a=decode(z.read('results/CHILD_A.private.f32le'))
    b=decode(z.read('results/CHILD_B.private.f32le'))
assert len(hs)==72*256 and len(logits)==144 and len(a)==64 and b[0]==-b[1] and b[0]!=0
h=[hs[256*i:256*i+64] for i in range(72)]
vold=[(b[0]-b[1])*x for x in a]
price=g['PRICE_primitive_basis']
assert g['ranks']['PRICE32']['independent_rows']==list(range(32))
scales=[]
for original,primitive in zip(h[:32],price):
    j=next(i for i,x in enumerate(original) if x)
    scale=F(primitive[j])/original[j]
    assert scale!=0 and all(F(v)==scale*x for v,x in zip(primitive,original))
    scales.append(scale)
S=q(m['coordinate_scale'])
assert S>0
temperature=q(g['temperature'])
low=q(g['ideal_threshold_interval'][0]);high=q(g['literal_threshold_interval'][1])
assert 0<low<high<10*temperature
audit=[]
for name,out in r['systems'].items():
    assert out['certificate_phase']==1 and out['status']=='proved_mixed_strict_infeasible'
    c=out['selected_certificate'];rows=m['systems'][name]
    indices=c['support'];weights=list(map(q,c['weights']))
    assert len(indices)==len(weights)==5 and all(x>=0 for x in weights) and sum(weights)==1
    assert all(sum((w*q(rows[j]['A'][k]) for j,w in zip(indices,weights)),F())==0 for k in range(4))
    coefficients=[F()]*32;feature_sum=[F()]*64;null_sum=[F()]*64
    rhs=F();source_indices=[];strict_weight=F()
    for index,weight in zip(indices,weights):
        row=rows[index];assert row['kind']=='classification'
        i=row['source_index'];assert 32<=i<72
        target=noop['v2_observations'][i]['target'];assert target in (0,1)
        assert m['targets'][i-32]==target
        sign=1 if target==0 else -1
        threshold=F() if name=='raw' else (high if target==0 else low) if name=='v2_inner' else (low if target==0 else high)
        center=logits[2*i]-logits[2*i+1]+dot(h[i],vold)
        assert center==q(m['ideal_centers'][i-32])
        row_scale=q(row['positive_row_scale']);assert row_scale>0
        expected_b=sign*(threshold-center)/(S*row_scale)
        assert expected_b==q(row['b']) and row['strict']==(target==1)
        assert q(row['s'])==F(int(target==1))/row_scale
        pc=list(map(q,g['projections'][i]['coefficients']))
        assert len(pc)==32
        projection=[sum((v*F(base[k]) for v,base in zip(pc,price)),F()) for k in range(64)]
        residual=[x-y for x,y in zip(h[i],projection)]
        assert all(dot(residual,hp)==0 for hp in h[:32])
        signed_weight=weight*sign/row_scale
        for k in range(64):
            feature_sum[k]+=signed_weight*h[i][k]
            null_sum[k]+=signed_weight*residual[k]
        for k in range(32):coefficients[k]+=signed_weight*pc[k]*scales[k]
        rhs+=weight*expected_b
        if target==1:strict_weight+=weight/row_scale
        source_indices.append(i)
    assert all(v==0 for v in null_sum)
    assert all(feature_sum[k]==sum((x*hp[k] for x,hp in zip(coefficients,h[:32])),F()) for k in range(64))
    assert rhs==q(c['value']) and rhs>0
    rhs_unscaled=S*rhs
    l1=sum(map(abs,coefficients),F());l2sq=dot(coefficients,coefficients)
    assert l1>0 and l2sq>0
    drift=rhs_unscaled/l1
    squared_drift=rhs_unscaled**2/l2sq
    audit.append({'system':name,'source_indices':source_indices,'all_rows_classification':True,
                  'strict_positive_weight':strict_weight>0,'dual_nonnegative_sum_one':True,
                  'stationarity_exact_in_4_coordinates':True,'weighted_null_vector_exact_zero_in_64_coordinates':True,
                  'weighted_original_feature_equals_PRICE_combination':True,'rhs_exact':rhs,
                  'rhs_approx':float(rhs),'PRICE_original_row_coefficients':coefficients,
                  'necessary_PRICE_gap_Linf':drift,'necessary_PRICE_gap_Linf_approx':float(drift),
                  'necessary_PRICE_gap_L2_squared':squared_drift,
                  'necessary_PRICE_gap_L2_approx':math.sqrt(float(squared_drift)),
                  'drift_inequality':'strict_greater' if strict_weight>0 else 'greater_or_equal',
                  'formula':'If all selected classification inequalities hold, lambda dot e >= S*rhs (strict if any positive strict weight), hence ||e||inf >= S*rhs/||lambda||1 and ||e||2^2 >= (S*rhs)^2/||lambda||2^2.'})
result={'schema':'hepta.act4-original-coordinate-audit.v1','passed':True,
        'source':p['source'],'inputs':{k:p[k] for k in ('result','matrix','geometry','noop')},
        'audits':audit,'new_solver_model_geometry_eliminations_parameter_writes':0,
        'scope':p['scope'],'wall_seconds':time.perf_counter()-start,'CPU_seconds':time.process_time()-cpu}
with (HERE/'ROOT_ORIGINAL_COORDINATE_RESULT.private.json').open('x') as f:
    json.dump(encoded(result),f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({'passed':True,'rows':[{k:v for k,v in x.items() if k in ('system','source_indices','rhs_approx','necessary_PRICE_gap_Linf_approx','necessary_PRICE_gap_L2_approx','drift_inequality')} for x in audit],
                  'wall_seconds':result['wall_seconds'],'CPU_seconds':result['CPU_seconds']}))
