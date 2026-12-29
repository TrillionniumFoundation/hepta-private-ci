"""Host-only exact v1 serializers; no numerical or encoder imports."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct

HEX = re.compile(r"[0-9a-f]{64}\Z")
IDENTITIES = ('source_manifest','environment_manifest','numerical_profile',
 'prior_qualification','owner_identity','encoder_model','encoder_environment',
 'encoder_return_and_conversion','visible_input_manifest')
NAMES = ('stem_w','stem_b','fusion_w','fusion_b','head_w0','head_b0',
 'head_w1','head_b1','head_w2','head_b2','head_w3','head_b3','body','adapter',
 'driver_raw','actor_w','actor_b','initial_gain','initial_bias','initial_mix',
 'readout_potentials','readout_mix')
SHAPES = ((4,4,768),(4,4),(5,20),(5,),(16448,16),(16448,),
 (3072,16),(3072,),(16000,16),(16000,),(12288,16),(12288,),
 (76,),(8,6),(2,5),(15,3),(3,),(8,49),(8,49),(8,),(8,8,49),(8,))
TAG = b'f64le-c:8-320-64-8:r16:EAB:d2:t16:reference:diagnostic\0'

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError('Duplicate JSON key')
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))

def descriptor(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def no_symlink(path):
    p=Path(path)
    if not p.is_absolute() or any(q.is_symlink() for q in (p,*p.parents)):
        raise ValueError('Absolute nonsymlink path')
    if any(x in ('.','..') for x in p.parts):raise ValueError('Canonical path')
    return p

def token(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def stable(path,cap):
    p=no_symlink(path)
    with p.open('rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError('Bounded single-link file')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError('Original changed')
    return raw

def checked(path,ref,cap):
    raw=stable(path,cap)
    if descriptor(raw)!={k:ref[k] for k in ('bytes','sha256')}:raise ValueError('Original identity differs: '+str(path))
    return raw

def write(path,raw):
    p=no_symlink(path);p.parent.mkdir(parents=True,exist_ok=True)
    if type(raw) is not bytes:raise TypeError('Actual bytes required')
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if stable(p,len(raw))!=raw:raise OSError('Complete write/readback mismatch')
    return descriptor(raw)

def digest(value):
    if type(value) is not str or not HEX.fullmatch(value):raise ValueError('SHA256 word')
    return bytes.fromhex(value)

def uint(value,width):
    if type(value) is not int or not 0<=value<1<<(8*width):raise ValueError('Unsigned bounded field')
    return value.to_bytes(width,'big')

def text(value,width=2):
    if type(value) is not str:raise TypeError('String field')
    raw=value.encode('utf8')
    if not raw or len(raw)>4096:raise ValueError('Bounded nonempty string')
    return uint(len(raw),width)+raw

def artifact(ref):
    if set(ref)!={'bytes','sha256'} or not 0<ref['bytes']<=64<<20:raise ValueError('Exact artifact descriptor')
    return uint(ref['bytes'],8)+digest(ref['sha256'])

def tensor(value):
    if set(value)!={'shape','artifact'} or not 1<=len(value['shape'])<=4:raise ValueError('Exact tensor descriptor')
    size=8
    for n in value['shape']:
        if type(n) is not int or n<=0:raise ValueError('Tensor extent')
        size*=n
    if size!=value['artifact']['bytes']:raise ValueError('Exact F64 byte count')
    return uint(len(value['shape']),1)+b''.join(uint(n,4) for n in value['shape'])+artifact(value['artifact'])

def request_body(metadata,identities,resources):
    if metadata['batch']!=2 or metadata['variant']!='learned22' or set(metadata['parameters'])!=set(NAMES):
        raise ValueError('Only exact learned22 N2 in original order')
    mode={'legacy_exact':0,'trainable_mixture':1}[metadata['initial_mode']]
    out=bytearray(b'hepta.ndu.research-worker.request.v1\0'+bytes((1,2,mode))+TAG)
    for name in IDENTITIES:out.extend(digest(identities[name]))
    out.extend(uint(22,1))
    for name,shape in zip(NAMES,SHAPES):
        item=metadata['parameters'][name]
        if tuple(item['shape'])!=shape:raise ValueError('Original parameter layout')
        out.extend(text(name,1));out.extend(tensor(item))
    packets=metadata['input_bindings']['visible_packets']
    if len(packets)!=2 or any(len(row)!=4 for row in packets):raise ValueError('2 x 4 TIAV')
    for row in packets:
        for ref in row:out.extend(artifact(ref))
    for name in ('embedding','missing','kernel_weight','kernel_bias','qualification_initial_fee'):
        out.extend(tensor(metadata['input_bindings'][name]))
    out.extend(artifact(metadata['input_bindings']['retained_leaf_diagnostic']))
    for name in ('wall_millis','cpu_millis','memory_bytes','retained_bytes'):out.extend(uint(resources[name],8))
    if len(out)>65536:raise ValueError('Bounded request')
    return bytes(out)

def invocation(body,ids):
    out=bytearray(b'hepta.ndu.research-worker.invocation.v1\0')
    for k in ('operation_id','cell_id','organ_id','tool_id','idempotency_key','host_scope','payload_kind'):
        if len(ids[k].encode())>256:raise ValueError('Stable ID bound')
        out.extend(text(ids[k]))
    out.extend(uint(ids['generation'],8));out.extend(uint(ids['deadline_ms'],8))
    out.extend(uint(len(body),4));out.extend(body)
    if len(out)>66560:raise ValueError('Invocation bound')
    return bytes(out)

def host_registration(row):
    # This file is passed by the trusted normal host launcher and hashed on its
    # actual argv; it is not supplied by the numerical request.
    out=bytearray(b'hepta.ndu.fixed-host-registration.v1\0')
    out.extend(b'RESEARCH_TIAV_F64_ONLY\0RETAINED_NDU_VJP\0')
    for k in ('tool_id','host_scope','payload_kind'):out.extend(text(row[k]))
    for k in ('source_manifest','environment_manifest','numerical_profile','prior_qualification','retained_leaf_origin'):
        out.extend(digest(row[k]))
    for k in ('python','entry','profile'):
        out.extend(text(row[k]['path']));out.extend(artifact(row[k]['artifact']))
    for k in ('cas_root','owned_runs'):out.extend(text(row[k]))
    if len(out)>65536:raise ValueError('Host registration cap')
    return bytes(out)
