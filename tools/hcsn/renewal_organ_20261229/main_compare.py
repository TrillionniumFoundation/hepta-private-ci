"""Separate clean processes for current official and earlier research programs."""
import sys,os,json,subprocess,time,tempfile
from pathlib import Path
from hashlib import sha256
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from version_stage import check
from version_build import catalog

def worker(src,archive,output,fmt,threads):
    sys.path.insert(0,str(src))
    import version_probe as v
    import torch
    v.torch=torch
    torch.set_num_threads(int(threads))
    from tools.hcsn.direct_stem_20261227 import consumer
    from tools.hcsn.direct_stem_20261227.upstream import model
    check(Path(consumer.__file__).resolve().is_relative_to(src),'root')
    check(sha256(Path(model.__file__).read_bytes()).hexdigest()==v.NEW_MODEL,'implementation')
    old=catalog(archive)
    pins={'prior':'27df245471e1ed7b48444e487785a434c5b4b70d54dee434a85f36970b8b3ad5',
          'published':'5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081'}
    check(old['compiler']==pins[fmt],'program')
    net,r=consumer.load_direct_stem(archive)
    check(r['cpu_rng_unchanged'] and not torch.version.cuda,'cpu')
    manifest=json.loads((archive/'manifest.json').read_bytes())
    check(v.payload(net,manifest)==old['ordered_payload'],'assignment')
    v.probe(net,consumer,output,archive.name,False)
    check(v.payload(net,manifest)==old['ordered_payload'],'unchanged')

def read(directory,size):
    with np.load(directory/(size+'_outputs.npz'),allow_pickle=False) as f:
        d={k:f[k] for k in f.files}
    d['boundary']=np.load(directory/(size+'_boundary.npy'),allow_pickle=False)
    return d
def compare(v,w):
    def row(a,b):
        check(a.shape==b.shape and a.dtype==b.dtype==np.float32 and
              np.isfinite(a).all() and np.isfinite(b).all(),'shape and dtype')
        return dict(neq=int(np.sum(a!=b)),bits=int((a.view('u4')!=b.view('u4')).sum()),
               elements=a.size,abs_max=float(np.max(np.abs(a.astype(float)-b))),
               rmse=float(np.sqrt(np.mean((a.astype(float)-b)**2))))
    return {k:row(v[k],w[k]) for k in v}
def receipt(a):
    return {k:sha256(np.ascontiguousarray(v).tobytes()).hexdigest() for k,v in a.items()}
def compare_work(src,official,research,previous,script,threads):
    size=research.name
    a=read(official,size)
    b=read(previous,size) if previous else None
    rec=json.loads((HERE/'results'/('version_probe_'+script+'.json')).read_bytes())['profiles']['v2']['profiles'][size]
    if b:
        check(all(rec['output_sha'][k]==receipt(b)[k] for k in rec['output_sha']),'original')
        check(sha256((previous/(size+'_boundary.npy')).read_bytes()).hexdigest()==rec['boundary_sha'],'prior boundary')
    runs={}
    details={}
    for fmt,root,checkpoint in [('prior',research.parent,research),('published',src,official/size)]:
        for j in range(2):
            with tempfile.TemporaryDirectory() as t:
                r=subprocess.run([sys.executable,'-I','-B',Path(__file__).resolve(),'_clean',root,
                           checkpoint,t,fmt,str(threads)],timeout=310,capture_output=True,
                           env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS=str(threads)))
                if r.returncode:raise RuntimeError(r.stderr[-480:].decode(errors='replace'))
                runs[fmt+str(j)]=read(Path(t),size)
    keys=list(runs)
    for j,k in enumerate(keys):
        for q in keys[j+1:]:details[k+'_vs_'+q]=compare(runs[k],runs[q])
    return dict(threads=threads,size=size,previous_available=b is not None,
        fresh={k:receipt(v) for k,v in runs.items()},fresh_difference=details,
        first_vs_fresh=compare(a,runs['published0']),initial_vs_historical=compare(a,b) if b else None,
        fresh_vs_historical=compare(runs['prior0'],b) if b else None,
        initial=receipt(a),historical=receipt(b) if b else None,
        byte_exact=not any(t['bits'] for parts in details.values() for t in parts.values()))

if __name__=='__main__':
    a=sys.argv[1:]
    if a[0]=='_clean':worker(*[Path(s).resolve() for s in a[1:4]],*a[4:])
    else:
        src,data=map(lambda v:Path(v).resolve(),a[:2])
        out=[]
        for i in range(3,len(a),3):
            prior,old,k=a[i:i+3]
            out.append(compare_work(src,data,Path(prior).resolve(),Path(old).resolve() if old!='-' else None,k,int(a[2])))
        print(json.dumps(dict(trials=out,passes=all(z['byte_exact'] for z in out)),indent=1,sort_keys=True))
