"""Time-correlated, threshold-coupled first-hit observations with exactly rounded signed counts."""
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np


K_VALUES=(1,8,64,512)
SEED=81306333
REPS=32


def count_grid(k,q,u):
    return np.floor(k*q+1-u).astype('i4')


def actual_slots(k,q,u,rng,receiver):
    n=len(u);shift=rng.integers(0,k,size=u.shape)
    local_total=0;sizes=[];addrs=[]
    expected=count_grid(k,q[:,:32],u)-count_grid(k,q[:,32:],u)
    for a in range(0,n,120):
        sl=slice(a,a+120)
        # Independent random cyclic permutation restores uniform marginal ranks for each time slot.
        grid=((np.arange(k)[None,:,None]+shift[sl,None,:])%k+u[sl,None,:])/k
        pos=grid<=q[sl,:32][:,None,:];neg=grid<=q[sl,32:][:,None,:]
        local_total+=int(pos.sum()+neg.sum())
        mask=np.concatenate((pos&~neg,neg&~pos),axis=2)
        assert np.array_equal(mask[:,:,:32].sum(1).astype('i4')-mask[:,:,32:].sum(1).astype('i4'),expected[sl])
        sizes.append(mask.sum(2).astype('u1').ravel());addrs.append(np.nonzero(mask)[2].astype('u1'))
    sizes=np.concatenate(sizes);ids=np.concatenate(addrs)
    bits=((ids[:,None]>>np.arange(6,dtype='u1'))&1).astype('u1').ravel()
    raw=struct.pack('>4sIII',b'HSPE',n,k,len(ids))+sizes.tobytes()+np.packbits(bits,bitorder='little').tobytes()
    recv=subprocess.run([sys.executable,str(receiver),'receive'],input=raw,capture_output=True,check=True)
    c=np.load(io.BytesIO(recv.stdout),allow_pickle=False)
    signed=c[:,:32].astype('i4')-c[:,32:].astype('i4')
    assert np.array_equal(signed,expected)
    return signed,dict(underlying_positive_wall_events=local_total,net_address_events=len(ids),
                       same_cell_same_slot_cancelled_pairs=(local_total-len(ids))//2,
                       header=16,slot_count_bytes=len(sizes),packet_address_payload_bytes=len(raw)-16-len(sizes),
                       packet_bytes=len(raw),bytes_per_embedding=len(raw)/n,
                       payload_sha256=hashlib.sha256(raw).hexdigest(),all_receiver_signed_counts_exact=True)


def run(root,frames,captions,output):
    stage=root/'sign-replay-81306';work=stage/'physical-radial'
    sys.path.insert(0,str(root));sys.path.insert(0,str(work))
    import paired
    from dual_rail_events import biological_rails,EPS
    from gain_range_codec import port_model,financial_gain_bound
    _,port,_=port_model(root);sel=json.loads((work/'selection.json').read_bytes())
    seal=hashlib.sha256((work/'selection.json').read_bytes()).hexdigest()
    assert json.loads((work/'test.json').read_bytes())['seal']==seal
    width=sel['choices']['finance']['selected_width'];scale=sel['choices']['finance']['selected_scale']
    assert (width,scale)==(4,.5)
    im=np.load(frames)['image'].reshape(8000,-1).astype('f8');words=paired.lexical(root/'names.txt',captions)
    v,te,_=paired.cca(im,words);sign=json.loads((stage/'system/coordinates.json').read_bytes())['left_singular']['sign']
    z=np.concatenate([paired.center(v,6000)[7000:],paired.center(te,30000)[35000:]])*sign
    wall=port.transmit(port.activation(z,'finance',scale,width),width)
    p=port.hit(port.receiver_asset/wall-1);d=p-.5
    a=financial_gain_bound(port)/4;gain=a/(1-2*EPS)
    q,physics=biological_rails(d,port,a)
    pr,qr=q[:,:32],q[:,32:];g=pr-qr
    met,ref=paired.ranks(d[:1000],d[1000:]);assert abs(met['5']['mean']-.10965)<1e-12
    boot=np.random.default_rng(81306).integers(0,1000,(5000,1000))
    per_image={'ref':ref};report={};packet={}
    for k in K_VALUES:
        buf={arm:dict(r5=[],raw=[],mse=[],events=[],local=[]) for arm in ('single','dual')}
        fr={'single':np.mod(k*p,1.),'dual':np.mod(k*abs(g),1.)}
        for rep in range(REPS):
            rng=np.random.default_rng([SEED,k,rep]);u=rng.random(p.shape)
            S=count_grid(k,p,u);P=count_grid(k,pr,u);M=count_grid(k,qr,u)
            D=P-M
            assert np.all(np.abs(D-k*g)<=1+1e-12)
            if k==8 and rep==0:
                actual,packet=actual_slots(k,q,u,rng,work/'dual_rail_events.py');assert np.array_equal(actual,D)
            for arm,est,counts,local in [('single',S/k-.5,int(S.sum()),int(S.sum())),
                                         ('dual',gain*D/k,int(np.abs(D).sum()),int(P.sum()+M.sum()))]:
                w=buf[arm];score,arr=paired.ranks(est[:1000],est[1000:]);w['r5'].append(score['5']['mean']);w['raw'].append(arr)
                w['mse'].append(float(np.mean((est-d)**2)));w['events'].append(counts);w['local'].append(local)
                if k==8 and rep==0 and arm=='dual':packet['retrieval_r5']=score['5']['mean'];packet['per_image_sha256']=hashlib.sha256(arr.tobytes()).hexdigest()
        for arm,w in buf.items():
            key=arm+'_'+str(k);arr=np.mean(w['raw'],axis=0);per_image[key]=arr;diff=arr[:,1]-ref[:,1]
            factor=1. if arm=='single' else gain
            var=float(np.mean(fr[arm]*(1-fr[arm]))*(factor/k)**2)
            report[key]=dict(K=k,means_r5=w['r5'],mean_r5=float(np.mean(w['r5'])),mc_standard_error=float(np.std(w['r5'],ddof=1)/np.sqrt(REPS)),
                      delta=float(diff.mean()),paired_95=np.quantile(diff[boot].mean(1),[.025,.975]).tolist(),
                      expected_mse=var,observed_mse=float(np.mean(w['mse'])),worst_case_MSE_bound=(factor/(2*k))**2,
                      absolute_abs_error_bound=factor/k,observed_events=w['events'],local_events_before_cancellation=w['local'],
                      mean_transmitted_events_per_embedding=np.mean(w['events'])/len(d),mean_local_events_per_embedding=np.mean(w['local'])/len(d),
                      expected_transmitted_events_per_embedding=float(k*(p if arm=='single' else abs(g)).sum(1).mean()))
            print(key,report[key]['mean_r5'],report[key]['mean_transmitted_events_per_embedding'],flush=True)
    np.savez_compressed(output.with_suffix('.npz'),**per_image)
    result=dict(selection_sha256=seal,physical=physics,reference=met,rows=report,actual_K8_packet=packet,
                       per_image_sha256=hashlib.sha256(output.with_suffix('.npz').read_bytes()).hexdigest())
    with output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')


if __name__=='__main__':run(*(Path(s) for s in sys.argv[1:]))
