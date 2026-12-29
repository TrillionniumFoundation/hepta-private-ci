"""Prefix-locked source and candidate library for UCI 374."""
from collections import deque
import csv
from datetime import datetime,timedelta
from hashlib import sha1,sha256
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_matched_20261229'
PM=HERE.parent/'learn_pm_20261229'
sys.path.insert(0,str(PM))
from pm import (check,np,sha,transform,clamp,HEADER,LEADS,STRIDE,EXPERTS,cap,
                hints,blend,Increment,Credit,cache_model,PARENT,HIA,SCALE,row,Q,centered)

PLAN='16c25bda5a7e960b87e9e90fad9c044d76e75f8d51c2ec936dff8b9f2fac5642'
SOURCES='bd5efce739de13f2774aa54afb79eb325cf63221755c8b2f16b7bb9f41237fe6'
FORMULAS='c0583ce7da0c769e1c3ec9cf47c569bc04c9bea8af6ce9622e4a1f46a35d437e'
FIELDS=('Appliances','T1','RH_1','T2','RH_2','T_out','RH_out')
DAY=144
WEEK=1008
WINDOW=4*WEEK
N=628
END=WINDOW+STRIDE*(N-1)+max(LEADS)
ARMS=('cheap','last','chunk','continuous')
CREDIT=('equal','frozen','misroute','opposite','hedge','analytic','diag','native')
LOW=('old','frames','combined')
HIDDEN=tuple('hidden_'+k for k in ARMS)
MIX=tuple('mix_'+k for k in ARMS)
METHODS=('last_value','mean144')+EXPERTS[2:]+CREDIT+LOW+HIDDEN+ARMS+('same_reset',)+MIX
# mu, s, 10 raw candidates, 12 weights, 16 common features, 4x8 branch features,
# 4 scaling factors, 4 innovations, unclipped joint base, then all predictions.
OFFSET=81
RECORD=(3,OFFSET+len(METHODS))
LAGS=np.array([0,1,2,3,143,144,1007,1008])


def anchor(j):
    return j%32==31


def inspect_files(folder):
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN and sha((PM/'pm.py').read_bytes())==FORMULAS,'protocol')
    meta=(OUT/'SOURCES.json').read_bytes()
    check(sha(meta)==SOURCES,'sources')
    files=[]
    for i,v in enumerate(json.loads(meta)['mirrors']):
        b=(folder/f'{i}.csv').read_bytes()
        check(len(b)==v['bytes'] and sha(b)==v['sha256'] and
              sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==v['sha'],'identity')
        files.append(b)
    check(len(files)==2 and files[0].replace(b'\r',b'')==files[1].replace(b'\r',b''),'mirrors')
    rows=files[0].splitlines()
    fields=next(csv.reader([rows[0].decode('utf-8-sig')],strict=True))
    check(len(rows)==19736 and len(set(fields))==len(fields) and fields[0]=='date'
          and set(FIELDS)<=set(fields),'schema')
    return fields,rows[1:]


def decode(fields,data):
    v=next(csv.reader([data.decode('ascii')],strict=True))
    check(len(v)==len(fields),'width')
    timestamp=datetime.fromisoformat(v[0])
    x=np.array([float(v[fields.index(name)]) for name in FIELDS])
    check(np.isfinite(x).all(),'numeric')
    return timestamp,x


class Reader:
    def __init__(self,fields,rows):
        self.rows=rows
        self.fields=fields
        self.window=deque(maxlen=WINDOW)
        self.previous=None
        self.count=self.step=0
        self.prefix=sha256()
        self.chain=sha256()
        self.seals=[]
        self.read(WINDOW)

    def read(self,n):
        check(0<n and self.count+n<=min(END,WINDOW+STRIDE*self.step),'future')
        out=[]
        for _ in range(n):
            data=self.rows[self.count]
            stamp,x=decode(self.fields,data)
            check(self.previous is None or stamp-self.previous==timedelta(minutes=10),'clock')
            self.previous=stamp
            self.count+=1
            self.prefix.update(data+b'\n')
            self.window.append(x)
            out.append(x[0])
        return np.asarray(out,dtype='<f8')

    def visible(self,j):
        check(0<=j<N and self.step==j and self.count==WINDOW+STRIDE*j,'clock')
        return np.stack(self.window)

    def settle(self,j,record,path):
        check(0<=j<N and self.step==j and self.count==WINDOW+STRIDE*j,'seal order')
        check(record.shape==RECORD and record.dtype==np.dtype('<f8') and np.isfinite(record).all(),'record')
        check(np.array_equal(record[:,OFFSET:],clamp(record[:,OFFSET:])),'support')
        payload=HEADER.pack(j,self.count,self.prefix.digest(),self.chain.digest())+record.tobytes()
        nonce=sha256(payload).digest()
        with path.open('ab') as f:
            check(f.tell()==j*(len(payload)+32),'length')
            check(f.write(payload+nonce)==len(payload)+32,'write')
            f.flush()
            os.fsync(f.fileno())
        self.seals.append(nonce.hex())
        self.chain.update(nonce)
        self.step+=1
        later=self.read(STRIDE if self.step<N else max(LEADS))
        return later[np.array(LEADS)-1]

    def receipt(self,path):
        check(self.step==N and self.count==END and len(self.seals)==N,'end')
        return dict(seals=self.seals,chain=self.chain.hexdigest(),prefix=self.prefix.hexdigest(),
                    stream=sha(path.read_bytes()),bytes=path.stat().st_size,count=self.count,
                    remain=len(self.rows)-self.count)


def similarity(x,z,h):
    origins=np.arange(11,WINDOW-h)
    cost=np.zeros((len(origins),7))
    for k in range(12):
        cost+=(z[origins-k]-z[-1-k])**2
    cost/=12.
    target=x[origins+h,0]+np.exp(-h/4)*(x[-1,0]-x[origins,0])
    def weighted(distance):
        w=(distance+1/32)**-3
        return target@(w/w.sum())
    return weighted(cost[:,0]),weighted(cost.mean(axis=1))


def regress(z,h):
    times=np.arange(WEEK,WINDOW-h)
    table=z[times[:,None]-LAGS]
    last=z[-1-LAGS]
    y=z[times+h,0]
    def solve(a,v):
        return v@np.linalg.solve(a.T@a+12*np.eye(a.shape[1]),a.T@y)
    return solve(table[:,:,0],last[:,0]),solve(table.reshape(len(times),-1),last.ravel())


def candidates(x):
    check(x.shape==(WINDOW,7) and np.isfinite(x).all(),'history')
    mu=x.mean(axis=0)
    scale=np.sqrt(x.var(axis=0)+1e-8)
    z=(x-mu)/scale
    last=x[-1,0]
    short=x[-DAY:,0].mean()
    raw=[]
    for h in LEADS:
        week=x[-1+h-WEEK*np.arange(1,5),0].mean()
        own,shared=similarity(x,z,h)
        ar,var=regress(z,h)
        raw.append([last,short,x[-1+h-DAY,0],x[-1+h-WEEK,0],week,week+short-mu[0],
                    own,shared,mu[0]+scale[0]*ar,mu[0]+scale[0]*var])
    frames=(2*transform(x[-STRIDE:],mu,scale)-1)[:,[0,1,2,5]]
    return np.full(3,mu[0]),np.full(3,scale[0]),np.array(raw),frames
