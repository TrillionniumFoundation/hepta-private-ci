"""Train on A, evaluate the paired disagreement stream on B, preserve both versions."""
import ctypes as ct
import gzip
from hashlib import md5, sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np

from live_roles import Roles, ROLE, RADIX, canonical
from mnist import classify
from native_evidence import Evidence, Duel
from writers import PRICE, SCALE, SHIFT, ensure, identity

HERE = Path(__file__).resolve().parent
VERSIONS = {
    "train-images-idx3-ubyte.gz":"8d4fb7e6c68d591d4c3dfef9ec88bf0d",
    "train-labels-idx1-ubyte.gz":"25c81989df183df01b3e8a0aad5dffbe",
    "t10k-images-idx3-ubyte.gz":"bef4ecab320f06d8554ea6380940ec79",
    "t10k-labels-idx1-ubyte.gz":"bb300cfdad3c16e7a12a480ee83cd310"}
ROW,COL = np.indices((28,28))
MASKS = [m.ravel() for m in (ROW<14,ROW>=14,COL<14,(ROW+COL)%2==0)]
ALL = np.ones(784,dtype=bool)


def pin(obj):
    return sha256(canonical(obj)).hexdigest()


def save(path,obj):
    with path.open("xb") as f:
        f.write(canonical(obj)+b"\n")


def load(root,key,receipts):
    name = key+"-ubyte.gz"
    raw = (root/name).read_bytes()
    ensure(md5(raw,usedforsecurity=False).hexdigest()==VERSIONS[name],"dataset version")
    receipts[name] = sha256(raw).hexdigest()
    buf = gzip.decompress(raw)
    n = 60000 if key.startswith("train") else 10000
    if "images" in key:
        ensure(buf[:16]==struct.pack(">IIII",2051,n,28,28),"images")
        return np.frombuffer(buf[16:],np.uint8).reshape(n,784)
    ensure(buf[:8]==struct.pack(">II",2049,n),"labels")
    return np.frombuffer(buf[8:],np.uint8).reshape(n).astype(np.int64)


def threshold(cut):
    bits = (np.arange(8)[None,:] <= np.array(cut)[:,None]).astype(np.int64)
    return np.broadcast_to((bits*(PRICE+1)*SCALE)[:,:,None],(4,8,10)).copy()


def original():
    return threshold([6,5,5,5])


def features(words):
    hist = (words[...,None] >> (3*np.arange(10))) & 7
    ensure(np.all(hist.sum(axis=-1)==7) and np.array_equal(hist.max(axis=-1),words>>30),"histogram")
    return words>>30,hist.argmax(axis=-1)


def cutoff(totals,pooled=False):
    pairs = np.array(totals,dtype=np.int64)
    net = pairs[:,:,1]-PRICE*pairs[:,:,0]
    if pooled:
        return threshold([int(net.sum(axis=0).cumsum().argmax())]*4)
    return threshold(net.cumsum(axis=1).argmax(axis=1))


def chain(root,g):
    table = original()
    key = identity(table)
    records = []
    for i in range(1,g+1):
        rec = json.loads((root/f"g{i}.json").read_bytes())
        ensure(rec["generation"]==i and rec["parent"]==key,"parent binding")
        proposal = np.array(rec["proposal"],dtype=np.int64)
        ensure(proposal.shape==(4,8,10) and np.all(np.abs(proposal)<=SHIFT),"table")
        state = rec["evaluation"]["outcome"]
        ensure(state in ("adopt","reject","hold"),"decision")
        table = proposal if state=="adopt" else table
        ensure(identity(table)==rec["selected_sha256"],"result binding")
        key = pin(rec)
        records.append(rec)
    return table,key,records


class Engine:
    def __init__(self,data,libs):
        self.digest = {}
        self.x = load(data,"train-images-idx3",self.digest)
        self.y = load(data,"train-labels-idx1",self.digest)
        self.base,self.classes = self.x[:800], self.y[:800]
        manifest = json.loads((HERE/"hia_build.json").read_bytes())["modules"]
        for name in [a[0] for a in ROLE.values()]+["serve_claim"]:
            ensure(sha256((libs/(name+".so")).read_bytes()).hexdigest()==
                   manifest[name]["shared_sha256"],"original kernel")
        self.roles = Roles(libs)
        self.kernel = Evidence(libs)
        self.act = ct.CDLL(str((libs/"serve_claim.so").resolve())).serve_claim
        self.act.argtypes = [ct.c_uint64]*4
        self.act.restype = ct.c_uint64
        self.cheap = self.full = self.claims = self.checked_distances = 0
        self.view = np.random.default_rng(6122424).integers(4,size=52896)

    def read(self,x,v=None):
        hist = np.empty((len(x),10),dtype=np.int64)
        groups = [(ALL,slice(None))] if v is None else [(m,v==i) for i,m in enumerate(MASKS)]
        for m,ix in groups:
            if len(x[ix]):
                hist[ix],n = classify(self.base,self.classes,x[ix],m)
                self.checked_distances += n
        if v is None:
            self.full += len(x)
        else:
            self.cheap += len(x)
        return self.roles.perceive(hist)

    def gate(self,table,v,top,labels):
        scores = table[v,top,labels]
        encoded = np.array([self.roles.call("CTRL",SHIFT+int(s),PRICE,0,0,0) for s in scores])
        ensure(np.array_equal(encoded,59*(scores>PRICE*SCALE)),"controller")
        return encoded

    def debit(self,cursor,index,gate,cap):
        nxt = self.act(cursor,index,int(gate),cap)
        ensure(gate in (0,59) and nxt==cursor+8192+int(gate==59) and nxt<1<<26,"debit")
        self.claims += 1
        return nxt

    def statistics(self):
        return dict(cheap=self.cheap,full=self.full,native=dict(self.roles.counts),
                    serve_claim=self.claims,checked_integer_distances=self.checked_distances,
                    sequential=dict(self.kernel.calls))

    def fit(self,ids,generation):
        v,y = self.view[ids], self.y[ids]
        low = self.read(self.x[ids],v)
        high = self.read(self.x[ids])
        return self.fit_words(v,low,high,y,generation)

    def fit_words(self,v,low,high,y,generation):
        gross = self.roles.score(low,y)-self.roles.score(high,y)
        top,pred = features(low)
        # Index by view and cheap winner, then by cheap vote maximum.
        memory = np.zeros((40,8),dtype=np.int64)
        self.roles.remember(memory,v*10+pred,top,gross)
        state = memory.reshape(4,10,8).transpose(0,2,1)
        mass,total = np.divmod(state.sum(axis=2),RADIX)
        totals = np.stack([mass,total-196*mass],axis=-1)
        direct = np.zeros_like(totals)
        np.add.at(direct,(v,top),np.column_stack([np.ones_like(gross),gross]))
        ensure(np.array_equal(direct,totals),"memory totals")
        if generation==1:
            return cutoff(totals),totals
        proposal = np.empty((4,8,10),dtype=np.int64)
        for j,t,c in np.ndindex(proposal.shape):
            own = int(state[j,t,c])
            other = int(state[j,t].sum())-own
            prior = self.roles.call("PRED",other)
            no,so = divmod(other,RADIX)
            y0 = (so-196*no)*SCALE
            diff = 0 if not no else ((abs(y0)+(no-1)//2)//no)*(1 if y0>=0 else -1)
            ensure(prior==SHIFT+diff,"prior")
            n,s = divmod(own,RADIX)
            fitted = prior
            if n:
                measured = (s-196*n)*SCALE
                fitted = self.roles.call("LEARN",prior,n,n*SHIFT+measured,0,16,2*SHIFT)
                correction = measured-n*diff
                step = (abs(correction)+(n+15)//2)//(n+16)
                ensure(fitted == prior+(step if correction>=0 else -step),"update")
            proposal[j,t,c] = fitted-SHIFT
        return proposal,totals

    def duel(self,parent,proposal,ids,sink=None):
        v = self.view[ids]
        low = self.read(self.x[ids],v)
        t,c = features(low)
        a,b = [self.gate(q,v,t,c) for q in (parent,proposal)]
        differing = np.flatnonzero(a!=b)
        d = Duel(self.kernel,105,4096)
        if sink is not None:
            sink["cheap"] = np.column_stack([v,low])
            sink["observed"] = []
        journal = []
        cursor = 0
        base = self.base.astype(np.float64)
        sq = (base*base).sum(axis=1)
        order = np.arange(len(base))
        for index,k in enumerate(differing[:4096]):
            # No full view for an agreement or after stopping. One actual read per debit.
            cursor = self.debit(cursor,index,59,4096)
            row = self.x[ids[k]].astype(np.float64)
            distances = sq+row@row-2*(base@row)
            ranks = distances.astype(np.int64)*800+order
            if index%128 == 0:
                direct = ((base-row)**2).sum(axis=1)
                ensure(np.array_equal(distances,direct),"single image distance")
                self.checked_distances += len(base)
            nn = np.argpartition(ranks,6)[:7]
            counts = np.bincount(self.classes[nn],minlength=10)
            high = self.roles.perceive(counts[None,:])[0]
            self.full += 1
            label = int(self.y[ids[k]])
            z = self.roles.score(np.array([low[k],high]),np.array([label,label]))
            delta = int((z[0]-z[1]-PRICE)*(1 if b[k]==59 else -1))
            journal.append([int(k),int(a[k]),int(b[k]),delta])
            if sink is not None:
                sink["observed"].append((int(k),int(high),label))
            if d.push(delta)!="continue":
                break
        n = len(journal)
        ensure(cursor==n*8193,"B bill")
        return dict(outcome="hold" if d.state=="continue" else d.state,
                    available_disagreements=len(differing),full_reads=n,cheap_reads=len(ids),
                    last_index=journal[-1][0] if n else None,ordered_events_sha256=pin(journal),
                    summed_gain=sum(r[-1] for r in journal),wealth_q32=d.values,
                    decisions_sha256=[identity(a),identity(b)])


def generation(n,data,libs,root):
    ensure(n in (1,2),"generation")
    engine = Engine(data,libs)
    parent,key,_ = chain(root,n-1)
    start = (800,26848)[n-1]
    A = np.arange(start,start+2048)
    B = np.arange(start+2048,start+26048)
    proposal,totals = engine.fit(A,n)
    report = engine.duel(parent,proposal,B)
    child = proposal if report["outcome"]=="adopt" else parent
    ensure(engine.full==2048+report["full_reads"] and engine.cheap==26048,"receipts")
    receipt = dict(generation=n,parent=key,selected_sha256=identity(child),
                   proposal=proposal.tolist(),training_sums=totals.tolist(),evaluation=report,
                   execution=engine.statistics(),inputs=engine.digest)
    save(root/f"g{n}.json",receipt)
    print(n,report["outcome"],report["full_reads"],pin(receipt))


if __name__=="__main__":
    generation(int(sys.argv[1]),*map(Path,sys.argv[2:5]))
