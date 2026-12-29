"""Post hoc dimensional ablation of the written speech stem on the frozen 720 clips."""
from pathlib import Path
import json,sys,subprocess,time,tempfile
import numpy as np
from ..spoken_graph_20261229 import run as panels
from ..standalone_20261228.hcsn import dct_modes,renewal,PINS
from ..spoken_digits_20261229.front import need,digest
from ..spoken_digits_20261229.edit import CONTRAST

SPECS={'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}
BASE=Path(__file__).resolve().parents[3]/'research/hcsn_speech720_20261229'


def latent(x,layers,correction=None):
    t=time.monotonic()
    a=np.concatenate((x,np.sqrt(1.-x*x)),axis=-1).astype(float)
    r=np.zeros_like(a)
    theta=np.log(np.array([(.91-.05)/(1-.91),(.135-.05)/(1-.135)]))
    clock=np.broadcast_to(np.repeat(theta,16).reshape(1,1,32),a.shape)
    energy=(a*a).sum(axis=-1,keepdims=True)
    for k in range(layers):
        norm=np.sqrt((energy+(r*r).sum(axis=-1,keepdims=True))/64+1e-6)
        d=.2*a[:,:,:16]
        if k==0 and correction is not None:
            d=d+np.tile(a@correction.T,(1,1,4))
        d=np.concatenate((d,d),axis=-1)/norm
        y,_=renewal(d,clock)
        z,_=renewal(-d,clock)
        r+=(y-z)/((2*layers)*CONTRAST)
    out=np.ascontiguousarray(r,dtype='<f4')
    need(np.isfinite(out).all(),'finite projection')
    return out,time.monotonic()-t


def reduce(x,folder,root,base):
    simple,secs=latent(x,24)
    modes={'shared':simple}
    stats=dict(shared_seconds=secs,shared=digest(simple.data),modes={})
    for tag,(width,layers) in SPECS.items():
        old=np.load(folder/tag/'codes.npy',allow_pickle=False)
        pin=json.loads((BASE/tag/'MODEL.json').read_bytes())
        need(pin['front']==digest(x.data) and pin['output']==base[tag]==digest(old.data),'code identity')
        f=root/'drive'/tag/'factors.npy'
        need(digest(f.read_bytes())==PINS[tag][2],'first layer')
        coeff=np.load(f,allow_pickle=False)
        need(coeff.shape==(4,width),'rank')
        first=(coeff@dct_modes(width,range(1,33)).T)*(np.sqrt(width)/8.)
        corrected,elapsed=latent(x,layers,first)
        modes[tag]=corrected
        def err(pred):
            fresh=pred.astype(float)
            gap=old.astype(float)-fresh
            return dict(relative_l2=float(np.sqrt((gap*gap).sum()/(old.astype(float)**2).sum())),
                max_abs=float(np.abs(gap).max()),rmse=float(np.sqrt((gap*gap).mean())),
                nonidentical=int((old.view('<u4')!=pred.view('<u4')).sum()))
        stats['modes'][tag]=dict(first=digest(first.data),first_scalars=first.size,
             first_max=float(abs(first).max()),turns=layers,seconds=elapsed,shared=err(simple),
             projected=err(corrected),projected_digest=digest(corrected.data),
             physical=digest(old.data),values=old.size)
    return modes,stats


def scores(a,b):
    stat=dict(same=0,cross=0,same_changed=0,cross_changed=0,wins=0,lost=0)
    for fold,(pred,base) in enumerate(zip(a,b,strict=True)):
        need(len(pred)==len(base)==360,'fold length')
        for i,(v,w) in enumerate(zip(pred,base,strict=True)):
            cross=i//120==fold
            key='cross' if cross else 'same'
            target=str((i//6)%10)
            stat[key]+=int(v==target)
            stat[key+'_changed']+=int(v!=w)
            if cross:
                stat['wins']+=int(v==target and w!=target)
                stat['lost']+=int(v!=target and w==target)
    return stat


def main(root,folder):
    raw=panels.predict(folder,True)
    seal=digest(panels.canonical(raw))
    primary='d2e54c3742670860831099e32033155a9ecdc7f9e05e43972671555bc4c3c4c2'
    local='ca5f04cc13acfeff566cb3ef5614c35ce835a9124528f97ebb8c59566ab17d45'
    need(seal in (primary,local),'pinned baseline')
    need(raw['hia']['artifact_sha256']=='4b383e7c7ab3dd0978793705ea306f8b4bfa5ddba23fb1cfdfc0c3c816812ad9','binary')
    # Compare a separate copy of the metadata. The actual receipt is never altered.
    ref={**raw,'hia':{**raw['hia'],'implementation_sha256':'9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'}}
    need(digest(panels.canonical(ref))==primary,'all fields except compiler implementation identity')
    print('reference equality checked before analysis',flush=True)
    x=np.load(folder/'front.npy',allow_pickle=False)
    need(digest(x.data)==raw['bindings']['front'],'front')
    modes,stats=reduce(x,folder,root,raw['bindings'])
    # The fourth input slot, previously original, now carries the shared 24-layer ablation.
    # The panel labels are only wire names, listed explicitly in the returned map.
    roles={'original':'shared',**{s:s for s in SPECS}}
    packed=x.tobytes()+b''.join(modes[k].tobytes() for k in roles.values())
    new=[]
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)
        mapper=panels.mapper(work)
        binary=work/'field'
        subprocess.run(['g++',*raw['flags'],str(panels.HERE/'field.cpp'),'-ldl','-o',str(binary)],check=True)
        need(digest(binary.read_bytes())==raw['executable'] and mapper.info==raw['hia'],'runtime')
        for fold in range(3):
            dest=work/str(fold);dest.mkdir()
            out=subprocess.check_output([str(binary),'720',str(fold),str(work/'spoken_drive.so')],
                                         cwd=dest,input=packed)
            new.append(panels.parse(out,dest))
    get=lambda z,key:[row['predictions'][key] for row in z]
    prior=raw['folds']
    for arm in ('raw.joint','smooth.joint','nearest','dtw'):
        need(get(new,arm)==get(prior,arm),'protected control path')
    results={}
    for tag in SPECS:
        item={}
        for arm in ('mean','dual','joint','inverse','fast','slow'):
            exact=get(prior,tag+'.'+arm)
            item[arm]={'full':scores(exact,exact),'projected':scores(get(new,tag+'.'+arm),exact),
                       'shared':scores(get(new,'original.'+arm),exact)}
        results[tag]=item
    print(json.dumps(dict(predeclared=False,fresh_blind_evidence=False,source=seal,primary=primary,hia=raw['hia'],
        counterfactual_input_sha256=digest(packed),wire=roles,stats=stats,accuracy=results,
        control_agreement=True,projected_margins=sum(row['hia_calls'] for row in new),
        cpu_only=True,weights_replaced=False),sort_keys=True,indent=2))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
