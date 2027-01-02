"""Read-only H0=1 saved-field geometry, independent of candidate code."""
import argparse, hashlib, json, math, time
from pathlib import Path
import numpy as np
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def kernel(x,z,w):
    return np.array([[math.exp(-math.fsum((float(a)-float(b))**2 for a,b in zip(row,c))/(2*w)) for c in z] for row in x],float).reshape(len(x),len(z))
def span(a,vocabulary):
    if a.shape[1]==0:return np.zeros(len(a))
    lo,hi=a.min(axis=1),a.max(axis=1)
    if a.shape[1]<vocabulary:lo,hi=np.minimum(lo,0),np.maximum(hi,0)
    return hi-lo

def load_model(p):
    p=Path(p);m=json.loads((p/'MANIFEST.json').read_text());arrays={}
    if m['schema']!='hepta.constant-heat.sparse-residual.v1':raise ValueError('requires H0=1')
    for rec in m['files']:
        name=rec['file']
        if Path(name).name!=name or name in arrays:raise ValueError('flat unique members')
        path=p/name
        if path.stat().st_size!=rec['bytes'] or digest(path)!=rec['sha256']:raise ValueError('file identity')
        a=np.load(path,allow_pickle=False)
        if list(a.shape)!=rec['shape'] or a.dtype.str!=rec['dtype'] or not np.isfinite(a).all():raise ValueError('array metadata')
        arrays[name]=a
    z=arrays['centers.npy'].astype(float);w=float(arrays['variance.npy'][0]);cols=arrays['columns.npy']
    if z.ndim!=2 or not math.isfinite(w) or w<=0 or cols.ndim!=1 or np.any(cols<0) or np.any(cols>=50304) or np.any(np.diff(cols)<=0):raise ValueError('field domain')
    parts=[];pos=0
    for block in m['blocks']:
        a=arrays[block['file']]
        if block['start']!=pos or a.shape!=(len(z),block['end']-pos):raise ValueError('block coverage')
        parts.append(a);pos=block['end']
    if pos!=len(cols):raise ValueError('missing columns')
    c=np.concatenate(parts,axis=1).astype(float) if parts else np.empty((len(z),0))
    return z,w,c,cols,{'manifest_sha256':digest(p/'MANIFEST.json'),'binding':m['binding'],'stored_dtype':m['dtype']}

def analyze(z,w,c,p,x):
    gram=kernel(z,z,w);factor=np.linalg.cholesky(gram)
    norms=np.linalg.norm(factor.T@c,axis=0);rho=float(norms.max(initial=0))
    dp=kernel(p,z,w)@c;dx=kernel(x,z,w)@c
    eps=span(dp,50304);actual=span(dx,50304);kp=kernel(x,p,w)
    bounds=np.minimum(2*rho,np.min(eps[None,:]+2*rho*np.sqrt(2*np.maximum(0,1-kp)),axis=1))
    distances=np.array([[math.fsum((float(a)-float(b))**2 for a,b in zip(row,q)) for q in p] for row in x])
    svar=1-np.sum(kp*np.linalg.solve(kernel(p,p,w),kp.T).T,axis=1)
    tol=2e-10*max(1.,float(bounds.max(initial=0)),float(actual.max(initial=0)))
    return {'rho_max':rho,'rkhs_column_norms':norms.tolist(),'protected_oscillation':eps.tolist(),
        'actual_oscillation':actual.tolist(),'oscillation_bound':bounds.tolist(),'kl_bound':(bounds*bounds/8).tolist(),
        'nearest_protection_distance':np.sqrt(distances.min(axis=1)).tolist(),'conditional_variance_diagnostic':svar.tolist(),
        'mean_kl_bound':float(np.mean(bounds*bounds/8)),'max_actual_oscillation':float(actual.max(initial=0)),
        'violations_beyond_tolerance':int(np.sum(actual>bounds+tol)),'tolerance':tol}

def run(model_dir,input_dir):
    start=time.perf_counter();z,w,c,columns,identity=load_model(model_dir)
    expected={'NULLSPACE.npz':'955a68cb1daf01d943cd6a62e0d59b7a86a2e4f1188d23fc2bf2bda6301547bb',
      'FIT_OBSERVATIONS.npz':'6736c076f4118d962f46e909a4f07de3e4d257af6c2dbbec095d7cb662c0b7d7',
      'OBSERVED_INPUTS.npz':'fc093b4fbbe164edde474c7959c3a604335ce5c40bcffd9e31885f0fe89ae214'}
    data={}
    for name,value in expected.items():
        path=Path(input_dir)/name
        if digest(path)!=value:raise ValueError('frozen data identity')
        with np.load(path,allow_pickle=False) as f:data[name]={k:f[k].copy() for k in f.files}
    p=data['NULLSPACE.npz']['protection_hidden']
    panels={'protection32':p,'target8':data['NULLSPACE.npz']['target_hidden'],
      'fit256_diagnostic':data['FIT_OBSERVATIONS.npz']['hidden'],
      'old128_diagnostic':data['OBSERVED_INPUTS.npz']['hidden']}
    results={name:analyze(z,w,c,p,x) for name,x in panels.items()}
    if load_model(model_dir)[4]!=identity:raise ValueError('model changed')
    if any(digest(Path(input_dir)/name)!=value for name,value in expected.items()):raise ValueError('inputs changed')
    return {'schema':'hepta.saved-field-retention.v1','model':identity,'input_sha256':expected,
      'scope':'binary64 diagnostic on saved H0=1 coefficients; no outward rounding or actual F32 execution claim',
      'conditional_variance_scope':'geometry only, exact-anchor bound is not applied to nonzero residuals',
      'panels':results,'fits':0,'parent_head_executions':0,'wall_seconds':time.perf_counter()-start,
      'source_sha256':digest(__file__)}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model-dir',required=True);p.add_argument('--input-dir',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    if Path(a.output).exists():raise FileExistsError(a.output)
    result=run(a.model_dir,a.input_dir)
    with open(a.output,'x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'output':a.output,'sha256':digest(a.output),'wall_seconds':result['wall_seconds']}))
