"""Exact outward FP32 matrix norm bounds, not activation-forward bounds."""
import base64,hashlib,json,math,struct,time
from fractions import Fraction as F
from pathlib import Path
from verify_saved import load_adapter,exact
U=F(1,2**24)
HALF_SUBNORMAL=F(1,2**150)
SQRT_DEN=2**112
def roots(x):
    z=math.isqrt((x.numerator*SQRT_DEN**2)//x.denominator)
    lo=F(z,SQRT_DEN);hi=lo if lo*lo==x else F(z+1,SQRT_DEN)
    assert lo*lo<=x<=hi*hi
    return lo,hi
def real_and_error(A,B,i,j):
    terms=[B[i][k]*A[k][j] for k in range(len(A))]
    assert len(terms) in (1,2)
    value=sum(terms,F(0));error=sum((U*abs(x)+HALF_SUBNORMAL for x in terms),F(0))
    if len(terms)==2:error+=U*(abs(value)+error)+HALF_SUBNORMAL
    return value,error
def ratio_upper(n,d,ee,pe):
    nn=roots(n)[1]+roots(ee)[1];dd=roots(d)[0]-roots(pe)[1]
    assert dd>0
    return nn/dd
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'display':float(x)}
def main():
    t,cpu=time.monotonic(),time.process_time();here=Path(__file__).resolve().parent
    rb=(here/'RESULT.private.json').read_bytes();r=json.loads(rb)
    cb=(here.parent/'pocket4_adapter_current.safetensors').read_bytes();pb=base64.b64decode(r['parent_adapter_base64'],validate=True)
    assert hashlib.sha256(cb).hexdigest()==r['child_adapter']['sha256']
    assert hashlib.sha256(pb).hexdigest()==r['parent_adapter']['sha256']
    c,p=load_adapter(cb),load_adapter(pb);layers=[];all_e=all_p=F(0)
    for layer in r['layers']:
        module='model.'+layer['module'];A,B=c[module+'.A'],c[module+'.B'];C,D=p.get(module+'.A'),p.get(module+'.B')
        raw=base64.b64decode(layer['selected_base_f16_base64'],validate=True);w=[F(x[0]) for x in struct.iter_unpack('<e',raw)]
        ee=pe=ce=F(0)
        for i in range(layer['support_rows']):
            for j in range(layer['support_cols']):
                base=w[i*layer['support_cols']+j];new,ne=real_and_error(A,B,i,j)
                ne+=U*(abs(base+new)+ne)+HALF_SUBNORMAL
                if C is None:oe=F(0)
                else:
                    old,oe=real_and_error(C,D,i,j);oe+=U*(abs(base+old)+oe)+HALF_SUBNORMAL
                ee+=(ne+oe)**2;pe+=oe**2;ce+=ne**2
        upper=ratio_upper(exact(layer['exact_delta_squared']),exact(layer['exact_parent_squared']),ee,pe)
        layers.append({'module':layer['module'],'exact_relative_norm_upper':rat(upper),'parent_error_norm_upper':rat(roots(pe)[1]),'child_error_norm_upper':rat(roots(ce)[1]),'pass_under_arithmetic_assumptions':upper<=F(1,200)})
        all_e+=ee;all_p+=pe
    upper=ratio_upper(exact(r['global_exact_delta_squared']),exact(r['global_exact_parent_squared']),all_e,all_p)
    out={'schema':'hepta.wsp.pocket4.fp32_effective_norm_bound.v1','input_sha256':hashlib.sha256(rb).hexdigest(),'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'layers':layers,'global_relative_norm_upper':rat(upper),'pass_under_arithmetic_assumptions':upper<=F(1,400) and all(x['pass_under_arithmetic_assumptions'] for x in layers),'assumptions':['IEEE binary32 RNE full precision factors and products','gradual underflow','finite operands and no overflow','rank one or two dot products as pinned','binary16 base widened exactly to binary32'],'does_not_establish':['ROCm kernel instruction identity','two-linear FP32 activation behavior','FP64 reduction implementation identity','future quality or candidate admission'],'model_forwards':0,'gradient_steps':0,'parameter_writes':0,'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-t}
    (here/'FP32_NORM_BOUND.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'layers':[{'module':x['module'],'upper':x['exact_relative_norm_upper']['display'],'passed':x['pass_under_arithmetic_assumptions']} for x in layers],'global_upper':float(upper),'passed':out['pass_under_arithmetic_assumptions'],'cpu_seconds':out['cpu_seconds']}))
if __name__=='__main__':main()
