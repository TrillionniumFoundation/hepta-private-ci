"""Exact constants/layout/norm checks; no forward, gradient or native calls."""
from pathlib import Path
from fractions import Fraction as F
import argparse,base64,hashlib,json,struct

def main():
 p=argparse.ArgumentParser();p.add_argument('--parameters',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 raw=a.parameters.read_bytes();j=json.loads(raw);q=base64.b64decode(j['q40_base64'],validate=True)
 assert hashlib.sha256(q).hexdigest()==j['q40_sha256']=='79a3569008bad0b14ad504cee8e19198f0e94ab67db7706b5cad57f6a6a6d934'
 v=struct.unpack('<37212q',q);Q=1<<40
 A,B,C=map(F,(469/2474,2944/11133,640/3711));eps=F(1e-6);alpha=F(2**-.5)
 checks={'call_derivative':7*A+16*B+2*C<6,'rms_epsilon':eps>F(1,1001**2),'duration_min':F(.05)>=F(1,20),'duration_max':F(.05)+F(.95)<=1,'duration_sensitivity':F(.95)/4<=F(19,80),'vector_drive_sensitivity':F(3,16)*F(3,4)+F(9*6+27*3,64)==F(9,4),'residual_positive':0<alpha<F(71,100)}
 specs=[('input',64,32)]+[(f'layer{l}.{k}',64,64)for l in range(2)for k in ('drive','time','gate','out')]+[('head.'+k,4,64)for k in ('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')]
 at=0;norms={}
 for n,rows,cols in specs:
  norms[n]=F(max(sum(abs(x)for x in v[at+i*cols:at+(i+1)*cols])for i in range(rows)),Q);at+=rows*cols+rows
 assert at==37212
 R=6*alpha*norms['layer0.out'];K1=8008*(F(9,4)*norms['layer1.drive']+F(19,80)*norms['layer1.time']);K=R*K1;r=F(40,41);w=(1-r)/(2*r*K)
 checks['positive_cascade_constant']=K>0;checks['weighted_contraction']=r+w*K*r==F(81,82)
 n=0;decay=F(1)
 while decay*(1+K*n)>F(1,2):n+=1;decay*=r
 checks['sufficient_half_bound']=decay*(1+K*n)<=F(1,2)
 checks['tail_bound_decreases']=r*(1+K*(n+1))<=1+K*n
 assert all(checks.values())
 def exact(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'display_float_not_used_for_comparison':float(x)}
 out={'schema':'hepta.stem-cascade.exact-static-review.v1','checks':checks,'parameter_file_sha256':hashlib.sha256(raw).hexdigest(),'q40_sha256':j['q40_sha256'],'matrix_norms':{k:exact(x)for k,x in norms.items()},'R0':exact(R),'K1':exact(K1),'K':exact(K),'weighted_norm_weight':exact(w),'rational_contraction':exact(F(81,82)),'sufficient_unweighted_half_events':n,'half_bound_at_n':exact(decay*(1+K*n)),'new_model_calls':0,'new_gradient_calls':0,'new_native_calls':0,'scope':'continuous fixed-parameter two-layer cascade; analytical bound, not measured memory capacity'}
 a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps({'checks':len(checks),'K_display':float(K),'sufficient_half_events':n,'new_model_calls':0}))
if __name__=='__main__':main()
