"""Independent saved-byte review; no model/device access and no original writes."""
import base64, hashlib, json, math, struct, time
from fractions import Fraction as F
from pathlib import Path
HERE=Path(__file__).resolve().parent
E=Path('/tmp/wsp0b80-root-research-v1/pocket4_effective_geometry')
ADAPTER=Path('/workspace/scratch/0b80cd98f64f/pocket4_adapter_current.safetensors')
U=F(1,2**24); H=F(1,2**150); D=2**112
def frac(r): return F(int(r['numerator']),int(r['denominator']))
def matrices(raw):
 n=int.from_bytes(raw[:8],'little'); result={}
 for key,v in json.loads(raw[8:8+n]).items():
  if key=='__metadata__': continue
  assert v['dtype']=='F32'; lo,hi=v['data_offsets']; nr,nc=v['shape']
  vals=list(struct.iter_unpack('<f',raw[8+n+lo:8+n+hi])); assert len(vals)==nr*nc
  assert all(math.isfinite(z[0]) for z in vals)
  result[key]=[[F(vals[i*nc+j][0]) for j in range(nc)] for i in range(nr)]
 return result
def brackets(x):
 k=math.isqrt((x.numerator<<224)//x.denominator); a=F(k,D); b=a if a*a==x else F(k+1,D)
 assert a*a<=x<=b*b
 return a,b
def entry(f,name,i,j):
 if name+'.A' not in f:
  assert name+'.B' not in f; return F(0),F(0),F(0)
 a,b=f[name+'.A'],f[name+'.B']; p=[b[i][k]*a[k][j] for k in range(len(a))]
 assert len(p) in (1,2)
 v=sum(p,F(0)); e=sum((U*abs(z)+H for z in p),F(0))
 if len(p)==2: e=(1+U)*e+U*abs(v)+H
 return v,e,max(map(abs,p))
def main():
 t,c=time.monotonic(),time.process_time()
 paths=[E/'RESULT.private.json',E/'FP32_NORM_BOUND.json',E/'inspect_readonly.py',E/'verify_saved.py',E/'fp32_norm_bound.py',ADAPTER]
 original={p:p.read_bytes() for p in paths}; pins={str(p):hashlib.sha256(b).hexdigest() for p,b in original.items()}
 r,s=json.loads(original[paths[0]]),json.loads(original[paths[1]])
 cb=original[ADAPTER]; pb=base64.b64decode(r['parent_adapter_base64'],validate=True)
 assert hashlib.sha256(cb).hexdigest()==r['child_adapter']['sha256']
 assert hashlib.sha256(pb).hexdigest()==r['parent_adapter']['sha256']
 cf,pf=matrices(cb),matrices(pb); totals=[F(0)]*4; rows=[]
 for x,y in zip(r['layers'],s['layers'],strict=True):
  name='model.'+x['module']; w=[F(z[0]) for z in struct.iter_unpack('<e',base64.b64decode(x['selected_base_f16_base64'],validate=True))]
  n=F(0); d=F(int(x['base_full_squared_integer_2pow48']),2**48); ee=pe=ce=F(0); mx=F(0); changed=0
  for i in range(x['support_rows']):
   for j in range(x['support_cols']):
    base=w[i*x['support_cols']+j]; v,ve,vm=entry(cf,name,i,j); o,oe,om=entry(pf,name,i,j)
    ve=(1+U)*ve+U*abs(base+v)+H
    if name+'.A' in pf: oe=(1+U)*oe+U*abs(base+o)+H
    n+=(v-o)**2; d+=2*base*o+o**2; ee+=(ve+oe)**2; pe+=oe**2; ce+=ve**2; changed+=v!=o
    mx=max(mx,vm,om,abs(v)+ve,abs(o)+oe,abs(base+v)+ve,abs(base+o)+oe)
  assert n==frac(x['exact_delta_squared']) and d==frac(x['exact_parent_squared']) and changed==x['real_changed_coordinates']
  dl=brackets(d)[0]-brackets(pe)[1]; assert dl>0
  upper=(brackets(n)[1]+brackets(ee)[1])/dl
  assert upper==frac(y['exact_relative_norm_upper']) and upper<=F(1,200)
  assert brackets(pe)[1]==frac(y['parent_error_norm_upper']) and brackets(ce)[1]==frac(y['child_error_norm_upper'])
  assert mx<F(2**127)
  totals=[a+b for a,b in zip(totals,(n,d,ee,pe),strict=True)]
  rows.append({'module':x['module'],'exact_output_match':True,'upper_display':float(upper),'support_entries':len(w),'changed_entries':changed,'intermediate_magnitude_below_2pow127':True})
 n,d,ee,pe=totals
 assert n==frac(r['global_exact_delta_squared']) and d==frac(r['global_exact_parent_squared'])
 upper=(brackets(n)[1]+brackets(ee)[1])/(brackets(d)[0]-brackets(pe)[1])
 assert upper==frac(s['global_relative_norm_upper']) and upper<=F(1,400)
 assert all(p.read_bytes()==b for p,b in original.items())
 out={'schema':'hepta.wsp.pocket4.independent-saved-bound-review.v1','inputs':pins,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'passed':True,'layers':rows,'global_upper_display':float(upper),'global_scope':'direct sum of three complete edited matrices, not all model parameters','original_inputs_unchanged':True,'model_forwards':0,'dp_calls':0,'parameter_writes':0,'does_not_verify':['full base tensor norm integers beyond original saved evidence','actual ROCm instruction selection','activation forward behavior or quality','runtime adoption'],'cpu_seconds':time.process_time()-c,'wall_seconds':time.monotonic()-t}
 (HERE/'POCKET4_FP32_INDEPENDENT_REVIEW.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
 print(json.dumps({'passed':True,'layers':rows,'global_upper':float(upper),'cpu_seconds':out['cpu_seconds']}))
if __name__=='__main__': main()
