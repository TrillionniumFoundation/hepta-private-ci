"""Generate bytes from a cold-loaded fitted suffix dictionary using only physical-wall probabilities."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scale import Port,model


class Generator:
    def __init__(self,checkpoint,selection,prices,precision):
        start=time.perf_counter()
        record=json.loads(selection.read_bytes())
        if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=record['checkpoint_sha256']:
            raise ValueError('checkpoint digest mismatch')
        with np.load(checkpoint) as src:
            levels=src['levels'];keys=src['keys'];parents=src['parents']
            n=len(keys);counts=np.zeros(n*256,dtype=np.uint32)
            counts[src['indices']]=src['counts']
            self.context=[{} for _ in range(8)]
            for i,(depth,key) in enumerate(zip(levels,keys)):self.context[int(depth)][int(key)]=i
        self.port=Port(json.loads(prices.read_bytes()))
        self.options=record['selected']
        self.estimate=model(counts.reshape(-1,256),levels,parents,self.options['smoothing'],self.options['strength'])
        self.cache={}
        self.precision=precision
        if precision:
            phi=(np.arange(2**precision)+.5)*np.pi/(2*2**precision)
            self.codebook=self.port.walls(np.sin(phi)**2)
        self.init_seconds=time.perf_counter()-start

    def lookup(self,prefix):
        for size in range(min(len(prefix),7),0,-1):
            row=self.context[size].get(int.from_bytes(prefix[-size:],'big'))
            if row is not None:return row
        return 0

    def physical_row(self,prefix):
        i=self.lookup(prefix)
        if i not in self.cache:
            p=self.estimate[i];mass=np.empty(512);mass[256:]=p
            for k in range(255,0,-1):mass[k]=mass[2*k]+mass[2*k+1]
            l,r,m=mass[2:512:2],mass[3:512:2],mass[1:256]
            if self.precision:
                code=np.minimum(2**self.precision-1,(np.arcsin(np.sqrt(l/m))*(2**(self.precision+1)/np.pi)).astype(int))
                self.cache[i]=(self.codebook[code],np.zeros(255,dtype=bool))
            else:
                self.cache[i]=(self.port.walls(np.minimum(l,r)/m),l>r)
        return self.cache[i]

    def distribution(self,prefix):
        wall,flip=self.physical_row(prefix)
        hit=self.port.prob(wall)
        left=np.where(flip,1-hit,hit);right=np.where(flip,hit,1-hit)
        out=np.ones(512)
        for level in range(8):
            k=2**level;active=out[k:2*k]
            out[2*k:4*k:2]=active*left[k-1:2*k-1]
            out[2*k+1:4*k:2]=active*right[k-1:2*k-1]
        return out[256:]

    def sample_byte(self,prefix,rng):
        walls,flips=self.physical_row(prefix);node=1
        for step in range(8):
            hit=rng.random()<self.port.prob(walls[node-1])
            choose_left=bool(hit)!=bool(flips[node-1])
            node=2*node+(not choose_left)
        return node-256


def main():
    a=argparse.ArgumentParser()
    for arg in ('checkpoint','selection','prices'):a.add_argument(arg,type=Path)
    a.add_argument('--prefix',default='The ');a.add_argument('--bytes',type=int,default=128)
    a.add_argument('--seed',type=int,default=81306);a.add_argument('--bits',type=int,choices=(0,6,8,12),default=8)
    v=a.parse_args();g=Generator(v.checkpoint,v.selection,v.prices,v.bits)
    prefix=v.prefix.encode('utf-8');p=g.distribution(prefix)
    before=time.perf_counter();rng=np.random.default_rng(v.seed);generated=bytearray(prefix)
    for i in range(v.bytes):generated.append(g.sample_byte(generated,rng))
    print(json.dumps(dict(prefix=v.prefix,context=g.lookup(prefix),sum=float(p.sum()),
        largest=[{'byte':int(i),'p':float(p[i])} for i in np.argsort(-p)[:6]],
        init_s=g.init_seconds,generate_s=time.perf_counter()-before,sample_utf8=generated.decode('utf-8',errors='replace'),
        generated_hex=generated[len(prefix):].hex(),bits=v.bits,seed=v.seed),ensure_ascii=False))


if __name__=='__main__':main()
