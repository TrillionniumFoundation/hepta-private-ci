"""Materialize a 240-row drive/time edit. Only the first renewal cell is queried."""
import hashlib
from pathlib import Path
import time
import numpy as np
from glyph import unit,templates,views,answer

SITES = ("drive","time")
D,N = 1024,240
MASKS = np.stack([np.indices((8,8))[j].ravel()//2==k for j in (0,1) for k in range(4)])
DTS = np.tile(np.repeat([.91,.135],2),60)
CLOCK = np.log((DTS-.05)/(1.-DTS))
PARENT = "d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66"


def ensure(x,reason):
    if not x:
        raise ValueError(reason)


def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a)).hexdigest()


def install(folder,site,weight,bias,u,proto):
    # 64 image pixels, scalar squared norm, 8 possible bands, RMS padding.
    initial = weight[:N].copy()
    dest = np.zeros((N,74))
    if site=="drive":
        dest[:,:64] = 1.6*proto
        dest[:,64] = -.8
        dest[:,65:73] = -.8*(proto**2)@MASKS.T
        dest[1::2] *= -1
    else:
        dest[:,65:73] = CLOCK[:,None]
    dest[:,65:73] -= bias[:N,None]
    target = dest*np.sqrt(3.*(1.+1.e-6)/D)
    update = np.ascontiguousarray(initial+(target-initial@u.T)@u,dtype="<f4")
    file = folder/(site+".f32")
    with file.open("xb") as out:
        out.write(update.tobytes())
    before = digest(weight)
    weight[:N] = np.fromfile(file,dtype="<f4").reshape(N,D)
    ensure(np.array_equal(weight[:N],update),"reopen")
    record = dict(before=before, after=digest(weight), patch=digest(update),
                  scalars=int(update.size),
                  changed=int((update.view("<u4")!=initial.view("<u4")).sum()),
                  projection_residual=float(np.max(np.abs(weight[:N]@u.T-target))))
    return initial,record


class Worker:
    def __init__(self,kit,folder):
        from tools.hcsn.standalone_20261228.hcsn import normalize,renewal,dct_modes
        from tools.hcsn.stem_host_20261228.model import Stem
        self.norm,self.flow = normalize,renewal
        self.proto = templates().reshape(60,64)
        self.u = dct_modes(D,np.arange(880,954))
        self.fp = self.u.astype("<f4")
        self.prepared = {}
        self.weights = {}
        self.reset()
        bank = Stem(Path(kit),mode="first")
        ensure(len(bank.tensors)==208 and bank.width==D,"model")
        before,after,revert = [hashlib.sha256() for _ in range(3)]
        for name in bank.tensors:
            a = bank.tensor(name)
            before.update(a.data)
            fields = name.split(".")
            if len(fields)==4 and fields[:2]==["blocks","0"] and fields[2] in SITES and fields[3]=="weight":
                site = fields[2]
                bias = bank.tensor(name[:-6]+"bias")
                saved,info = install(folder,site,a,bias,self.u,np.repeat(self.proto,4,axis=0))
                after.update(a.data)
                self.weights[site] = a[:N].copy(),bias[:N].copy()
                self.prepared[site] = info
                a[:N] = saved
                ensure(digest(a)==info["before"],"revert")
            else:
                after.update(a.data)
            revert.update(a.data)
        ensure(len(bank.used)==208 and set(self.weights)==set(SITES),"all tensors")
        ensure(before.hexdigest()==revert.hexdigest()==PARENT,"parent")
        self.report = dict(parent=PARENT,edited=after.hexdigest(),rollback=revert.hexdigest(),
                           sites=self.prepared,tensors=len(bank.tensors),glyph_sha=digest(self.proto))

    def reset(self):
        self.stats = dict(calls=[0]*4,physical_views=0,analytic_views=0,peak_drive_abs=0.,
                          peak_clock_abs=0.,dot_checks=0)
        self.cpu = [0]*4

    def physical(self,pixels,m,pm):
        r = len(pixels)
        q = np.zeros((r,4,74))
        q[:,:,:64] = pixels
        norm2 = (pixels**2).sum(axis=2)
        q[:,:,64] = norm2
        q[:,:,65:73] = np.eye(8)[m]
        q[:,:,73] = np.sqrt(np.maximum(0.,2.-norm2-norm2**2))
        h = (q.reshape(-1,74).astype("<f4")@self.fp)*np.float32(np.sqrt(D/3.))
        z = self.norm(h)
        d,t = [((z@w.T)+b).reshape(r,4,N) for w,b in (self.weights[k] for k in SITES)]
        # Check against the defining sparse linear function. Never use it to repair a result.
        expected = self.exact(pixels,pm)
        for key,err in (("peak_drive_abs",np.max(np.abs(d-expected))),
                        ("peak_clock_abs",np.max(np.abs(t-CLOCK)))):
            ensure(err < 1.e-4,f"physical deviation {key} {err}")
            self.stats[key]=max(self.stats[key],float(err))
        self.stats["physical_views"] += r
        self.stats["dot_checks"] += d.size+t.size
        return d,t

    def exact(self,pixels,pm):
        score = -.8*np.sum((pixels[:,:,None,:]-pm)**2,axis=-1)
        return (score[:,:,:,None]*np.array([1.,-1.,1.,-1.])).reshape(len(pixels),4,N)

    def scores(self,image,stage,kind):
        if stage==0:
            return self.proto[::6]@unit(image).ravel()
        raw,orientation = views(image,stage)
        m = orientation[:,None]*4+np.arange(4)
        pixels = unit(raw)[:,None,:]*MASKS[m]
        pm = self.proto[None,None,:,:]*MASKS[m][:,:,None,:]
        if kind=="physical":
            d,t = self.physical(pixels,m,pm)
        else:
            self.stats["analytic_views"]+=len(raw)
            if kind=="linear":
                score = -np.sum((pixels[:,:,None,:]-pm)**2,axis=(1,3))
                return score.reshape(len(raw),10,6).max(axis=2).mean(axis=0)
            ensure(kind=="compact","worker")
            d = self.exact(pixels,pm)
            t = np.broadcast_to(CLOCK,d.shape)
        drives,clocks = (np.concatenate((x,x[:,::-1]),axis=0) for x in (d,t))
        value = self.flow(drives,clocks)[0][:,-1].reshape(2,len(raw),60,2,2)
        signed = value[...,0]-value[...,1]
        pooled = signed.mean(axis=(0,3),dtype=np.float64)
        return pooled.reshape(len(raw),10,6).max(axis=2).mean(axis=0)

    def request(self,image,stage,blocked,kind):
        start = time.process_time_ns()
        values = self.scores(image,stage,kind)
        result = answer(values,blocked)
        self.stats["calls"][stage]+=1
        self.cpu[stage] += time.process_time_ns()-start
        return result

