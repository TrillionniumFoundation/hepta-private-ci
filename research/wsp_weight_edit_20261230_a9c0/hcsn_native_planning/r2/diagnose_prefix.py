"""Post-refusal exact 23x23 prefix diagnosis; no fit, full-system solve or retry."""
from fractions import Fraction as F
import hashlib,json,struct,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ldlt_prefix(matrix,n=23):
    lower=[[F(i==j) for j in range(n)] for i in range(n)];diagonal=[]
    for j in range(n):
        pivot=matrix[j][j]-sum(lower[j][k]**2*diagonal[k] for k in range(j))
        if pivot<=0:raise ValueError('prefix not positive definite')
        diagonal.append(pivot)
        for i in range(j+1,n):lower[i][j]=(matrix[i][j]-sum(lower[i][k]*diagonal[k]*lower[j][k] for k in range(j)))/pivot
    value=diagonal[-1]*(1<<28);floor=value.numerator//value.denominator
    return {'positive_pivots':len(diagonal),'last_index':22,'last_pivot_times_Q_float':float(value),
            'Q28_exact_floor':floor,'Q28_exact_ceil':floor+int(value.denominator!=1),
            'exactly_below_65536':value<65536,'exact_last_pivot_times_Q':{'numerator':str(value.numerator),'denominator':str(value.denominator)}}
start=time.monotonic();original=(ROOT/'reference_r2/A_prime.private.bin').read_bytes();quantized=(ROOT/'reference_r2/A_quantized.private.bin').read_bytes()
r=json.loads((ROOT/'reference_r2/RESULT.private.json').read_bytes());scale=F.from_float(r['A_scale'])
ap=struct.unpack('<'+str(161*161)+'d',original);aq=struct.unpack('<'+str(161*161)+'q',quantized)
first=[[F.from_float(ap[i*161+j])/scale for j in range(23)] for i in range(23)]
second=[[F(aq[i*161+j],1<<28) for j in range(23)] for i in range(23)]
result={'schema':'hepta.wsp.equilibration-r2.exact-prefix-diagnosis.v1','purpose':'post-refusal diagnosis only; never used to choose transform or native input',
    'reference_status':r['reference_status'],'new_fit_calls':0,'new_full_system_solve_calls':0,'native_calls':0,'exact_prefix_LDL_factorizations':2,
    'input_sha256':{'A_prime':sha(original),'A_quantized':sha(quantized)},'original_binary64_system':ldlt_prefix(first),
    'exact_quantized_system':ldlt_prefix(second),'native_integer_reference_pivot':r['trace']['pivots'][-1],
    'wall_seconds':time.monotonic()-start}
with (ROOT/'EXACT_PREFIX_DIAGNOSIS.private.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({k:({j:w for j,w in v.items() if j!='exact_last_pivot_times_Q'} if isinstance(v,dict) else v) for k,v in result.items()},sort_keys=True))
