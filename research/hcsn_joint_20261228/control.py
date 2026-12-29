"""Shared controls and a one-tensor-at-a-time trunk, using the originally shipped first-drive edit."""
from pathlib import Path
import json
from time import perf_counter
import numpy as np
if __package__:
    from .joint import original,require,digest,read_parent,Q24,encode_control
else:
    from joint import original,require,digest,read_parent,Q24,encode_control

STEPS = (0,1,19,239,240,241,479,480,481,719,720,721,960,964,966,968)
LABELS = ('parent','exact','folded','direct','intermixed')


def events():
    n = len(STEPS)
    originals = [dict(original.DEMO[j%4]) for j in range(n)]
    shifted = [dict(v) for v in originals]
    for j in range(n//2,n):
        shifted[j]['outcome'] = [-a for a in originals[j]['outcome']]
        shifted[j]['fee'] = [1.-a for a in originals[j]['fee']]
        shifted[j]['legal'] = [1,1,1,1]
    v = np.vstack([original.event_features(stream) for stream in (originals,shifted)])
    q = encode_control(v.reshape(-1,32)).reshape(2,n,32)
    return q,np.array([[r['legal'] for r in stream] for stream in (originals,shifted)],dtype=bool)


def gemm(h,w,b):
    return (h.reshape(-1,h.shape[-1])@w.T+b).reshape(*h.shape[:-1],len(w))


def differences(ref,y):
    return float(np.max(abs(y.astype(float)-ref.astype(float))))


class Recorder:
    def __init__(self,model,models,drives):
        self.q,self.legal = events()
        self.d = d = model.d
        self.n = n = len(STEPS)
        self.size = model.size
        self.src = original.Model(models,drives,self.size,'base')
        self.models,self.drives = models,drives
        self.p = self.src.tensor('input_projection.weight')
        require(not self.src.tensor('input_projection.bias').any(),'initial projection bias')
        self.x = np.empty_like(self.q)
        self.outputs = np.empty((2,2,2,n,d),dtype='<f4')

    def step(self,joint,revision,xq,packed,control):
        if revision not in STEPS:
            return
        pos = STEPS.index(revision)
        require(np.array_equal(xq,self.q[:,pos]),'decoded control')
        self.x[:,pos] = xq
        self.outputs[0,:,:,pos] = np.stack(control)
        self.outputs[1,:,:,pos] = np.stack(packed)

    def run(self):
        require(np.array_equal(self.q,self.x),'missing control event')
        t0 = perf_counter()
        n,d = self.n,self.d
        x0 = self.q.astype('<f4')/np.float32(Q24)
        recovered = self.x.astype('<f4')/np.float32(Q24)
        h0 = x0@self.p.T
        h = recovered@self.p.T
        require(np.array_equal(h0,h),'input projection')
        den = np.sqrt(np.mean(h*h,axis=2,keepdims=True)+1.e-6)
        w,b,_ = read_parent(self.size,self.models,self.drives)
        # Each original first drive/time row restricted to the 32 dimensional input map.
        small = [(a.astype(float)@self.p.astype(float)).astype('<f4') for a in w]
        direct = np.stack([gemm(original.normalize(h0),a,bias) for a,bias in zip(w,b)])
        exact = np.stack([gemm(original.normalize(h),a,bias) for a,bias in zip(w,b)])
        folded = np.stack([recovered@a.T/den+bias for a,bias in zip(small,b)])
        del w
        result = dict(sizes=dict(width=d,layers=self.src.layers,parameters=self.src.counts['parameter_scalars']),
                      input=digest(self.q),folded=[digest(k) for k in small],
                      folded_bytes=sum(v.nbytes for v in small),full_pair_bytes=8*d*d,
                      clock_bytes=sum(v.nbytes for v in b),causal_steps=list(STEPS),methods={})
        fields = np.stack([direct,exact,folded,self.outputs[0],self.outputs[1]])
        for j,method in enumerate(LABELS):
            result['methods'][method] = dict(first_drive=differences(direct[0],fields[j,0]),
                 first_clock=differences(direct[1],fields[j,1]))
        result['first_seconds'] = perf_counter()-t0
        prev = np.stack([h0,h,h,h,h]).reshape(-1,n,d)
        finished = np.empty((self.src.layers,2,len(prev),d),dtype='<f4')
        # The unmodified parent drive/time and updated first-drive digest were checked above.
        self.src.used.update('blocks.0.'+k for k in ('drive.weight','drive.bias','time.weight','time.bias'))
        def affine(name,data):
            return self.src.affine(data,name)
        t1 = perf_counter()
        for layer in range(self.src.layers):
            name = 'blocks.'+str(layer)+'.'
            z = original.normalize(prev)
            if layer==0:
                a = fields[:,0].reshape(-1,n,d)
                b = fields[:,1].reshape(-1,n,d)
            else:
                a = affine(name+'drive',z)
                b = affine(name+'time',z)
            value,finished[layer] = original.renewal(a,b)
            gate = affine(name+'gate',z)
            prev += self.src.layers**-.5*affine(name+'out',value/(1.+np.exp(-gate)))
        heads = {name:affine('heads.'+name,prev) for name in original.HEADS}
        require(self.src.used==set(self.src.tensors),'missing model tensor')
        result['trunk_seconds'] = perf_counter()-t1
        result['tensor_count'] = len(self.src.used)
        reference = {k:h[:2] for k,h in heads.items()}
        chosen = original.proposals(reference,self.legal)
        result['reference'] = dict(steps=int(chosen.size),heads={k:digest(v) for k,v in reference.items()},
                                   actions=digest(chosen.astype('u1')),hidden=digest(prev[:2]),
                                   states=digest(finished[:,:,:2]),nonzero=int(np.count_nonzero(chosen)))
        for j,method in enumerate(LABELS):
            idx = slice(j*2,j*2+2)
            local = {k:y[idx] for k,y in heads.items()}
            actions = original.proposals(local,self.legal)
            gap = {k:differences(reference[k],local[k]) for k in reference}
            cut = n//2
            prefix = [differences(y[0,:cut],y[1,:cut]) for y in local.values()]
            result['methods'][method].update(heads=gap,max_head=max(gap.values()),
                state=differences(finished[:,:,:2],finished[:,:,idx]),
                hidden=differences(prev[:2],prev[idx]),choices_changed=int((actions!=chosen).sum()),
                prefix_max=max(prefix),suffix_effect=max(differences(y[0,cut:],y[1,cut:]) for y in local.values()),
                exact_bytes=bool(prev[:2].tobytes()==prev[idx].tobytes() and
                                 finished[:,:,:2].tobytes()==finished[:,:,idx].tobytes() and
                                 all(local[k].tobytes()==reference[k].tobytes() for k in reference)))
        e = result['methods']['exact']
        require(e['exact_bytes'] and e['prefix_max']==0 and e['suffix_effect']>0 and not e['choices_changed'],
                'lossless control')
        return result
