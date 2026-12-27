"""Two exact scalar consequences; no new model, feature dot, or optimizer."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,resource,signal,time
R=Path('/tmp/wsp601614-hcsn-geometry-20261220-v1')
OUT=R/'SAVED_GEOMETRY_CONSEQUENCES.json'
assert not OUT.exists()
resource.setrlimit(resource.RLIMIT_CPU,(3,4));signal.alarm(5)
raw=(R/'actual/RESULT.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='0c16e90f2ea0361d88d3e052beffe192968897d95ed3881750e54793b0a100b2'
g=json.loads(raw)
raw2=Path('/tmp/wsp601614-hcsn-joint-direction-20261220-v1/actual/RESULT.json').read_bytes()
assert hashlib.sha256(raw2).hexdigest()=='01e9356bd73b6b58a256154c31914df1b56c52cc8258b65cb37a1d3748fbec1b'
d=json.loads(raw2);t=time.process_time()
a=g['event_risk_correlation']['Pearson_correlation_squared_exact']
rr=F(int(a['numerator']),int(a['denominator']))
assert 0<rr<1 and g['event_risk_correlation']['covariance_sign']==1
scale=1<<64;rfloor=math.isqrt((rr.numerator*scale*scale)//rr.denominator)
rho=F(rfloor,scale);assert rho*rho<=rr<(rho+F(1,scale))**2
k2=(1+rho)/(1-rho);k=math.isqrt(k2.numerator//k2.denominator)
assert k*k<=k2<(k+1)*(k+1)
# Prior strict r_i*dx_i<0 identifies residual signs without a new dot.
s=[int(x['numerator']) for x in d['direction_prediction_changes_exact']]
assert len(s)==48 and all(x!=0 for x in s) and d['exact_strict_direction_verified']
positive=sum(x<0 for x in s);negative=sum(x>0 for x in s)
assert positive>0 and negative>0
assert g['event_minus_risk_negative_rows']==g['event_minus_risk_zero_rows']==[]
obj={'schema':'hepta.hcsn.saved-conditioning.exact-consequences.v1',
 'source_SHA256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 'input_SHA256':[hashlib.sha256(raw).hexdigest(),hashlib.sha256(raw2).hexdigest()],
 'rho_lower_exact':{'numerator':str(rho.numerator),'denominator':str(rho.denominator)},
 'standardized_two_column_condition_squared_lower_exact':{'numerator':str(k2.numerator),'denominator':str(k2.denominator)},
 'standardized_two_column_condition_integer_lower_bound':k,
 'standardized_exact_Gram_eigenvalues':'1+rho and 1-rho; two centered unit-Euclidean-norm columns',
 'positive_original_residual_rows':positive,'negative_original_residual_rows':negative,
 'event_minus_risk_strictly_positive_all48':True,
 'pure_opposite_event_risk_weight_edit_no_worse_interval':['0','0'],
 'proof':'a_i=event_i-risk_i>0. A nonzero t has the same sign in every prediction change; mixed nonzero residual signs force at least one squared error to increase.',
 'new_feature_dot_products':0,'new_optimization_or_forward_or_candidates':0,
 'new_scalar_square_root_enclosures':2,'analysis_CPU_seconds':time.process_time()-t}
b=(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
with OUT.open('xb') as f:f.write(b)
print(json.dumps({'result':{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},
 'standardized_pair_condition_lower_bound':k,'positive_original_residuals':positive,
 'negative_original_residuals':negative,'analysis_CPU_seconds':obj['analysis_CPU_seconds']}))
