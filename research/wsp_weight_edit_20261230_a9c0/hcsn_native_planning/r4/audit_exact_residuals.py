"""Independent post-execution residual audit, using integers and dyadic inputs.

No dense_reference import, native call, matrix solve, fit or model forward.
"""
from fractions import Fraction as F
import hashlib,io,json,math,struct,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
N,R,Q=161,10,1<<28
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ratio_record(value):return {'numerator':str(value.numerator),'denominator':str(value.denominator),'float':float(value)}
def integers(values):
    ratios=[float(v).as_integer_ratio() for v in values];den=max(v[1] for v in ratios)
    return [n*(den//d) for n,d in ratios],den
def rounded_ratio(numerator,denominator):
    q,r=divmod(numerator,denominator)
    return q+int(2*r>denominator or (2*r==denominator and q%2))
start,cpu=time.monotonic(),time.process_time()
p=json.loads((ROOT/'PROTOCOL.private.json').read_bytes());ready=json.loads((ROOT/'NATIVE_READY.private.json').read_bytes())
receipt=json.loads((ROOT/'native_run_r4/RESULT.private.json').read_bytes())
assert receipt['status']=='NATIVE_SAME_OBJECTIVE_SOLVE_FULL_ARTIFACT_AND_HISTORICAL_REPLAY_COMPLETED'
paths={'A_q':ROOT/'reference_r4/A_quantized.private.bin','B_q':ROOT/'reference_r4/B_quantized.private.bin',
       'owner5':ROOT/'native_run_r4/owner5.after.private.bin','theta':ROOT/'native_run_r4/native_theta.private.f64le'}
raw={k:v.read_bytes() for k,v in paths.items()}
aq=list(struct.unpack('<'+str(N*N)+'q',raw['A_q']));bq=list(struct.unpack('<'+str(N*R)+'q',raw['B_q']))
output=raw['owner5'][32:-32];z=[]
for value in struct.unpack('<'+str(N*R)+'d',output):
    qv=F.from_float(value)*Q;assert qv.denominator==1;z.append(qv.numerator)
rounded_max=exact_num_max=0
for i in range(N):
    for c in range(R):
        products=[aq[i*N+j]*z[j*R+c] for j in range(N)]
        rounded_residual=sum(rounded_ratio(v,Q) for v in products)-bq[i*R+c]
        exact_residual_numerator=sum(products)-bq[i*R+c]*Q
        assert abs(rounded_residual)<=512
        rounded_max=max(rounded_max,abs(rounded_residual));exact_num_max=max(exact_num_max,abs(exact_residual_numerator))
quantized_residual=F(exact_num_max,Q*Q);quantized_bound=F(2*rounded_max+N,2*Q)
assert quantized_residual<=quantized_bound
record=p['inputs']['selected_normal_system'];normal=Path(record['path']).read_bytes();assert sha(normal)==record['sha256']
with np.load(io.BytesIO(normal),allow_pickle=False) as archive:a,b=archive['A'].copy(),archive['B'].copy()
theta=np.frombuffer(raw['theta'],dtype='<f8').reshape(N,R)
ai,ad=integers(a.ravel());bi,bd=integers(b.ravel());ti,td=integers(theta.ravel());den=max(ad*td,bd)
fa,fb=den//(ad*td),den//bd;max_element=max_row=0
for i in range(N):
    row=[]
    for c in range(R):row.append(sum(ai[i*N+j]*ti[j*R+c] for j in range(N))*fa-bi[i*R+c]*fb)
    max_element=max(max_element,max(map(abs,row)));max_row=max(max_row,sum(map(abs,row)))
a_norm=F(max(sum(abs(ai[i*N+j]) for j in range(N)) for i in range(N)),ad)
t_norm=F(max(sum(abs(ti[i*R+c]) for c in range(R)) for i in range(N)),td)
b_norm=F(max(sum(abs(bi[i*R+c]) for c in range(R)) for i in range(N)),bd)
scaled=F(max_row,den)/(a_norm*t_norm+b_norm);assert scaled<=F(1,1000000)
result={'schema':'hepta.wsp.native-r4.independent-exact-residual-audit.v1','status':'PASS',
 'source_sha256':sha(Path(__file__).read_bytes()),'source_inputs_sha256':{k:sha(v) for k,v in raw.items()},
 'normal_system_sha256':sha(normal),'quantized_residual_rows':N*R,'original_coordinate_residual_rows':N*R,
 'all_native_output_words_exact_Q28':True,'all_RNE_integer_gates_passed':True,'maximum_RNE_integer_residual':rounded_max,
 'exact_quantized_residual_max_abs':ratio_record(quantized_residual),'rounding_residual_upper_bound':ratio_record(quantized_bound),
 'exact_original_stationarity_max_abs':ratio_record(F(max_element,den)),'exact_original_stationarity_scaled_inf':ratio_record(scaled),
 'native_calls':0,'matrix_solves':0,'new_fits':0,'model_forwards':0,'test_reads':0,'post_execution_verification_only':True,
 'scope':'Exact residuals for the retained binary64 A/B/theta and actual native Q28 output; not a proof of all inputs or formal BLAS moment construction.',
 'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()-cpu}
with (ROOT/'EXACT_RESIDUAL_AUDIT.private.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({k:({j:w for j,w in v.items() if j=='float'} if isinstance(v,dict) and 'float' in v else v) for k,v in result.items()},sort_keys=True))
