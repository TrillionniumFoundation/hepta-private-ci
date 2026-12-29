"""Paired causal comparison on fixed disjoint excerpt windows and full excerpts."""
import ctypes as C
from pathlib import Path
from collections import defaultdict
import json,math,sys,tempfile,time,resource
import numpy as np
from ..byte_memory_20261229.read import (
    sha256,source,reference,chunk,static,NAMES,LAGS,score,need)
from ..analytic_q42_20261229.evaluate import build

DOC=Path(__file__).resolve().parents[3]/'research/hcsn_byte_panel_20261229'
NAMES5=(*NAMES,'hia')
Q=1<<24


def fingerprint(b):
    return sha256(b).hexdigest()


class Core:
    def __init__(self,folder,weights):
        lib,self.receipt=build(Path(__file__).with_name('event.hepta'),Path(folder)/'event.so')
        self.fn=lib.hit
        self.fn.argtypes=(C.c_uint64,C.c_uint64)
        self.fn.restype=C.c_uint64
        a=np.array([[round(Q*2.**(-i/m)) for m in (256,32)] for i in range(385)],dtype='<u4')
        with weights.open('xb') as f:f.write(a.tobytes())
        w=weights.read_bytes()
        self.weights=fingerprint(w)
        self.rows=np.frombuffer(w,dtype='<u4').reshape(385,2).tolist()
        self.n=[0,0]
        self.peak=0

    def apply(self,p,lag,spike):
        need(0<=lag<385 and spike in (0,1),'time or event')
        beta,alpha=self.rows[lag]
        b,a=divmod(p,2*Q)
        need(0<=b<=385*Q and 0<=a<=Q and 0<=beta<=Q and 0<=alpha<=Q,'domain')
        result=self.fn(p,4*Q*beta+2*alpha+spike)
        def nearest(x):
            k,r=divmod(x,Q)
            return k+(2*r>=Q)
        ready=Q-nearest((Q-a)*alpha)
        expect=(nearest(b*beta)+spike*ready,(ready+spike)//(1+spike))
        need(divmod(result,2*Q)==expect,'HIA disagreement')
        self.n[spike]+=1
        self.peak=max(self.peak,expect[0])
        return result


def fixed(tab,core,seq,skip):
    rows=defaultdict(dict)
    losses=[]
    for j in range(len(seq)-1):
        past=seq[max(0,j-6):j]
        x=seq[j]
        for k in range(2,len(past)+1):
            d=rows[past[-k:]]
            t,p=d.get(x,(j,Q))
            d[x]=(j,core.apply(p,j-t,1))
        if j<skip:continue
        ctx=(past+bytes([x]))[-6:]
        mass={}
        for k in range(len(ctx),1,-1):
            d=rows.get(ctx[-k:])
            if not d:continue
            for w,(t,p) in d.items():
                mass[w]=core.apply(p,j-t,0)//(2*Q)
            break
        y=seq[j+1]
        prior=static(tab,ctx,y)
        if mass:
            alpha=Q*(2**(6-k))
            prior=(alpha*prior+mass.get(y,0))/(alpha+sum(mass.values()))
        losses.append(-math.log(prior))
    return np.array(losses)


def run_one(tab,core,body,prefix,err):
    continuous=chunk(tab,body,prefix)
    integer=fixed(tab,core,prefix+body,len(prefix))
    dx=abs(integer-continuous[:,1])
    err['max']=max(float(dx.max()),err['max'])
    err['n']+=len(dx)
    err['sum']+=float(dx.sum())
    return np.column_stack([continuous,integer])


def metric(v):
    return dict(zip(NAMES5,map(float,v)))


def run(base,folder,out):
    start=time.monotonic()
    out.mkdir(exist_ok=False)
    original=source(base,11)[:8]
    tab=reference(original)
    files=json.loads((DOC/'LOCK.json').read_text())['titles']
    records={}
    err=dict(n=0,max=0.,sum=0.)
    with tempfile.TemporaryDirectory() as d:
        h=Core(d,out/'q24.bin')
        for entry in files:
            key='pg'+entry['path'].split('_pg')[-1]
            if key=='pg11.txt': continue
            text=(folder/key).read_bytes()
            need(len(text)==entry['size'] and __import__('hashlib').sha1(
                  b'blob %d'%len(text)+b'\x00'+text).hexdigest()==entry['sha'],'identity')
            full=np.vstack([run_one(tab,h,text[i:i+257],b'',err) for i in range(0,len(text)-1,256)])
            need(len(full)==len(text)-1,'tail')
            bg=[]
            for a,b in zip(text,text[1:]):
                v,n,_=tab.get(bytes([a]),({},0,0))
                bg.append(-math.log((v.get(b,0)+.1)/(n+25.6)))
            blocks=[text[i:i+385] for i in range(0,len(text)-384,385)]
            need(len(blocks)>=2,'length')
            lags={str(t):[] for t in LAGS}
            for i,b in enumerate(blocks):
                arr=np.stack([run_one(tab,h,b[64:],pref,err)
                        for pref in (b[:64],blocks[i-1][:64],b'')])
                for t in LAGS:
                    lags[str(t)].append(arr[:,t:t+64,:].mean(axis=1).tolist())
            name=key[:-4]+'.json'
            (out/name).write_text(json.dumps(lags,separators=(',',':'),allow_nan=False)+'\n')
            records[key]=dict(n=len(full),windows=len(blocks),digest=fingerprint(text),bigram=float(np.mean(bg)),
                match=sum(any(b in s for s in original) for b in blocks),mean=metric(full.mean(0)),
                cases=name,case_hash=fingerprint((out/name).read_bytes()))
    need(len(records)==13,'corpus')
    return dict(files=records,core=h.receipt,q24_sha=h.weights,peaks=h.peak,queries=h.n[0],events=h.n[1],
                delta=err,seconds=time.monotonic()-start,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    base,folder,out=map(Path,sys.argv[1:])
    r=run(base,folder,out)
    (out/'RECORDS.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    print(r['delta'],r['seconds'])
