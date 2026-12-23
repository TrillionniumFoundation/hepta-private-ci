"""Bounded IO for original177-only QP; no sampler or confirmation access."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import gzip,hashlib,importlib.util,io,json,resource,signal,sys
from fractions import Fraction as F
from pathlib import Path

def encoded(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def read(path,identity=None):
    path=Path(path);assert not path.is_symlink()
    before=path.stat();assert before.st_size<=4*1024**2 and before.st_nlink==1
    raw=path.read_bytes();after=path.stat()
    assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
    if identity is not None:assert pin(raw)=={k:identity[k] for k in ('bytes','sha256')},str(path)
    return raw

def load(path,identity=None):
    raw=read(path,identity)
    return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)

def save(root,name,value,binary=False):
    root=Path(root);target=root/name
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    raw=value if binary else encoded(value)
    if target.suffix=='.gz' and raw[:2]!=b'\x1f\x8b':raw=gzip.compress(raw,mtime=0)
    assert len(raw)<=4*1024**2
    used=sum(q.stat().st_size for q in root.rglob('*') if q.is_file())
    assert used+len(raw)<=64*1024**2,'64MiB aggregate prewrite admission; not a filesystem quota'
    target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with target.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    target.chmod(0o600)
    return dict(file=name,**pin(raw))

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj);return obj

def limits(cpu,wall):
    os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu+1))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    def expired(*unused):raise TimeoutError('fixed child wall budget')
    signal.signal(signal.SIGALRM,expired);signal.alarm(wall)

def protocol(path,digest):
    raw=read(path);assert pin(raw)['sha256']==digest
    p=json.loads(raw);assert p['schema']=='hepta-neuron-safe-root-QP-v1'
    for name,identity in p['code_files'].items():read(Path(__file__).parent/name,identity)
    import numpy as np
    import scipy
    assert np.__version__==p['runtime']['numpy'] and scipy.__version__==p['runtime']['scipy']
    assert sys.version==p['runtime']['python']
    return p,np

def dataset(p,np,features=False):
    root=Path(p['dataset_root'])
    d=load(root/p['dataset']['file'],p['dataset'])
    assert d['worlds']==177 and d['states']==76984 and len(d['targets'])==101
    assert d['confirmation_data_used'] is False
    n=d['states'];a={}
    for key,dtype,shape in (('out','<f8',(n,4)),('scores','<f8',(n,6)),
            ('actions','u1',(n,)),('masks','u1',(n,6))):
        entry=d['global_arrays'][key]
        a[key]=np.frombuffer(read(root/entry['file'],entry),dtype=dtype).reshape(shape)
    a['masks']=a['masks'].astype(bool)
    a['bad']={}
    for law in ('learned','independent'):
        entry=p['bad_masks'][law]
        raw=read(root/entry['file'],entry)
        a['bad'][law]=np.frombuffer(gzip.decompress(raw),dtype='u1').reshape(n,6).astype(bool)
        assert not a['bad'][law][np.arange(n),a['actions']].any()
        assert not (a['bad'][law]&~a['masks']).any()
    a['union']=a['bad']['learned']|a['bad']['independent']
    a['theta0']=np.frombuffer(read(root/p['parent_theta']['file'],p['parent_theta']),dtype='<f8').reshape(3,49)
    if features:
        a['H']=np.concatenate([np.load(io.BytesIO(read(root/c['features']['file'],c['features'])),allow_pickle=False) for c in d['cases']])
        assert a['H'].shape==(n,49) and np.isfinite(a['H']).all()
    return root,d,a

def scores(out,np):
    belief=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
    return np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1))

def interfaces(p,np):
    root=Path(p['materials']);manifest=load(root/'MATERIALS_MANIFEST.json',p['materials_manifest'])
    allowed=[name for name in manifest if name.startswith('source_closure/') or name.startswith('evaluator/') or name.startswith('confirmation_models/') or name=='fresh_interfaces_4304.py']
    for name in allowed:read(root/name,manifest[name])
    wrapper=module(root/'fresh_interfaces_4304.py','qp_frozen_original_interfaces')
    I=wrapper.load_interfaces(np,root=root/'source_closure')
    sys.path.insert(0,str(root/'evaluator'))
    models={Path(name).name.removesuffix('.json.gz'):load(root/name,manifest[name])
            for name in allowed if name.startswith('confirmation_models/')}
    return I,models

