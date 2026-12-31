"""Finite constructed IEEE-754 example; no project/model/data imports."""
from pathlib import Path
from fractions import Fraction as Q
from math import isqrt
import hashlib,json,resource,struct
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
def f32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def word(x):return struct.pack('<f',x).hex()
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
vals=[f32(x) for x in [-0.05003,-0.05001,-0.04999,-0.04997]]
m32=f32(sum(vals)/4)
v32=f32(sum((x-m32)**2 for x in vals)/4)
s32=f32(f32(1+v32)**0.5)
direct=f32(0.5*f32(s32-1))
stable=f32(f32(0.5*v32)/f32(s32+1))
values=[Q.from_float(x) for x in vals];m=sum(values)/4;var=sum((x-m)**2 for x in values)/4
scale=1<<128;rad=1+var
k=isqrt(rad.numerator*scale*scale//rad.denominator)
lo=Q(k,scale);hi=Q(k+1,scale)
assert lo*lo<=rad<hi*hi
risk_lo=var/(2*(hi+1));risk_hi=var/(2*(lo+1))
assert var>0 and risk_lo>0 and direct==0.0 and stable>0
assert f32(m32-stable)==m32
out={'schema':'ndu.constructed-f32-risk-cancellation.v1',
 'scope':'four constructed F32 inputs; no project data, no model, no gradient claim',
 'f32_reduction_contract':'each aggregate sum is performed in Python F64, then rounded once to F32; sqrt input and output rounded to F32',
 'input_f32_le_hex':[word(x) for x in vals],'input_values':vals,
 'f32_mean':m32,'f32_variance':v32,'f32_sqrt':s32,
 'direct_risk_f32':direct,'stable_risk_f32':stable,
 'direct_risk_f32_le_hex':word(direct),'stable_risk_f32_le_hex':word(stable),
 'mean_minus_stable_f32':f32(m32-stable),
 'stable_positive_but_final_subtraction_unchanged':True,
 'exact_input_mean':rat(m),'exact_input_variance':rat(var),
 'sqrt_rational_lower':rat(lo),'sqrt_rational_upper':rat(hi),
 'positive_exact_risk_lower':rat(risk_lo),'positive_exact_risk_upper':rat(risk_hi),
 'exact_risk_lower_approx':float(risk_lo),'exact_risk_upper_approx':float(risk_hi),
 'all_assertions_passed':True,
 'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
target=Path(__file__).with_name('NDU_RISK_F32_CONSTRUCTED_EXAMPLE.json')
with target.open('xb') as f:f.write((json.dumps(out,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'target':str(target),'direct':direct,'stable':stable,'same_final_f32':True,'exact_positive_risk':float(risk_lo),'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}))
