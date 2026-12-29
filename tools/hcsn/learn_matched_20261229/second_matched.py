"""Replay committed frames, reconstruct all adapted hidden vectors and check older anchors."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from energy import (ARMS,HEADER,LEADS,METHODS,N,OFFSET,PARENT,RECORD,SCALE,STRIDE,WINDOW,
                    Reader,anchor,cache_model,check,clamp,decode,hints,inspect_files,
                    np,row,sha,transform)
from controller import Control,basis,outputs,read
from matched import sources


def await_bytes(path,requested,follow):
    until=time.monotonic()+1800
    while not path.exists() or path.stat().st_size<requested:
        if not follow or time.monotonic()>until:raise ValueError('missing completed frame')
        time.sleep(1.)


def replay(repo,weights,inputs,private,receipt,follow=False):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import Model,dct_modes,encode
    model=cache_model(weights)
    B,gram=basis(model,dct_modes)
    check(model.expected==PARENT,'model')
    ctrl=Control(dct_modes)
    fields,rows=inspect_files(inputs)
    width=HEADER.size+8*np.prod(RECORD)+32
    window=np.empty((WINDOW+N*STRIDE,7))
    seen=0
    chain=sha256()
    prefix=sha256()
    digests={name:sha256() for name in ('inputs','states','heads','raw','adapted','masses',
                                       'word_grid','rows','physical','targets','arm_readout')}
    archive=private/'sealed.bin'
    retention=sha256()
    anchors={}
    old=[]
    previous=np.zeros(3)
    state=None
    frozen=None
    calls=checks=0
    seals=[]
    await_bytes(archive,int(width),follow)
    with archive.open('rb') as data:
        for j in range(N):
            await_bytes(archive,int((j+1)*width),follow)
            packet=data.read(int(width))
            end=WINDOW+STRIDE*j
            for t in range(seen,end):
                prefix.update(rows[t]+b'\n')
                window[t]=decode(fields,rows[t])[1]
            seen=end
            check(HEADER.unpack_from(packet)==(j,end,prefix.digest(),chain.digest()),'sequence')
            seal=sha256(packet[:-32]).digest()
            check(seal==packet[-32:],'complete frame')
            seals.append(seal.hex())
            chain.update(seal)
            record=np.frombuffer(packet,dtype='<f8',offset=HEADER.size,count=int(np.prod(RECORD))).reshape(RECORD)
            p=record[:,OFFSET:]
            x=p[:,:12]
            q=np.array([row(np.maximum(v,2.**-80))[0] for v in record[:,12:24]],dtype='<u8')
            b=p[:,19]
            current=window[end-WINDOW:end]
            mu=current.mean(axis=0)
            sd=np.sqrt(current.var(axis=0)+1e-8)
            frames=(2*transform(current[-STRIDE:],mu,sd)-1)[:,[0,1,2,5]]
            desired=ctrl.start(j,hints(x,b,previous),frames,b,q,B)
            grid=np.ascontiguousarray(np.rint(desired*SCALE),dtype='<i8')
            W=np.asarray(grid.astype(np.longdouble)/(2.**61),dtype='<f4')
            batch=np.zeros((3,STRIDE,16),'<f4')
            batch[:,:,:4]=frames
            batch[:,-1,4:]=2*x-1
            encoded=encode(batch)
            if state is not None:state[:,:,3:]=.5
            computed=[]
            for inp,prior in [(np.concatenate([encoded,encoded]),state),(encoded[:,-1:].copy(),None)]:
                if j%128==0 or j==N-1:
                    result=model.forward(inp,prior)
                    check(model.last_digest==PARENT,'boundary digest')
                    checks+=1
                else:result=Model.forward(model,inp,prior)
                calls+=1
                check(len(model.cache)==len(model.used)==208 and model.used==set(model.cache),'coverage')
                if frozen is None:frozen={k:id(v) for k,v in model.cache.items()}
                check(all(id(v)==frozen[k] and not v.flags.writeable for k,v in model.cache.items()),'cache')
                computed.append(result)
            (seq,heads,state),(last,last_heads,last_state)=computed
            raw=np.stack([last[:,-1],seq[3:,-1],seq[:3,-1]])
            H,nominal,cheap,m,f,delta,alpha=ctrl.adapt(encoded,raw,x,B)
            outputs_now=outputs(H,W)
            mix=ctrl.mix(p[:,17],cheap,outputs_now)
            adapted=f.transpose(1,0,2).reshape(3,32)
            reads=np.column_stack([m,adapted,alpha,delta])
            check(np.array_equal(reads,record[:,24:80]),'calibration state')
            check(np.array_equal(clamp(np.column_stack([cheap,nominal,outputs_now,mix])),p[:,20:]),'score values')
            # Re-read anchors one at a time rather than using the issuer's stacked reduction.
            for earlier in old:
                value=np.sum(earlier*W[:,:,:1024],axis=2,dtype='<f4')+W[:,:,1024]
                retention.update(value.tobytes())
            if anchor(j):
                old.append(H.copy())
                anchors[str(j)]=sha(H.tobytes()+W.tobytes()+outputs_now.tobytes())
            # Never consume an outcome until that forecast and its paired controls have been verified.
            actual=np.asarray([decode(fields,rows[end+h-1])[1][0] for h in LEADS],dtype='<f8')
            y=transform(actual,record[:,0],record[:,1])
            mask=np.full(3,not anchor(j))
            ctrl.close(j,y,mask)
            previous=np.where(mask,y-b,0.)
            for k,v in [('inputs',encoded),('states',state),('states',last_state),('raw',raw),
                        ('adapted',H),('masses',q),('word_grid',grid),('rows',W),
                        ('physical',outputs_now),('targets',actual),('arm_readout',reads)]:
                digests[k].update(v.tobytes())
            for group in (heads,last_heads):digests['heads'].update(np.concatenate(list(group.values()),axis=2).tobytes())
            if j%25==0 or j+1==N:print('replayed',j+1,file=sys.stderr,flush=True)
    await_bytes(receipt,1,follow)
    report=json.loads(receipt.read_bytes())
    check(report['implementation']==sources() and report['receipt']['seals']==seals,'issuer')
    compared={k:v.hexdigest() for k,v in digests.items()}
    for k,v in compared.items():check(report['digest'][k]==v,k)
    check(report['retention']['probes']==retention.hexdigest() and
          report['retention']['anchors']==anchors,'retained state')
    return dict(receipt=sha(receipt.read_bytes()),program=sha(Path(__file__).read_bytes()),
                model=model.receipt(),full_passes=calls,checked_full_hashes=checks,gram=gram,
                verified=compared,anchor_reads=retention.hexdigest(),restorable=len(anchors),
                shared_controller=True,shared_forward=True,reran_hia=False,
                independent_weight_cast=True,online=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private','receipt'):cli.add_argument(name,type=Path)
    cli.add_argument('--follow',action='store_true')
    args=cli.parse_args()
    print(json.dumps(replay(args.repo,args.weights,args.inputs,args.private,args.receipt,args.follow),
                     indent=2,sort_keys=True,allow_nan=False))
