"""Small pinned artifacts and common original-Actor experiment interfaces."""
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import time
import zlib
import numpy as np
import context
import worlds
import checkpoint_edit as edit
import baseline_certificate as cert

HERE=Path(__file__).resolve().parent
METHODS=('direct','adam','apg')
ABLATIONS=('direct_no_safety','direct_old_occupancy')
FAMILIES=METHODS+ABLATIONS
ANCHORS=('wait','read','repair','terminal')
RAW_LABELS=tuple(method+'_'+anchor for method in FAMILIES for anchor in ANCHORS)
SELECTED=tuple('selected_'+method for method in FAMILIES)
TEST_LABELS=('e6','zero147')+SELECTED
ACTIONS=('STOP','WAIT','READ','REPAIR','SUBMIT_0','SUBMIT_1')


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False,default=str)+'\n').encode()


def save(path,value):
    raw=canonical(value)
    if str(path).endswith('.gz'):
        raw=gzip.compress(raw,mtime=0)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(raw)
    return pin(raw)


def load(path):
    raw=Path(path).read_bytes()
    if str(path).endswith('.gz'):raw=gzip.decompress(raw)
    return json.loads(raw)


def read_pinned(root,name,identity):
    path=Path(name)
    assert not path.is_absolute() and '..' not in path.parts
    raw=(root/path).read_bytes();assert pin(raw)==identity
    return raw


def runtime():
    import scipy.linalg
    keys=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')
    env={key:os.environ.get(key) for key in keys}
    assert all(value=='1' for value in env.values())
    from threadpoolctl import threadpool_info
    pools=[{k:row.get(k) for k in ('internal_api','prefix','version','num_threads')} for row in threadpool_info()]
    assert all(row['num_threads']==1 for row in pools)
    return {'python':platform.python_version(),'numpy':np.__version__,
        'scipy':importlib.metadata.version('scipy'),'zlib':zlib.ZLIB_RUNTIME_VERSION,
        'thread_environment':env,'observed_pools':pools}


def checked(root,allow_full=False):
    protocol=load(root/'PROTOCOL.json')
    for name,identity in protocol['sources'].items():
        assert pin((HERE/name).read_bytes())==identity
    raw=read_pinned(root,'MODEL.private.json.gz',protocol['model'])
    model=edit.decode(raw);assert 'nominal_raw' not in model
    if not allow_full:
        for name in ('FULL_BASE.private.json.gz','ORIGINAL_CHECKPOINT.private.json.gz','EVALUATION_LAW.private.json'):
            assert not (root/name).exists(),'full/evaluation material forbidden before seal'
    return protocol,model,raw


def as_world(prepared,law=None,posterior=None):
    graph=prepared['law'] if law is None else law
    post=prepared['posterior'] if posterior is None else posterior
    if law is None:
        edges=prepared['augmented']['edges']
    else:
        import risk_graph
        edges=risk_graph.rebind(graph,prepared['augmented']['keys'],prepared['augmented']['index'])
    return {'keys':prepared['augmented']['keys'],'edges':edges,'masks':graph['masks'],
        'posterior':post,'baseline':bytes(prepared['e6'][i] for i,_ in prepared['augmented']['keys']),
        'hidden':prepared['hidden'],'scores':prepared['base_scores']}


def pmf_record(distribution):
    return {'payoff':[[str(r),str(p)] for r,p in sorted(distribution['payoff'].items())],
            'calls':str(distribution['calls'])}


def pmf_load(record):
    return {'payoff':{F(r):F(p) for r,p in record['payoff']},'calls':F(record['calls'])}


def head(raw):
    model=edit.decode(raw)
    return np.c_[np.asarray(model['network']['w2'],dtype=np.float64)[:3],
                 np.asarray(model['network']['b2'],dtype=np.float64)[:3]]


def save_candidate(root,label,base,delta,radius):
    raw,receipt=edit.apply(base,np.asarray(delta).reshape(3,49),radius)
    folder=root/'candidates';folder.mkdir(exist_ok=True)
    name='candidates/'+label+'.private.json.gz';recipe='candidates/'+label+'.delta.f64le'
    with (root/name).open('xb') as stream:stream.write(raw)
    payload=np.asarray(delta,dtype='<f8').reshape(3,49).tobytes()
    with (root/recipe).open('xb') as stream:stream.write(payload)
    return raw,{'file':name,'identity':pin(raw),'recipe':{'file':recipe,'identity':pin(payload)},
        'saved_head':pin(head(raw).astype('<f8').tobytes()),'edit':receipt}


def read_candidate(root,entry,base,radius):
    raw=read_pinned(root,entry['file'],entry['identity'])
    recipe=read_pinned(root,entry['recipe']['file'],entry['recipe']['identity'])
    assert len(recipe)==147*8
    delta=np.frombuffer(recipe,dtype='<f8').reshape(3,49)
    reconstructed,receipt=edit.apply(base,delta,radius)
    assert reconstructed==raw and receipt==entry['edit']
    assert pin(head(raw).astype('<f8').tobytes())==entry['saved_head']
    return raw,delta


def timing(start,cpu):
    return {'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
