"""Export deterministic bounded CPU readouts and score one four-step event from stdin."""
import argparse
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import struct
import sys

import numpy as np

from inputs import HERE,ARTIFACTS,N,check,cases,split,supplied
from solver import SLOT,HEADER_BYTES,D2,D4,exact_fixed,exact_local,locality

MAGIC=b'HCSNBDG1'
HEADER=struct.Struct('<8s8I32s32s')
PROFILES=tuple(ARTIFACTS)
METHODS=('fixed','hybrid','local')
RESULTS=HERE/'results'


def sha(raw):
    return sha256(raw).hexdigest()


def valid(x):
    a=np.asarray(x)
    check(a.dtype.kind in 'fiu' and a.shape==(4,32) and np.isfinite(a).all()
          and (abs(a.astype(float))<=1).all(),'expected finite 4 by 32 bounded event')
    check(np.isin(a[:,16:20],(0,1)).all() and (a[:,4:8]>=0).all() and
          (a[:,12:16]>=0).all() and (a[:,24:]>=0).all()
          and np.all((a[:,4:8]>0)|(a[:,:4]==0)),'mask, budget or confidence')
    a=a.astype('<f4')
    check(np.all((a[:,4:8]>0)|(a[:,:4]==0)),'underflowed confidence')
    return a


def layout(size,mode,radius,width,capacity,ids,head,records):
    check(len(records)<=capacity and records.dtype==SLOT,'slot input')
    data=np.zeros(capacity,SLOT)
    data[:len(records)]=records
    fixed=b'' if mode=='local' else np.asarray(head,'<f4').tobytes()
    payload=fixed+data.tobytes()
    meta=HEADER.pack(MAGIC,PROFILES.index(size),METHODS.index(mode),radius,
        width,capacity,len(records),len(ids),len(fixed),
        bytes.fromhex(ARTIFACTS[size]),sha256(payload).digest())
    return meta.ljust(HEADER_BYTES,b'\0')+payload


def export(size,key,destination,results=RESULTS):
    report=json.loads((results/(size+'.json')).read_bytes())
    pack=results/(size+'.npz')
    check(report['profile']==size and sha(pack.read_bytes())==report['archive'],'recipe identity')
    info=report['paths'][key]
    x=split(cases())['edits']
    with np.load(pack,allow_pickle=False) as a:
        idx=a[key+'_ids']
        slots=np.zeros(len(idx),SLOT)
        slots['centre']=x[idx].reshape(len(idx),128)
        slots['left']=a[key+'_left']
        slots['radius']=a[key+'_radii']
        head=a[info['fixed_trace']+'_head'] if info['mode']!='local' else None
        wire=layout(size,info['mode'],info['radius'],report['width'],info['capacity'],
                    a[key+'_fixed'],head,slots)
    check(sha(wire)==info['file_sha256'] and len(wire)==info['file_bytes'],'export mismatch')
    with destination.open('xb') as out:
        check(out.write(wire)==len(wire),'short write')
    return dict(profile=size,path=key,sha256=sha(wire),bytes=len(wire))


def rss_now():
    if not Path('/proc/self/status').exists():
        return None
    return next((int(line.split()[1])*1024 for line in Path('/proc/self/status').read_text().splitlines()
                 if line.startswith('VmRSS:')),None)


def mapped_rss(path):
    if not Path('/proc/self/smaps').exists():
        return None
    filename=str(path.resolve())
    matched=False
    total=0
    with Path('/proc/self/smaps').open() as f:
        for line in f:
            if '-' in line.split()[0] and line.split()[0][0] in '0123456789abcdef':
                matched=line.rstrip().endswith(' '+filename)
            elif matched and line.startswith('Rss:'):
                total+=int(line.split()[1])*1024
    return total


class Reader:
    """The mmap owns every additional serving coefficient and center."""
    def __init__(self,path,expected,model=None):
        self.path=Path(path)
        with self.path.open('rb') as f:
            size=os.fstat(f.fileno()).st_size
            check(HEADER_BYTES<=size<=HEADER_BYTES+8*2561*4+N*SLOT.itemsize,'file size')
            self.mapping=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
        try:
            self._open(expected,model)
        except Exception:
            self.close()
            raise

    def _open(self,expected,model):
        m=self.mapping
        self.sha256=sha(m)
        check(self.sha256==expected,'external digest')
        fields=HEADER.unpack_from(m)
        magic,p,meth,radius,width,cap,count,fcount,bodybytes,parent,body_digest=fields
        check(magic==MAGIC and p<len(PROFILES) and meth<len(METHODS) and
              not any(m[HEADER.size:HEADER_BYTES]),'header')
        self.profile=PROFILES[p]
        self.mode=METHODS[meth]
        self.radius=radius
        self.capacity=cap
        self.fixed_count=fcount
        self.count=count
        check(parent.hex()==ARTIFACTS[self.profile] and radius in (1,4)
              and width==(1025,2049,2561)[p] and count<=cap<=N and count+fcount<=N
              and (self.mode!='local' or fcount==0) and (self.mode!='fixed' or cap==0),
              'profile domain')
        check(bodybytes==(0 if self.mode=='local' else 8*width*4) and
              len(m)==HEADER_BYTES+bodybytes+SLOT.itemsize*cap and
              sha256(memoryview(m)[HEADER_BYTES:]).digest()==body_digest,'payload')
        self.model=supplied(self.profile) if model is None else model
        check(self.model.preset==self.profile and self.model.d+1==width,'profile selection')
        self.base=self.model.head[20:28]
        self.head=self.base if not bodybytes else np.ndarray((8,width),'<f4',buffer=m,offset=HEADER_BYTES)
        self.records=np.ndarray(count,SLOT,buffer=m,offset=HEADER_BYTES+bodybytes)
        check(not any(m[HEADER_BYTES+bodybytes+SLOT.itemsize*count:]),'nonzero unused slots')
        self._validate()

    def _validate(self):
        check(np.isfinite(self.head).all(),'head')
        exact=exact_fixed(self.head,self.base)*D2
        if self.mode=='hybrid':
            check(exact<=(self.radius**2*4-1)*(D4//4),'reserved subbudget')
        for i,record in enumerate(self.records):
            c=record['centre']
            valid(c.reshape(4,32))
            v=record['left']
            r=float(record['radius'])
            z=c.astype(float)
            check(np.isfinite(v).all() and 0<r<=np.sqrt(1+z@z)/16+1e-12,'support')
            d=np.linalg.norm(self.records['centre'][:i]-z,axis=1)
            check((d>r+self.records['radius'][:i]).all(),'overlapping supports')
            s=exact_local(c,v)
            check(s<=D4,'slot norm')
            exact+=s
        check(exact<=self.radius*self.radius*D4,'cumulative norm')
        self.norm=(exact/D4)**.5

    def score(self,history,keys):
        check(history.shape==(len(keys),4,32) and keys.shape[1]==self.head.shape[1],'batch shape')
        return keys@self.head.T+locality(self.records,history)

    def predict(self,history):
        x=valid(history)[None]
        h=self.model.run(x)[0][:,-1].copy()
        values=self.score(x,h)[0]
        return dict(profile=self.profile,mode=self.mode,ACT=values[:4].tolist(),
                    LEARN=values[4:].tolist(),authority='DENY_ALL',actions=0)

    def memory(self):
        return dict(file_bytes=len(self.mapping),map_rss=mapped_rss(self.path),process_rss=rss_now(),
                    page_bytes=mmap.PAGESIZE,occupied=self.count,capacity=self.capacity)

    def close(self):
        self.records=None
        self.head=None
        self.mapping.close()

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    e=sub.add_parser('export')
    e.add_argument('profile',choices=PROFILES)
    e.add_argument('candidate')
    e.add_argument('file',type=Path)
    for command in ('read','inspect'):
        a=sub.add_parser(command)
        a.add_argument('file',type=Path)
        a.add_argument('--sha256',required=True)
    sample=sub.add_parser('example')
    sample.add_argument('index',type=int)
    args=p.parse_args()
    if args.command=='example':
        check(0<=args.index<N,'request index')
        reply=cases()[args.index].tolist()
    elif args.command=='export':
        reply=export(args.profile,args.candidate,args.file)
    else:
        with Reader(args.file,args.sha256) as r:
            if args.command=='inspect':
                reply=dict(mode=r.mode,profile=r.profile,norm=r.norm,radius=r.radius,memory=r.memory(),
                           fixed_count=r.fixed_count)
            else:
                data=sys.stdin.buffer.read(65537)
                check(len(data)<=65536,'input too long')
                reply=r.predict(json.loads(data))
    print(json.dumps(reply,allow_nan=False,sort_keys=True))


if __name__=='__main__':
    main()
