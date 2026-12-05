"""Complete prespecified target map; no forward, holdout or policy selection feedback."""
from array import array
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import copy
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
PRIMARY=Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')
CERT=Path('/home/qian-qi/.local/state/wsp-train64-joint-certificate-20261205-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
DELTA,EPSILON=F(1,2**20),F(1,2**35)
ALLOW=set(range(4128,4272))|{4320,4321,4322}
CAP,RESERVE=128*1024**2,16*1024**2
PINS={}; CHECKS=Counter()


def check(ok,name):
    if not ok:raise AssertionError(name)
    CHECKS[name]+=1


def sha(raw):return hashlib.sha256(raw).hexdigest()


def read(path):
    name=str(path);check(name in PINS,'declared_input')
    raw=Path(name).read_bytes();p=PINS[name]
    check(len(raw)==p['bytes'] and sha(raw)==p['sha256'],'input_identity')
    return raw


def doc(path):return json.loads(read(path))


def save(name,value,compressed=False,final=False):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if compressed:raw=gzip.compress(raw,compresslevel=4,mtime=0)
    used=sum(p.stat().st_size for p in (HERE/'output').iterdir() if p.is_file())
    check(used+len(raw)<=(CAP if final else CAP-RESERVE),'evidence_cap')
    check(shutil.disk_usage(HERE).free>=len(raw)+64*1024**2,'filesystem_reserve')
    path=HERE/'output'/name
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def finite_words(encoded,n):
    raw=bytes.fromhex(encoded);check(len(raw)==8*n,'word_count')
    words=struct.unpack('<'+'d'*n,raw)
    check(all(math.isfinite(x) for x in words),'finite_native_words')
    return words


def common_integers(values):
    exponent=max(x.as_integer_ratio()[1].bit_length()-1 for x in values)
    result=[]
    for x in values:
        n,d=x.as_integer_ratio();result.append(n<<(exponent-(d.bit_length()-1)))
    return result,exponent


def q_values(model):
    return [x for a in range(3) for x in model['network']['w2'][a]+[model['network']['b2'][a]]]


def network_words(model):
    n=model['network']
    check(len(n['w1'])==48 and all(len(r)==85 for r in n['w1']) and len(n['b1'])==48,'encoder_shape')
    check(len(n['w2'])==4 and all(len(r)==48 for r in n['w2']) and len(n['b2'])==4,'head_shape')
    words=[x for r in n['w1'] for x in r]+n['b1']+[x for r in n['w2'] for x in r]+n['b2']
    check(len(words)==4324 and all(math.isfinite(x) and abs(x)<=1e6 for x in words),'model_admission')
    return [struct.pack('<d',x) for x in words]


def float_down(numerator,exponent):
    q=F(numerator,1<<exponent);value=float(q)
    if F.from_float(value)>q:value=math.nextafter(value,-math.inf)
    check(F.from_float(value)<=q,'directed_RHS')
    return value


def plain(value):
    if isinstance(value,dict):return {str(k):plain(v) for k,v in value.items()}
    if hasattr(value,'tolist'):return plain(value.tolist())
    if isinstance(value,(list,tuple)):return [plain(x) for x in value]
    if isinstance(value,float) and not math.isfinite(value):return {'nonfinite':repr(value)}
    return value

