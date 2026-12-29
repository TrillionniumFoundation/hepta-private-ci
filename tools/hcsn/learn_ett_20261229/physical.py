"""Post-issue physical replay using HIA coefficient edits and layerwise loss telescoping."""
import argparse
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from issue import HERE, Bank, PARENT, N, cache_model, check, np, sha
from evaluate import material
from qhia import HIA, row, Q, S, COUNT, centered
from independent import FLAGS


class Trace:
    def __init__(self,m):
        self.affine=m.affine
        self.coefficient=m.layers**-.5
        self.next=0
        self.working=None
        m.affine=self.call

    def start(self,rows):
        self.rows=rows[:,:-1].astype(float)
        self.bias=rows[:,-1]
        self.next=0
        self.tape=[]

    def call(self,x,name):
        y=self.affine(x,name)
        if name=='input_projection':
            self.working=y.copy()
        elif name.endswith('.out'):
            check(name==f'blocks.{self.next}.out','layer order')
            self.working+=self.coefficient*y
            self.next+=1
        else:
            return y
        products=self.working.reshape(2,42,1024).astype(float)*self.rows
        self.tape.append(np.sum(products,axis=-1)+self.bias)
        return y

    def stop(self,hidden):
        check(np.array_equal(hidden,self.working) and self.next==24,'reconstruction')
        return np.stack(self.tape)


def physical(repo,weights,root,private,receipt,hia):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import encode
    summary=json.loads(receipt.read_bytes())
    audit=json.loads(hia.read_bytes())
    check(audit['issue']==sha(receipt.read_bytes()),'native receipt')
    _,_,truth,p=material(root,private,summary)
    model=cache_model(weights)
    check(model.expected==PARENT,'parent')
    u=model.tensor('input_projection.weight')[:,:COUNT].astype(float)
    book=Bank()
    trace=Trace(model)
    start=row([1]*COUNT)[0]
    lanes=[start]*42
    state=None
    digest={k:sha256() for k in ('heads','inputs','states','memory','physical','scores','patch',
                                'native','q48','patched_from_q48','native_physical')}
    changed=0
    peak=0.
    outsize=0
    all_scores=[]
    native_scores=[]
    cpu_peak=0.
    cpu_size=0
    with TemporaryDirectory() as tmp:
        api=HIA(repo,Path(tmp))
        check(api.rinfo==audit['read'] and api.winfo==audit['write'],'program identity')
        cpp=HERE/'physical.cpp'
        so=Path(tmp)/'physical.so'
        subprocess.run(['g++',*FLAGS,'-fPIC','-shared',str(cpp),'-o',str(so)],check=True)
        dll=ctypes.CDLL(str(so))
        measure=dll.dot
        measure.restype=ctypes.c_double
        measure.argtypes=[ctypes.c_void_p]*3
        for j in range(N):
            a,w,post=book.predict(j,p[j,...,:10])
            raw=w.reshape(42,COUNT)
            q=np.empty((42,COUNT),'<u8')
            h=np.empty(42,'<i8')
            for i,v in enumerate(a.reshape(42,COUNT)):
                lanes[i]=api.move(lanes[i],row(raw[i])[0])
                h[i]=api.read(lanes[i],centered(v))
                q[i]=lanes[i]
            original=np.empty((42,1025),'<f4')
            original[:,:-1]=(raw@u.T)/32.
            original[:,-1]=.5
            new=original.copy()
            new[:,:-1]=(q.astype(float)/Q@u.T)/32.
            path=Path(tmp)/'batch.f32'
            with path.open('wb') as f:
                f.write(new.tobytes())
                f.flush()
                os.fsync(f.fileno())
            live=np.fromfile(path,dtype='<f4').reshape(42,1025)
            check(live.tobytes()==new.tobytes(),'native row')
            outsize+=live.nbytes
            trace.start(original)
            if state is not None:
                state[:,:,42:]=.5
            feature=np.zeros((42,16),'<f4')
            feature[:,:12]=(2*a-1).reshape(42,12)
            x=encode(np.tile(feature,(2,1)))[:,None]
            hidden,heads,state=model.forward(x,state)
            check(model.last_digest==PARENT and len(model.used)==208,'model sweep')
            tape=trace.stop(hidden)
            acts=hidden[:,0].reshape(2,42,1024)
            def apply(rows):
                return np.sum(acts*rows[None,:,:-1],axis=-1,dtype='<f4')+rows[None,:,-1]
            baseline=apply(original)
            physical=apply(live)
            check(np.array_equal(np.clip(baseline[::-1].T,1/16,15/16),p[j,...,-2:].reshape(42,2)),'original prediction')
            changed+=int(np.sum(baseline.view('<u4')!=physical.view('<u4')))
            peak=max(peak,float(np.max(abs(baseline-physical))))
            for rows,result in [(original,baseline),(live,physical)]:
                check(all(z.flags.c_contiguous for z in (acts,rows,result)),'native layout')
                diff=measure(acts.ctypes.data,rows.ctypes.data,result.ctypes.data)
                check(0<=diff<1e-5,'scalar reduction')
                cpu_peak=max(cpu_peak,diff)
                cpu_size+=result.size
            for k,v in [('patch',original),('scores',w),('inputs',x),('states',state[:,:,:42]),
                        ('heads',np.concatenate(list(heads.values()),axis=2)),('memory',acts[0]),
                        ('physical',baseline),('native',h),('q48',q),('patched_from_q48',live),
                        ('native_physical',physical)]:
                digest[k].update(v.tobytes())
            reference=np.broadcast_to(post[...,4].reshape(42),(2,42))
            all_scores.append(np.stack([reference,*tape,baseline]))
            native_scores.append(np.stack([np.broadcast_to(.5+h.astype(float)/S,(2,42)),physical]))
            book.learn(j,truth[j])
            if j%100==0 or j+1==N:
                print(f'replayed {j+1}',file=sys.stderr,flush=True)
        check(api.stats==audit['closed_loop'],'native update count')
        api.stats.clear()
        for i,v in enumerate(lanes):lanes[i]=api.move(v,start)
        check(api.stats==audit['restore'] and all(v==start for v in lanes),'restore')
    verified={k:v.hexdigest() for k,v in digest.items()}
    for k,v in verified.items():
        if k!='native_physical':
            check(v==summary['digest'].get(k,audit['sha256'].get(k)),'replay '+k)
    def reveal(tape,stages):
        matrix=np.array(tape).reshape(N,len(stages),2,2,3,7)
        prediction=np.clip(matrix,1/16,15/16)
        loss=(prediction-truth[:,None,None])**2
        mse=loss.mean(axis=(0,3,4,5))
        impact=np.diff(mse,axis=0)
        gap=mse[:,0]-mse[:,1]
        check(np.max(abs(impact.sum(axis=0)+mse[0]-mse[-1]))<1e-12,'additivity')
        return dict(stages=stages,order=['state','reset'],loss=mse.tolist(),changes=impact.tolist(),
                    state_minus_reset=gap.tolist(),end_minus_start=(mse[-1]-mse[0]).tolist(),
                    clip_count=(prediction!=matrix).sum(axis=(0,3,4,5)).tolist())
    report=reveal(all_scores,['analytic','input']+[f'block.{i}' for i in range(24)]+['f32'])
    fixed=reveal(native_scores,['native','native_through_model'])
    return dict(receipt=sha(receipt.read_bytes()),hia=sha(hia.read_bytes()),
                rebuilt=verified,logical_bytes=4*model.receipt()['parameters']*N,
                materialized_native_bytes=outsize,changed_outputs=changed,peak_native_shift=peak,
                cpp=sha(cpp.read_bytes()),cpp_carried_and_reset=cpu_size,cpp_max_error=cpu_peak,
                original=report,q48=fixed,test_only=True,production=False,
                independent_neural_implementation=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private','receipt','hia'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(physical(x.repo,x.weights,x.inputs,x.private,x.receipt,x.hia),
                     indent=2,sort_keys=True,allow_nan=False))
