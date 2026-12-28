"""Finite scalar format and alias qualification; no model or Store execution."""
from pathlib import Path
import hashlib,importlib.util,json,os,resource,signal,struct,traceback
OUT=Path('/workspace/scratch/29c21622cfa1/root_joint_dense_qualification_v1')
SRC=OUT.parent/'ndu_joint_raw_gain_v1r1'
SHA='a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4'
signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.alarm(15)
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,)*2)
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
checks=[];error=None
def require(c,n):
    if not c:raise AssertionError(n)
    checks.append(n)
try:
    b=(SRC/'SOURCE_MANIFEST.json').read_bytes()
    require(hashlib.sha256(b).hexdigest()==SHA,'frozen source manifest')
    for n,p in json.loads(b)['files'].items():
        raw=(SRC/n).read_bytes()
        if (len(raw),hashlib.sha256(raw).hexdigest())!=(p['bytes'],p['sha256']):raise ValueError(n)
    spec=importlib.util.spec_from_file_location('dense_format',SRC/'source/gain_dense.py')
    d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
    ints=tuple([-(1<<63),(1<<63)-1,0,1]*16)
    raw=b''.join(x.to_bytes(8,'little',signed=True) for x in ints)
    require(d.pack(ints,'i64-le')==raw,'signed int64 endpoints order and bytes')
    require(d.unpack('i64-le',64,raw)==ints,'all signed words restored')
    words=['0000000000000000','0000000000000080','000000000000f03f','010000000000f87f']*16
    fraw=b''.join(bytes.fromhex(x) for x in words)
    floats=tuple(struct.unpack('<d',bytes.fromhex(x))[0] for x in words)
    require(d.pack(floats,'f64-le')==fraw,'positive zero negative zero one NaN payload exact words')
    require(b''.join(struct.pack('<d',x) for x in d.unpack('f64-le',64,fraw))==fraw,'float words restored')
    require(d.compare_original(floats,'f64-le',fraw)['passed'],'full original float comparison')
    key=d.key_of('i64-le',64,raw)
    catalog={key:{'kind':'i64-le','count':64,'raw':{'handle':'fixed'}}}
    def load_raw(p):
        if p!={'handle':'fixed'}:raise ValueError('Unexpected raw descriptor')
        return raw
    a={d.MARKER:key,'instance':0};b={d.MARKER:key,'instance':1}
    instances=[{'instance':0,'key':key},{'instance':1,'key':key}]
    graph={'a':a,'alias':a,'distinct':b,'nested':[a,b]}
    x,report=d.expand_inert(graph,catalog,load_raw,instances)
    require(x['a'] is x['alias'] is x['nested'][0],'shared tuple instance preserved')
    require(x['a']==x['distinct'] and x['a'] is not x['distinct'] and x['distinct'] is x['nested'][1],'equal content distinct instances preserved')
    require(report['instances']==2 and report['expanded_scalar_words']==128,'all expanded words counted')
    rejected=False
    try:d.expand_inert([a,dict(a)],catalog,load_raw,[instances[0]])
    except ValueError:rejected=True
    require(rejected,'distinct marker nodes cannot share one instance')
    require(d.kind(tuple([True]*64)) is None and d.kind(tuple([1<<63]*64)) is None and d.kind(tuple([1,1.0]*32)) is None,'bool overflow mixed tuple rejected')
except BaseException as e:error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
result={'schema':'ndu.root-dense-format.qualification.v1','passed':error is None,'checks':checks,'error':error,'source_manifest_sha256':SHA,'model_forward_gradient_FD_calls':0,'scope':'finite scalar words and inert aliases; not full Store or scientific matrix'}
body=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
with (OUT/'RESULT.json').open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
print(json.dumps({'passed':error is None,'checks':len(checks),'result_sha256':hashlib.sha256(body).hexdigest()}),flush=True)
os._exit(0 if error is None else 1)
