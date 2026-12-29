"""Use the existing Q24 encoder without constructing its former task weights."""
import csv
from hashlib import sha256
from importlib.util import spec_from_file_location,module_from_spec
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
from tools.hcsn.interior_20261228.consume import metadata,replace,CATEGORY,TEST
from tools.hcsn.intent77_20261228.field import features,fetch,dig,basis,require
from research.hcsn_route_20261228.fusion import original,memory_reader,memory_codes,boundary,LEX

D,Q24,SIZE=1024,1<<24,'0.1B'
PLAN='3ad8a0dd7d0f3a6d54b8a259afcdaf687b98d110c8ff3f52eef27c245e7c186c'
SOURCES={'joint':'cb67ee469a11c1ec806296c06bfc3d70409d9eb40aaf6d40dab5aab27f9d402e',
         'control':'18ec0a0557bed8d7bee4224f5f343a018e4823a8341e8a990bba1895801e4cdd'}
INPUTS='b405b98dced127a3a9dae186e3b6baaa2eb93dd7e8d128a053d82ffcabadeb86'
POINTS=(0,240,480,720,960,964,966,968)
FULL=(0,240,480)
UNIT=np.sqrt(D/6.)
CERT=np.sqrt(D+3*256)/(2*(Q24//8)*UNIT)


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def scripts(*names):
    return {k:sha(Path(__file__).with_name(k+'.py')) for k in names}


def modules(args):
    require(sha(args.report/'PLAN.md')==PLAN,'protocol')
    output=[]
    for key,pin in SOURCES.items():
        p=args.joint/(key+'.py')
        require(sha(p)==pin,'upstream '+key)
        spec=spec_from_file_location(key,p)
        m=module_from_spec(spec)
        sys.modules[key]=m
        spec.loader.exec_module(m)
        output.append(m)
    return tuple(output)


def cases(folder):
    data=csv.reader(io.StringIO(fetch(folder/'test.csv',TEST).decode('utf-8-sig')))
    require(next(data)[0].lower()=='text','header')
    x=features([row[0] for row in data])
    require(dig(x)==INPUTS,'frozen features')
    return x


def generator(x,ctrl,n,alternate=False):
    i=np.arange(n)
    rng=np.random.default_rng(4219+int(alternate))
    a,b=(rng.integers(-16,17,size=(n,k),dtype=np.int32) for k in [12,23])
    a[:,0]=b[:,0]=16
    words=(i*(43 if alternate else 17)+int(alternate)*61)%733
    keys=(i*(29 if alternate else 19)+int(alternate)*35)%80
    q=ctrl.reshape(-1,32)[(i+int(alternate)*17)%32]
    return x[:n,1:74].astype(np.int32),a,b,words,keys,q


def codec(module,c):
    class Projection(module.Joint):
        # Inherit the encoder and controller exactly. This object owns no model.
        def __init__(self):
            self.d=D
            self.unit=UNIT
            self.keys=c[:,885:965].copy()
            self.ctrl=c[:,965:997].copy()
            self.max_error=0
            self.error_bound=np.sqrt((D+3*256)/4.)*(32/UNIT)+.5
            self.source=SimpleNamespace(
                memory=(np.sqrt(D)/8)*(c[:,4:8].sum(axis=1)[None,:]+np.sqrt(12)*c[:,40:773].T),
                matrices=[c[:,a:b].copy() for a,b in [(773,848),(848,861),(861,885)]])
            self.peak=0.
            self.c=c

        def unpack_packet(self,packet):
            require(0<len(packet)<=192,'tile')
            h,q=self.decode(packet)
            clear=packet.copy()
            clear[:,:256]&=-2
            a=clear/(UNIT*(Q24//8))@self.c
            slot=a[:,885:965]
            ids=np.argmax(slot,axis=1)
            old=a[:,40:773]/np.sqrt(.75)
            lex=np.argmax(old,axis=1)
            raw=[np.sqrt(75)*a[:,774:847],16*np.sqrt(13)*a[:,848:860],
                 16*np.sqrt(24)*a[:,861:884]]
            x,u,v=[np.rint(source).astype(np.int32) for source in raw]
            require(np.all((x>=0)&(x<=1)) and np.all(abs(u)<=16) and np.all(abs(v)<=16)
                    and np.all(u[:,0]==16) and np.all(v[:,0]==16),'component')
            err=max(float(np.abs(source-arr).max())/scale for source,arr,scale in zip(
                raw,(x,u,v),(np.sqrt(75),16*np.sqrt(13),16*np.sqrt(24))))
            err=max(err,float(abs(slot-np.eye(80)[ids]).max()),
                    float(abs(old-np.eye(733)[lex]).max())*np.sqrt(.75))
            require(err<=CERT+1.e-10,'one-hot or integer coordinate')
            self.peak=max(self.peak,err)
            values=x,u,v,lex,ids,q
            require(np.array_equal(packet,self.synthesize(*values)),'canonical packet')
            return values,h
    return Projection()
