"""Inert exact-word comparisons and original owner array identities only."""
from fractions import Fraction
import hashlib
import struct
import numpy as np
from actor72_io import identity
from tba_contract import NAMES

_ARRAY_DIGESTS={}

def inert_digest(value):
    """Content Merkle fingerprint; memoization never changes value equality.

    It is an audit transport identifier, not an original model seal. Hashing
    equal content with different alias topology gives the same result. Each
    stored container/array is hashed once, so a reference never expands into
    a repeated recursive traversal. All scalar F64 words, including signed
    zero, remain exact.
    """
    active=set();memo={};count=0
    def walk(x,depth=0):
        nonlocal count
        count+=1
        if count>4_000_000 or depth>256:raise ValueError('Bounded saved Merkle graph4M/depth256')
        compound=type(x) in (dict,tuple,list,np.ndarray)
        token=id(x)
        if type(x) is np.ndarray and token in _ARRAY_DIGESTS and _ARRAY_DIGESTS[token][0] is x:return _ARRAY_DIGESTS[token][1]
        if compound:
            if token in active:raise ValueError('No saved graph cycles')
            if token in memo:return memo[token]
            active.add(token)
        h=hashlib.sha256(b'ndu.missing-text.audit.inert-merkle.v2\0')
        def put(tag,b):h.update(tag);h.update(len(b).to_bytes(8,'big'));h.update(b)
        if x is None:put(b'n',b'')
        elif type(x) is bool:put(b'b',bytes((x,)))
        elif type(x) is int:put(b'i',str(x).encode())
        elif type(x) is float:put(b'f',struct.pack('<d',x))
        elif type(x) is Fraction:put(b'r',(str(x.numerator)+'/'+str(x.denominator)).encode())
        elif type(x) is str:put(b's',x.encode())
        elif type(x) is bytes:put(b'y',x)
        elif isinstance(x,np.generic):put(b'g',x.dtype.str.encode());put(b'w',x.tobytes())
        elif type(x) is np.ndarray:
            put(b'a',x.dtype.str.encode());put(b'h',repr(x.shape).encode());put(b'w',x.tobytes())
        elif type(x) in (dict,tuple,list):
            put({dict:b'd',tuple:b't',list:b'l'}[type(x)],len(x).to_bytes(8,'big'))
            if type(x) is dict:
                for k,v in x.items():put(b'k',walk(k,depth+1));put(b'v',walk(v,depth+1))
            else:
                for v in x:put(b'v',walk(v,depth+1))
        else:raise TypeError('Unsupported inert value')
        result=h.digest()
        if compound:active.remove(token);memo[token]=result
        if type(x) is np.ndarray:_ARRAY_DIGESTS[token]=(x,result)
        return result
    return walk(value).hex()

def same(a,b):
    if type(a) is not type(b):return False
    if type(a) is np.ndarray:return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
    if isinstance(a,np.generic):return a.dtype==b.dtype and a.tobytes()==b.tobytes()
    if type(a) is float:return struct.pack('<d',a)==struct.pack('<d',b)
    if type(a) in (tuple,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    if type(a) is dict:return list(a)==list(b) and all(same(a[k],b[k]) for k in a)
    return a==b

def human(x):
    if type(x) is np.ndarray:return human(x.tolist())
    if isinstance(x,np.generic):return human(x.item())
    if type(x) is Fraction:return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if type(x) is bytes:return {'bytes_hex':x.hex(),'length':len(x)}
    if type(x) in (tuple,list):return [human(v) for v in x]
    if type(x) is dict:
        if all(type(k) is str for k in x):return {k:human(v) for k,v in x.items()}
        return [{'key':human(k),'value':human(v)} for k,v in x.items()]
    return x

def words(x):
    if x is None or type(x) in (str,bool,int):return x
    if type(x) is float:return {'f64_hex':x.hex(),'raw_le_hex':struct.pack('<d',x).hex()}
    if type(x) is Fraction:return human(x)
    if type(x) is bytes:return {'bytes_hex':x.hex(),'bytes':len(x)}
    if isinstance(x,np.generic):return {'dtype':x.dtype.str,'raw_hex':x.tobytes().hex()}
    if type(x) is np.ndarray:return {'dtype':x.dtype.str,'shape':list(x.shape),'raw_hex':x.tobytes().hex()}
    if type(x) is tuple:return {'tuple':[words(v) for v in x]}
    if type(x) is list:return {'list':[words(v) for v in x]}
    if type(x) is dict:return {'dict_items':[[words(k),words(v)] for k,v in x.items()]}
    raise TypeError('No executable/opaque restored values')

def equal_json(a,b):
    if type(a) is dict and type(b) is dict:return set(a)==set(b) and all(equal_json(a[k],b[k]) for k in a)
    if type(a) is list and type(b) is list:return len(a)==len(b) and all(equal_json(x,y) for x,y in zip(a,b))
    return same(a,b)

def seal(domain,items):
    h=hashlib.sha256(domain.encode('ascii')+b'\0')
    for name,a in items:
        if type(a) is not np.ndarray or a.dtype.str!='<f8':raise TypeError('Exact original F64 array')
        h.update(name.encode('ascii')+b'\0'+repr(a.shape).encode('ascii')+b'\0');h.update(a.tobytes())
    return h.hexdigest()

def arrays(owner):
    result={k:owner['input_weights'][k] for k in NAMES[:4]}
    for m in range(4):
        result['head_w'+str(m)]=owner['head_owner']['weights'][m]
        result['head_b'+str(m)]=owner['head_owner']['biases'][m]
    for k in ('body','adapter','driver_raw','actor_w','actor_b','actor_mass'):result[k]=owner[k]
    for k in ('gain','bias','mix'):result['initial_'+k]=owner['initial_weights'][k]
    for k in ('potentials','mix'):result['readout_'+k]=owner['readout_weights'][k]
    return {k:result[k] for k in NAMES}

def owner_identity(owner,profiles,check,label):
    a=arrays(owner)
    check(label+':23 F64 blocks',set(a)==set(NAMES) and sum(x.size for x in a.values())==829287 and all(x.dtype.str=='<f8' and bool(np.isfinite(x).all()) for x in a.values()))
    iw=owner['input_weights'];hw=owner['head_owner'];wi=owner['initial_weights'];rw=owner['readout_weights']
    check(label+':input seal',seal('natural400.input.weights.v1',((k,iw[k]) for k in NAMES[:4]))==iw['identity'])
    check(label+':head seal',seal('natural400.head.owner.v1',tuple((n,x) for m in range(4) for n,x in (('weight'+str(m),hw['weights'][m]),('bias'+str(m),hw['biases'][m]))))==hw['identity'])
    check(label+':initial seal',seal(profiles['initial_walsh_field.py']+'.owner:'+wi['mode'],((k,wi[k]) for k in ('gain','bias','mix')))==wi['identity'])
    check(label+':readout seal',seal(profiles['learned_mass_readout.py']+':owner',((k,rw[k]) for k in ('potentials','mix')))==rw['identity'])
    pref='natural400.adaptive-actor.core.owner.v1:'+iw['identity']+':'+hw['identity']+':'+wi['identity']+':'+rw['identity']
    check(label+':core seal',seal(pref,((k,owner[k]) for k in ('body','adapter','driver_raw','actor_w','actor_b','actor_mass')))==owner['identity'])
    return a
