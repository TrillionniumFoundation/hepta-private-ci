from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import struct,json,sys,math
root=Path(sys.argv[1])
p=root/'ACTUAL_FORWARD.json'
b=p.read_bytes()
assert sha256(b).hexdigest()=='65726583b9a71ea3299d30defcc0794c86c8dcd91928baaccccfc0076b71b64e'
v=json.loads(b)
h=v['raw_hidden_f32']
assert all(struct.unpack('>f',struct.pack('>f',x))[0]==x and math.isfinite(x) for x in h)
nums=[x.as_integer_ratio() for x in h];d=max(b for a,b in nums)
raw=[a*(d//b) for a,b in nums]
S=sum(z*z for z in raw)
assert S>0 and len(raw)==1024
body=(root/'INPUT_FIXTURE.json').read_bytes()
assert [int(t)<<16 for t in body]==v['input_features_q24'] and len(body)==739
def pin(prefix,vec):return sha256(prefix+len(vec).to_bytes(8,'big')+b''.join(i.to_bytes(8,'big',signed=True) for i in vec)).hexdigest()
assert pin(b'hepta.neuron.shared-encoder.input.q24.v1',v['input_features_q24'])==v['input_digest']
assert pin(b'hepta.neuron.shared-encoder.feature.q24.v1',v['feature_vector_q24'])==v['feature_digest']
rounds=[]
for z in raw:
 n=(z<<24)**2
 q=math.isqrt(n//S)
 delta=4*n-S*(2*q+1)**2
 q+=int(delta>0 or (not delta and q%2))
 rounds.append((-q if z<0 else q, delta))
assert [r for r,_ in rounds]==v['feature_vector_q24']
print(json.dumps({'schema':'hepta.qwen.integer-normalization.v1','source':sha256(b).hexdigest(),'input_bytes':len(body),'features':len(raw),'feature_digest':v['feature_digest'],'input_digest':v['input_digest'],'common_denominator':d,'sum_of_squares_numerator':S,'integer_exact_round_matches':len(raw),'half_ties':sum(x==0 for _,x in rounds),'min_abs_squared_half_boundary_numerator':min(abs(x) for _,x in rounds),'additional_model_calls':0,'new_authenticated_rows':0},indent=2))
