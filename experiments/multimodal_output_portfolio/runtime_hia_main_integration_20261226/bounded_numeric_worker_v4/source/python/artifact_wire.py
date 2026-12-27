"""Strict finite transport formats. Stdlib only; this module runs no model."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct

REQUEST=b'hepta.ndu.research-worker.request.v1\0'
INVOCATION=b'hepta.ndu.research-worker.invocation.v1\0'
TAGS=b'f64le-c:8-320-64-8:r16:EAB:d2:t16:reference:diagnostic\0'
LEAF=b'hepta.ndu.retained-leaves.v1\0'
RETURN=b'hepta.ndu.worker-return.v1\0'
BLOCKS=(('stem_w',(4,4,768)),('stem_b',(4,4)),('fusion_w',(5,20)),('fusion_b',(5,)),
 ('head_w0',(16448,16)),('head_b0',(16448,)),('head_w1',(3072,16)),('head_b1',(3072,)),
 ('head_w2',(16000,16)),('head_b2',(16000,)),('head_w3',(12288,16)),('head_b3',(12288,)),
 ('body',(76,)),('adapter',(8,6)),('driver_raw',(2,5)),('actor_w',(15,3)),('actor_b',(3,)),
 ('initial_gain',(8,49)),('initial_bias',(8,49)),('initial_mix',(8,)),
 ('readout_potentials',(8,8,49)),('readout_mix',(8,)))
IDENTITIES=('source_manifest','environment_manifest','numerical_profile','prior_qualification',
 'owner_identity','encoder_model','encoder_environment','encoder_return_and_conversion','visible_input_manifest')
IDS=('operation_id','cell_id','organ_id','tool_id','idempotency_key','host_scope','payload_kind')
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def parse_json(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError('Duplicate JSON key')
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
def token(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def no_symlink(path):
    path=Path(path)
    if not path.is_absolute() or any(x in ('.','..') for x in path.parts):raise ValueError('Absolute component path')
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Symlink path')
    return path
def stable(path,cap):
    path=no_symlink(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError('Bounded single-link file')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError('File changed')
    return raw
def descriptor(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def array_domain(raw,shape,*,domain='finite',policy_raw=None):
    """Validate saved F64 words without changing any byte or recomputing log.

    The sole nonfinite result domain is log_policy: -inf iff the paired actual
    policy word equals zero. NaN, +inf and every other array's inf are refused.
    This is a domain/paired-mask check, not a new numerical log evaluation.
    """
    if (type(raw) is not bytes or type(shape) not in (tuple,list)
        or any(type(n) is not int or n<0 for n in shape)
        or len(raw)!=8*math.prod(shape)):
        raise ValueError('Exact F64 array words and shape')
    result={'domain':domain,'nonfinite_words':0,'raw_words_unchanged':True}
    if domain=='finite':
        if policy_raw is not None:raise ValueError('Finite domain has no policy pair')
        if any(not math.isfinite(x) for (x,) in struct.iter_unpack('<d',raw)):
            raise ValueError('Finite result array required')
    elif domain=='log_policy':
        if type(policy_raw) is not bytes or len(policy_raw)!=len(raw):
            raise ValueError('Actual same-shape policy words required')
        zeros=0
        for (x,),(p,) in zip(struct.iter_unpack('<d',raw),struct.iter_unpack('<d',policy_raw)):
            if not math.isfinite(p) or not 0<=p<=1:
                raise ValueError('Finite probability policy word required')
            if math.isnan(x) or x==math.inf:
                raise ValueError('NaN/+inf log_policy is invalid')
            if (x==-math.inf)!=(p==0):
                raise ValueError('Log-policy -inf must match exactly the zero-policy mask')
            zeros+=int(p==0)
        result.update(nonfinite_words=zeros,negative_infinity_words=zeros,
            policy_zero_words=zeros,paired_policy=descriptor(policy_raw),
            paired_policy_shape=list(shape),logarithm_recomputed=False)
    else:raise ValueError('Explicit result-array domain required')
    return result
def checked(path,ref,cap):
    if type(ref) is not dict or set(ref)!={'bytes','sha256'} or type(ref['bytes']) is not int:raise ValueError('Exact artifact reference')
    raw=stable(path,cap)
    if descriptor(raw)!=ref:raise ValueError('Actual artifact differs')
    return raw
def put(path,raw):
    path=Path(path);no_symlink(path.parent)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError('Nonprogressing write')
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if stable(path,len(raw))!=raw:raise OSError('Complete original readback differs')
    return descriptor(raw)
def path_below(root,name):
    if type(name) is not str or not name or len(name)>240 or name.startswith('/') or any(x in ('','.','..') for x in name.split('/')):
        raise ValueError('Canonical relative file name')
    if any(not (c.isascii() and (c.isalnum() or c in '._-/')) for c in name):raise ValueError('File-name alphabet')
    return no_symlink(Path(root)/name)
class Cursor:
    def __init__(self,raw):self.raw=raw;self.at=0
    def take(self,n):
        if type(n) is not int or n<0 or self.at+n>len(self.raw):raise ValueError('Truncated wire value')
        value=self.raw[self.at:self.at+n];self.at+=n;return value
    def literal(self,x):
        if self.take(len(x))!=x:raise ValueError('Wire tag differs')
    def u8(self):return self.take(1)[0]
    def u16(self):return int.from_bytes(self.take(2),'big')
    def u32(self):return int.from_bytes(self.take(4),'big')
    def u64(self):return int.from_bytes(self.take(8),'big')
    def digest(self):
        x=self.take(32)
        if x==bytes(32):raise ValueError('Zero identity')
        return x.hex()
    def text(self,n):return self.take(n).decode('utf8')
    def artifact(self):
        n=self.u64();h=self.digest()
        if not 0<n<=64<<20:raise ValueError('Artifact bound')
        return {'bytes':n,'sha256':h}
    def tensor(self,shape):
        n=self.u8()
        if n!=len(shape):raise ValueError('Tensor rank')
        actual=tuple(self.u32() for _ in range(n));a=self.artifact()
        if actual!=shape or a['bytes']!=8*math.prod(shape):raise ValueError('Tensor shape and full word count')
        return {'shape':list(shape),'artifact':a}
    def end(self):
        if self.at!=len(self.raw):raise ValueError('Trailing wire bytes')
def decode(raw):
    if type(raw) is not bytes or len(raw)>66560:raise ValueError('Invocation bound')
    c=Cursor(raw);c.literal(INVOCATION);v={}
    for name in IDS:
        n=c.u16()
        if not 0<n<=256:raise ValueError('Bounded ID')
        v[name]=c.text(n)
    v['generation']=c.u64();v['deadline_ms']=c.u64()
    if v['generation']==0 or v['deadline_ms']==0:raise ValueError('Positive generation/deadline')
    size=c.u32()
    if size>65536:raise ValueError('Body bound')
    body=c.take(size);c.end();v['request_sha256']=hashlib.sha256(body).hexdigest();v['payload_sha256']=hashlib.sha256(raw).hexdigest()
    c=Cursor(body);c.literal(REQUEST)
    if c.u8()!=1 or c.u8()!=2:raise ValueError('This worker is learned22 N2 only')
    mode=c.u8()
    if mode not in (0,1):raise ValueError('Initial mode')
    v['initial_mode']=('legacy_exact','trainable_mixture')[mode];v['batch']=2;c.literal(TAGS)
    v.update((k,c.digest()) for k in IDENTITIES)
    if c.u8()!=22:raise ValueError('Twenty-two parameter blocks')
    v['parameters']={}
    for name,shape in BLOCKS:
        n=c.u8()
        if n!=len(name) or c.text(n)!=name:raise ValueError('Parameter order')
        v['parameters'][name]=c.tensor(shape)
    v['visible_packets']=[[c.artifact() for _ in range(4)] for _ in range(2)]
    for name,shape in (('embedding',(2,4,768)),('missing',(2,4)),('kernel_weight',(15,2)),('kernel_bias',(2,)),('qualification_initial_fee',(2,))):
        v[name]=c.tensor(shape)
    v['retained_leaf_diagnostic']=c.artifact()
    v['resources']={k:c.u64() for k in ('wall_millis','cpu_millis','memory_bytes','retained_bytes')};c.end()
    r=v['resources']
    if not (0<r['cpu_millis']<=r['wall_millis']<=900000 and 0<r['memory_bytes']<=4<<30 and 0<r['retained_bytes']<=6<<30):raise ValueError('Original request bounds')
    return v
def paths():
    branch=((1,-1),(1,1),(2,-1),(2,1))
    return ((),)+tuple((b,) for b in branch)+tuple((b,d) for b in branch for d in branch)
def decode_leaves(raw):
    if len(raw)>4096:raise ValueError('Leaf bound')
    c=Cursor(raw);c.literal(LEAF)
    if (c.u8(),c.u8(),c.u8())!=(2,21,1):raise ValueError('One fresh-base continuous anchor at all 21 paths')
    origin=c.digest();rows=[]
    for path in paths():
        if c.u8()!=len(path):raise ValueError('Path depth')
        for action,sign in path:
            if (c.u8(),c.u8())!=(action,int(sign>0)):raise ValueError('Path order')
        gross=c.take(16);moment=c.take(16)
        gv=struct.unpack('<2d',gross);mv=struct.unpack('<2d',moment)
        if any(not math.isfinite(x) or not 0<=x<=1 for x in gv) or any(not math.isfinite(x) or x<=0 for x in mv):raise ValueError('G/M domain')
        rows.append({'path':path,'gross':gross,'moments':moment})
    c.end();return {'origin':origin,'rows':rows,'word_count':84,'extension':'integration_math.make_extension-STRENGTH-2^-6','anchor':'one_fresh_requested_tree'}
def load_inputs(root,request):
    raw={};total=0
    def add(ref):
        nonlocal total
        h=ref['sha256']
        if h not in raw:
            total+=ref['bytes']
            if total>512<<20:raise ValueError('Aggregate input cap')
            raw[h]=checked(Path(root)/(h+'.blob'),ref,64<<20)
        if descriptor(raw[h])!=ref:raise ValueError('Alias descriptor mismatch')
        return raw[h]
    tensors=dict(request['parameters'])
    tensors.update((k,request[k]) for k in ('embedding','missing','kernel_weight','kernel_bias','qualification_initial_fee'))
    words=0
    for name,t in tensors.items():
        b=add(t['artifact'])
        if len(b)!=8*math.prod(t['shape']):raise ValueError('Complete tensor bytes')
        for (x,) in struct.iter_unpack('<d',b):
            if not math.isfinite(x):raise ValueError('Nonfinite tensor word: '+name)
            words+=1
    packets=[[add(ref) for ref in row] for row in request['visible_packets']]
    leaf=decode_leaves(add(request['retained_leaf_diagnostic']))
    return {'bodies':raw,'packets':packets,'leaves':leaf,'tensor_words':words,'bytes':total,'unique_artifacts':len(raw)}
def return_index(request,mode,files):
    out=bytearray(RETURN);out.extend((0 if mode=='inspect' else 1,1));op=request['operation_id'].encode()
    out.extend(len(op).to_bytes(2,'big'));out.extend(op);out.extend(request['generation'].to_bytes(8,'big'))
    out.extend(bytes.fromhex(request['request_sha256']));out.extend(bytes.fromhex(request['payload_sha256']))
    out.extend(len(files).to_bytes(4,'big'))
    for name,ref in sorted(files.items()):
        b=name.encode();out.extend(len(b).to_bytes(2,'big'));out.extend(b);out.extend(ref['bytes'].to_bytes(8,'big'));out.extend(bytes.fromhex(ref['sha256']))
    return bytes(out)
