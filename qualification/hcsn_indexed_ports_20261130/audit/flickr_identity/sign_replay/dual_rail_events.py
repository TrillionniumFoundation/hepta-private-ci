"""Two strictly positive physical first-passage rails and an event-address wire replay."""
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq


EPS=1/64
K_VALUES=(1,8,64,512)
REPS=32
HEADER=struct.Struct('>4sIII')


def event_receiver():
    raw=sys.stdin.buffer.read()
    magic,n,k,events=HEADER.unpack_from(raw)
    assert (magic,n,k)==(b'HSPE',6000,8)
    nslots=n*k
    sizes=np.frombuffer(raw,offset=HEADER.size,count=nslots,dtype='u1')
    assert np.max(sizes)<=64 and int(sizes.sum())==events
    address=np.frombuffer(raw,offset=HEADER.size+nslots,dtype='u1')
    assert len(address)==(6*events+7)//8
    plane=np.unpackbits(address,bitorder='little')[:6*events].reshape(-1,6)
    ids=plane@(1<<np.arange(6))
    slot=np.repeat(np.arange(nslots,dtype='i4'),sizes)
    counts=np.bincount((slot//k)*64+ids,minlength=n*64).reshape(n,64)
    out=io.BytesIO();np.save(out,counts.astype('u1'),allow_pickle=False)
    sys.stdout.buffer.write(out.getvalue())


def physical_event_packet(q):
    rng=np.random.default_rng([81306222,8,0])
    count=np.zeros((6000,64),'u1');slot_counts=[];ids=[]
    for start in range(0,6000,120):
        part=q[start:start+120]
        mask=rng.random((len(part),8,64))<part[:,None,:]
        count[start:start+len(part)]=mask.sum(1)
        slot_counts.append(mask.sum(2).astype('u1').ravel())
        ids.append(np.nonzero(mask)[2].astype('u1'))
    sizes=np.concatenate(slot_counts);addresses=np.concatenate(ids)
    bits=((addresses[:,None]>>np.arange(6,dtype='u1'))&1).astype('u1').ravel()
    wire=HEADER.pack(b'HSPE',6000,8,len(addresses))+sizes.tobytes()+np.packbits(bits,bitorder='little').tobytes()
    r=subprocess.run([sys.executable,str(Path(__file__).resolve()),'receive'],input=wire,capture_output=True,check=True)
    got=np.load(io.BytesIO(r.stdout),allow_pickle=False)
    assert np.array_equal(got,count)
    shown=dict(source='actual ordered per-slot independent Bernoulli draws',events=len(addresses),bytes=len(wire),
               bytes_per_embedding=len(wire)/6000,header_bytes=HEADER.size,
               slot_count_bytes=len(sizes),address_bits_per_event=6,raw_address_payload_bytes=len(wire)-HEADER.size-len(sizes),
               sha256=hashlib.sha256(wire).hexdigest(),receiver_counts_exact=True,raw_slot_count=48000,
               dense_spike_slots_per_embedding=512,dense_packed_bytes_per_embedding=64)
    return got,shown


def biological_rails(data,port,amplitude):
    from scipy.optimize import brentq
    plus=EPS+(1-2*EPS)*np.maximum(data,0)/amplitude
    minus=EPS+(1-2*EPS)*np.maximum(-data,0)/amplitude
    target=np.c_[plus,minus]
    assert target.min()>=EPS-1e-10 and target.max()<=1-EPS+1e-10
    lo=brentq(lambda x:port.hit(x)-(1-EPS),0,2,xtol=1e-14)
    hi=brentq(lambda x:port.hit(x)-EPS,0,2,xtol=1e-14)
    x=np.linspace(lo,hi,32769);prob=port.hit(x)
    assert np.all(np.diff(prob)<0)
    inv=PchipInterpolator(prob[::-1],x[::-1])
    walls=port.receiver_asset/(1+inv(target))
    hit=port.hit(port.receiver_asset/walls-1)
    assert np.all(walls>0) and np.max(abs(hit-target))<1e-10
    return hit,dict(asset=port.receiver_asset,margin_domain=[lo,hi],all_wall_values_positive=bool(np.all(walls>0)),
                    observed_boundary_min=float(walls.min()),observed_boundary_max=float(walls.max()),
                    observed_rail_hit_min=float(hit.min()),observed_rail_hit_max=float(hit.max()),
                    max_error_independent_receiver=float(np.max(abs(hit-target))),
                    physical_wall_scalars=walls.size,asymptotic_signed_amplitude=amplitude,per_rail_floor=EPS)


def run(root,frames,captions,output):
    stage=root/'sign-replay-81306';work=stage/'physical-radial'
    sys.path.insert(0,str(root));sys.path.insert(0,str(work))
    import paired
    from gain_range_codec import port_model,financial_gain_bound
    _,port,_=port_model(root)
    sel=json.loads((work/'selection.json').read_bytes());held=json.loads((work/'test.json').read_bytes())
    seal=hashlib.sha256((work/'selection.json').read_bytes()).hexdigest();assert held['seal']==seal
    width=sel['choices']['finance']['selected_width'];scale=sel['choices']['finance']['selected_scale']
    assert (width,scale)==(4,.5)
    im=np.load(frames)['image'].reshape(8000,-1).astype('f8');words=paired.lexical(root/'names.txt',captions)
    v,te,_=paired.cca(im,words);sign=json.loads((stage/'system/coordinates.json').read_bytes())['left_singular']['sign']
    z=np.concatenate([paired.center(v,6000)[7000:],paired.center(te,30000)[35000:]])*sign
    original=port.transmit(port.activation(z,'finance',scale,width),width)
    p=port.hit(port.receiver_asset/original-1)
    amplitude=financial_gain_bound(port)/4
    gain=amplitude/(1-2*EPS)
    q,physical=biological_rails(p-.5,port,amplitude)
    ref_metric,per=paired.ranks(p[:1000]-.5,p[1000:]-.5);assert abs(ref_metric['5']['mean']-.10965)<1e-10
    per_image={'reference':per};results={}
    meand=q.sum(1).mean();var_single=float(np.mean(p*(1-p)))
    var_dual=float(np.mean((q[:,:32]*(1-q[:,:32])+q[:,32:]*(1-q[:,32:]))*gain**2))
    boot=np.random.default_rng(81306).integers(0,1000,(5000,1000))
    for k in K_VALUES:
        scores=[];errors=[];spikes=[];per_rep=[]
        for rep in range(REPS):
            if k==8 and rep==0:
                counts,packet=physical_event_packet(q)
            else:
                rng=np.random.default_rng([81306222,k,rep]);counts=rng.binomial(k,q)
            estimates=gain*(counts[:,:32].astype('f8')-counts[:,32:].astype('f8'))/k
            metrics,a=paired.ranks(estimates[:1000],estimates[1000:])
            scores.append(metrics['5']['mean']);per_rep.append(a)
            errors.append(float(np.mean((estimates-(p-.5))**2)));spikes.append(int(np.sum(counts)))
            if k==8 and rep==0:packet['receiver_r5']=metrics['5']['mean'];packet['receiver_imagewise_sha256']=hashlib.sha256(a.tobytes()).hexdigest()
        avg=np.mean(per_rep,axis=0);delta=avg[:,1]-per[:,1]
        per_image[str(k)]=avg
        results[str(k)]=dict(means_r5=scores,mean_r5=float(np.mean(scores)),mc_standard_error=float(np.std(scores,ddof=1)/np.sqrt(REPS)),
                 mean_delta=float(delta.mean()),image_paired_95=np.quantile(delta[boot].mean(1),[.025,.975]).tolist(),
                 mse_observed=float(np.mean(errors)),mse_expected=var_dual/k,single_rail_mse_expected=var_single/k,
                 events_by_repeat=spikes,events_observed_mean_per_embedding=float(np.mean(spikes)/6000),events_expected_per_embedding=meand*k,
                 one_rail_expected_per_embedding=float(np.mean(p)*32*k),dense_binary_slots_per_embedding=64*k)
        print(k,float(np.mean(scores)),float(np.mean(spikes)/6000),flush=True)
    np.savez_compressed(output.with_suffix('.npz'),**per_image)
    out=dict(selection_sha256=seal,reference_r5=ref_metric['5']['mean'],physical=physical,rows=results,physical_address_packet=packet,
             ratio_dual_to_one_rail_variance=var_dual/var_single,per_image_sha256=hashlib.sha256(output.with_suffix('.npz').read_bytes()).hexdigest())
    with output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')


if __name__=='__main__':
    if sys.argv[1]=='receive':event_receiver()
    else:run(*(Path(v) for v in sys.argv[1:]))
