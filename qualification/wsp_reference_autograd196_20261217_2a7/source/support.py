"""Pinned data access and shared serialization; no scientific work on import."""
import ast
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
from io import BytesIO
import numpy as np

THREAD_KEYS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(d):return json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def write_json(path,d):
    with Path(path).open('xb') as f:f.write(canonical(d)+b'\n')
def head(d):
    n=d['network'];a=np.c_[np.asarray(n['w2'],dtype=np.float64),np.asarray(n['b2'],dtype=np.float64)]
    if a.shape!=(4,49) or not np.isfinite(a).all():raise ValueError('invalid four-output head')
    return a
def read_protocol(root,expected):
    raw=(root/'PROTOCOL_FROZEN.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('protocol identity mismatch')
    p=json.loads(raw)
    for file,key in [('INPUT_MANIFEST.json','input_manifest_sha256'),('SOURCE_MANIFEST.json','source_manifest_sha256')]:
        if sha((root/file).read_bytes())!=p[key]:raise ValueError('manifest identity mismatch')
    for item in json.loads((root/'SOURCE_MANIFEST.json').read_bytes())['files']:
        b=(root/item['path']).read_bytes()
        if len(b)!=item['bytes'] or sha(b)!=item['sha256']:raise ValueError('source identity mismatch')
    return p

class Inputs:
    def __init__(self,root,roles):
        self.root=root;self.roles=set(roles);self.records={r['path']:r for r in json.loads((root/'INPUT_MANIFEST.json').read_bytes())['files']};self.ledger=[]
    def raw(self,rel):
        item=self.records[rel]
        if item['role'] not in self.roles:raise PermissionError('input role forbidden: '+rel)
        p=self.root/'inputs'/rel
        if not p.resolve().is_relative_to((self.root/'inputs').resolve()):raise ValueError('input escapes root')
        b=p.read_bytes()
        if len(b)!=item['bytes'] or sha(b)!=item['sha256']:raise ValueError('input identity mismatch: '+rel)
        self.ledger.append({'path':rel,'role':item['role'],'bytes':len(b),'sha256':sha(b)})
        return b
    def json(self,rel):
        b=self.raw(rel);return json.loads(gzip.decompress(b) if rel.endswith('.gz') else b)
    def npz(self,rel):
        with np.load(BytesIO(self.raw(rel)),allow_pickle=False) as a:return {k:a[k].copy() for k in a.files}

def profile(torch=None):
    from threadpoolctl import threadpool_info
    pools=threadpool_info()
    if sys.float_info.radix!=2 or sys.float_info.mant_dig!=53:raise ValueError('binary64 required')
    if any(os.environ.get(k)!='1' for k in THREAD_KEYS):raise ValueError('thread environment mismatch')
    if any(p.get('num_threads')!=1 for p in pools):raise ValueError('single-thread runtime required')
    rounding=ctypes.CDLL(None).fegetround()
    if rounding!=0:raise ValueError('FE_TONEAREST required')
    d={'python':sys.version,'numpy':np.__version__,'platform':platform.platform(),'byteorder':sys.byteorder,
       'fegetround':rounding,'threads':{k:os.environ[k] for k in THREAD_KEYS},
       'threadpools':[{k:p.get(k) for k in ['internal_api','user_api','num_threads','version','architecture']} for p in pools]}
    if torch is not None:d.update(torch=torch.__version__,torch_threads=torch.get_num_threads(),torch_default_dtype=str(torch.get_default_dtype()),torch_cuda_used=False)
    return d

def build_actor(inputs):
    def definitions(rel,names,ns,assigns=False):
        tree=ast.parse(inputs.raw(rel).decode(),filename=rel)
        nodes=[n for n in tree.body if (isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names) or (assigns and isinstance(n,ast.Assign))]
        got={n.name for n in nodes if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
        if got!=set(names):raise ValueError('original definition closure mismatch')
        exec(compile(ast.Module(body=nodes,type_ignores=[]),rel,'exec'),ns)
        return ns
    prefix='eval/original_sources/'
    old=definitions(prefix+'legacy_task.py',{'public_features'},{'np':np})['public_features']
    pub=definitions(prefix+'joint_task.py',{'public_features'},{'np':np,'legacy_public_features':old})['public_features']
    return definitions(prefix+'joint_deploy.py',{'prior_mass','NumpyPolicy'},{'np':np,'public_features':pub},True)['NumpyPolicy']
