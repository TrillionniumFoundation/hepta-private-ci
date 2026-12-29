import frames,os,sys,subprocess
import numpy as np
import hashlib,json
from pathlib import Path
rows,choices=frames.sources()
x=np.zeros((len(rows),15,32),'f')
x[:,:,0]=2*np.array([[e[2] for e in r["events"][:15]] for r in rows])-1
out=[]
if len(sys.argv)==1:
 all_results={}
 for off,h in ((False,False),(True,False),(False,True),(True,True)):
  env=dict(os.environ)
  for k in ['OPENBLAS_CORETYPE','NPY_DISABLE_CPU_FEATURES']:env.pop(k,None)
  env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
  if off:env['NPY_DISABLE_CPU_FEATURES']='AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL'
  if h:env['OPENBLAS_CORETYPE']='Haswell'
  name='numpy'+('256' if off else 'auto')+'-blas'+('Haswell' if h else 'auto')
  r=subprocess.run([sys.executable,'-B',__file__,'--one'],env=env,stdout=subprocess.PIPE,check=True,timeout=650)
  all_results[name]=json.loads(r.stdout)
  print(name,[x['mismatched'] for x in all_results[name]['results']],flush=True)
 with Path('CROSS.json').open('x') as f:json.dump(all_results,f,sort_keys=True,indent=2,allow_nan=False)
 sys.exit(0)
if sys.argv[1:]!=['--one'] or np.__version__!='2.3.5':raise ValueError('version')
from numpy._core._multiarray_umath import __cpu_features__ as cpu
for name in frames.WIDTH:
 path=frames.STEM/'results'/name
 s=frames.Stem.load(path/'weights.npz')
 assert s.materialize()==json.loads((path/'manifest.json').read_bytes())
 h,_=s.run(x)
 p=s.predict(h).reshape(len(rows),15,28)
 y=p[:,:,8].astype(float)
 with np.load(path/'panel.npz') as a:r=a['model']
 diff=np.abs(r-y)
 rec=dict(size=name,mismatched=int((diff!=0).sum()),total=diff.size,mean_abs=float(diff.mean()),max_abs=float(diff.max()),changes=int(np.count_nonzero((y>=.5)!=(r>=.5))),selected_sha=hashlib.sha256(p[choices,:9].astype('>f4').tobytes()).hexdigest())
 prior=np.frombuffer(bytes.fromhex((Path('frames')/(name+'.hex')).read_text()),dtype='>f4').reshape(3,9,28)
 selected=p[choices,:9].astype('>f4')
 rec.update(five_changes=int(np.count_nonzero((6*(1-y)>=1)!=(6*(1-r)>=1))),selected_abs=float(abs(selected-prior).max()),selected_mismatch=int((selected!=prior).sum()),selected_count=int(selected.size))
 out.append(rec)
print(json.dumps(dict(features={k:bool(cpu[k]) for k in cpu if k.startswith('AVX')},numpy=np.__version__,results=out),allow_nan=False))
