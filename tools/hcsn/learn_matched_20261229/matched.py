"""Issue all matched predictions before releasing each extension of the source prefix."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from energy import (ARMS,EXPERTS,FIELDS,HERE,LEADS,METHODS,N,OFFSET,PARENT,PLAN,SCALE,SOURCES,STRIDE,
                    Credit,Reader,anchor,cache_model,candidates,centered,check,clamp,hints,
                    inspect_files,np,row,sha,transform)
from controller import Control,Writer,basis,outputs,read


class Retain:
    def __init__(self,directory):
        self.directory=directory
        self.path=directory/'probes.bin'
        self.probes=[]

    def test(self,j,H,W,values):
        with self.path.open('ab') as out:
            if self.probes:
                # No label is loaded by this path. The older hidden vectors and
                # the actual newly written rows are paired before settlement.
                earlier=np.stack([z[1] for z in self.probes])
                current=read(earlier,W)
                check(current.shape==(len(self.probes),4,3) and np.isfinite(current).all(),'probes')
                check(out.write(current.tobytes())==current.nbytes,'probe bytes')
                out.flush()
                os.fsync(out.fileno())
        if anchor(j):
            path=self.directory/f'anchor_{j}.bin'
            with path.open('xb') as f:
                for a in (H,W,values):check(f.write(a.tobytes())==a.nbytes,'anchor bytes')
                f.flush()
                os.fsync(f.fileno())
            self.probes.append((j,H.copy(),W.copy(),values.copy()))

    def finish(self,writer):
        restored=sha256()
        cache={}
        for j,H,W,values in self.probes:
            path=self.directory/f'anchor_{j}.bin'
            payload=path.read_bytes()
            check(payload==H.tobytes()+W.tobytes()+values.tobytes(),'saved state')
            cache[str(j)]=sha(payload)
            # Restore the original physical row payload in the same live patch slot.
            with writer.path.open('wb') as out:
                data=payload[H.nbytes:H.nbytes+W.nbytes]
                check(out.write(data)==W.nbytes,'restore')
                out.flush()
                os.fsync(out.fileno())
            rows=np.fromfile(writer.path,dtype='<f4').reshape(W.shape)
            check(rows.tobytes()==W.tobytes(),'restore bytes')
            preds=outputs(H,rows)
            check(preds.tobytes()==values.tobytes(),'restore outputs')
            restored.update(preds.tobytes())
        count=sum(N-1-j for j,_,_,_ in self.probes)
        check(self.path.stat().st_size==count*4*3*4 and len(cache)==19,'rechecks')
        return dict(anchors=cache,probes=sha(self.path.read_bytes()),pairs=count,restored=restored.hexdigest(),
                    restored_bytes=sum(w.nbytes for _,_,w,_ in self.probes))


def sources():
    return {name:sha((HERE/name).read_bytes()) for name in
            ['energy.py','controller.py','words.cpp','matched.py']}


def forward(model,frame,state):
    if state is not None:state[:,:,3:]=.5
    recent=np.tile(frame,(2,1,1))
    hidden,heads,state=model.forward(recent,state)
    check(model.last_digest==PARENT and len(model.used)==208 and state.shape==(24,2,6,1024),'main')
    last,lheads,lstate=model.forward(frame[:,-1:].copy(),None)
    check(model.last_digest==PARENT and len(model.used)==208 and lstate.shape==(24,2,3,1024),'last')
    raw=np.stack([last[:,-1],hidden[3:,-1],hidden[:3,-1]])
    return raw,state,lstate,(heads,lheads)


def issue(repo,weights,inputs,private):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import dct_modes,encode
    model=cache_model(weights)
    check(model.expected==PARENT and model.width==1024 and model.layers==24,'weights')
    B,gram=basis(model,dct_modes)
    base=np.append(model.tensor('heads.PRED.weight')[0],model.tensor('heads.PRED.bias')[0]).astype('<f4')
    last=np.broadcast_to(base,(4,3,1025))
    reader=Reader(*inspect_files(inputs))
    private.mkdir(exist_ok=False,parents=True)
    path=private/'sealed.bin'
    probes=Retain(private)
    credit=Credit()
    ctrl=Control(dct_modes)
    first=row([1]*12)[0]
    lanes=[first]*3
    state=None
    changes=np.zeros(4,'i8')
    same=changes.copy()
    phys_peak=np.zeros(4)
    scalar_peak=0.
    native_peak=0.
    written=0
    clips=np.zeros((3,len(METHODS)),dtype='i8')
    tags=['inputs','states','heads','raw','adapted','masses','native','word_grid',
          'rows','physical','targets','arm_readout']
    hashes={name:sha256() for name in tags}
    with TemporaryDirectory() as d:
        writer=Writer(repo,Path(d))
        api=writer.hia
        for j in range(N):
            history=reader.visible(j)
            mu,scale,raw,frames=candidates(history)
            g=transform(raw,mu[:,None],scale[:,None])
            x,w,post=credit.forecast(j,clamp(g))
            diag=1./np.diagonal(credit.k,axis1=1,axis2=2)
            diagonal=(diag*x).sum(axis=1)/diag.sum(axis=1)
            signed=np.empty(3,'<i8')
            for k in range(3):
                target=row(np.maximum(w[k],2.**-80))[0]
                lanes[k]=api.move(lanes[k],target)
                signed[k]=api.read(lanes[k],centered(x[k]))
            q=np.asarray(lanes,dtype='<u8')
            b=.5+signed.astype(float)/SCALE
            native_peak=max(native_peak,float(np.max(abs(post[:,-1]-b))))
            desired=ctrl.start(j,hints(x,b,credit.previous),frames,b,q,B)
            W,grid=writer.write(desired)
            written+=W.nbytes
            moved=(last.view('<u4')!=W.view('<u4')).sum(axis=2)
            changes+=moved.sum(axis=1)
            same+=(moved==0).sum(axis=1)
            last=W
            data=np.zeros((3,STRIDE,16),dtype='<f4')
            data[:,:,:4]=frames
            data[:,-1,4:]=2*x-1
            batch=encode(data)
            raw_h,state,last_state,groups=forward(model,batch,state)
            if j==0:check(np.array_equal(raw_h[1],raw_h[2]),'initial states')
            H,nominal,cheap,m,f,delta,alpha=ctrl.adapt(batch,raw_h,x,B)
            out=outputs(H,W)
            scalar_peak=max(scalar_peak,writer.check_output(H,W,out))
            phys_peak=np.maximum(phys_peak,np.max(abs(nominal-out[:,:4]),axis=0))
            mixtures=ctrl.mix(post[:,-1],cheap,out)
            probes.test(j,H,W,out)
            estimates=np.column_stack([g,x[:,10:],post,diagonal,b,cheap,nominal,out,mixtures])
            clips+=(clamp(estimates)!=estimates).astype('i8')
            features=f.transpose(1,0,2).reshape(3,32)
            record=np.column_stack([mu,scale,raw,w,m,features,alpha,delta,cheap[:,2],clamp(estimates)]).astype('<f8')
            actual=reader.settle(j,record,path)
            y=transform(actual,mu,scale)
            supervised=np.full(3,not anchor(j))
            credit.learn(j,y,b,supervised)
            ctrl.close(j,y,supervised)
            for k,v in [('inputs',batch),('states',state),('states',last_state),('raw',raw_h),
                        ('adapted',H),('masses',q),('native',signed),('word_grid',grid),('rows',W),
                        ('physical',out),('targets',actual),('arm_readout',np.column_stack([m,features,alpha,delta]))]:
                hashes[k].update(v.tobytes())
            for group in groups:hashes['heads'].update(np.concatenate(list(group.values()),axis=2).tobytes())
            if j%25==0 or j+1==N:print('sealed',j+1,file=sys.stderr,flush=True)
        updates=dict(api.stats)
        api.stats.clear()
        for i,v in enumerate(lanes):lanes[i]=api.move(v,first)
        check(lanes==[first]*3 and ctrl.next==credit.next==N and (credit.valid==609).all(),'completion')
        retention=probes.finish(writer)
        check(np.max(phys_peak)<1e-5 and native_peak<1e-10,'identity')
        return dict(plan=PLAN,sources=SOURCES,implementation=sources(),model=model.receipt(),steps=N,
                    receipt=reader.receipt(path),fields=FIELDS,leads=LEADS,arms=ARMS,methods=METHODS,
                    dispatches=3*N,supervised=credit.valid.tolist(),frames=N*3*51,full_passes=2*N,
                    retention=retention,gram=gram,changed_words=changes.tolist(),unchanged_rows=same.tolist(),
                    kkt=dict(credit.stats),native_peak=native_peak,physical_peak=phys_peak.tolist(),
                    independent_dot_peak=scalar_peak,materialized_bytes=written,clipped=clips.tolist(),
                    digest={k:v.hexdigest() for k,v in hashes.items()},
                    native=dict(read=api.rinfo,write=api.winfo,pack=writer.artifact,updates=updates,
                                restore=dict(api.stats),restored=3,pack_calls=written//4),
                    online=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private'):cli.add_argument(name,type=Path)
    args=cli.parse_args()
    print(json.dumps(issue(args.repo,args.weights,args.inputs,args.private),indent=2,sort_keys=True,allow_nan=False))
