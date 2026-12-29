"""Rebuild every recurrent word from the physical tensors, independent of the owner and controller."""
import argparse
from contextlib import contextmanager
import ctypes as ct
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
from pack import REPO,HERE,formulate
from verify import REPORT, NAMES
from reconcile import read_output
from archive import archive,read,features,physical
from evidence import new_header,heads_after
from oracle import (Q,Z,word,raw_digest,require,channels,project,header,configuration,transition,
                    identity,SCOPE,OBJECTIVE)


@contextmanager
def independent(system):
    with tempfile.TemporaryDirectory() as temp:
        output=Path(temp)/'state.so'
        prior=read(REPO/'tools/hcsn/owner_hia_20261228/mirror.c',
                   '3c4c1a786a02e05cfba33e7fe7c6d12101ead8055633157fdc27f98a615b3c93')
        prelude=Path(temp)/'reduced.h'
        prelude.write_bytes(prior.split(b'enum { D =')[0])
        flags=['-include',str(prelude)] if not system else []
        subprocess.run(['cc',*flags,'-std=c11','-O3','-fPIC','-shared','-fno-fast-math','-ffp-contract=off',
                        '-fexcess-precision=standard','-fno-builtin',str(HERE/'state.c'),'-lm',
                        '-o',str(output)],check=True)
        lib=ct.CDLL(str(output))
        array=np.ctypeslib.ndpointer(dtype='<f4',flags='C_CONTIGUOUS')
        for name,integers,arrays in [('linear',2,4),('normal',1,2),('residual',2,2),('path',1,5)]:
            fn=getattr(lib,name)
            fn.argtypes=[ct.c_int]*integers+[array]*arrays
            fn.restype=None
        yield lib


def trajectory(size,models,supplement,x,system=False):
    path=REPO/'tools/hcsn/standalone_20261228/hcsn.py'
    read(path,'796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c')
    spec=importlib.util.spec_from_file_location('physical_read',path)
    stem=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stem)
    model=stem.Model(models,supplement,size,'first')
    n,d=model.layers,model.width
    buf=lambda:np.empty((16,d),dtype='<f4')
    frames=np.empty((16,n,2,d),dtype='<f4')
    with independent(system) as lib:
        def affine(site,y):
            out=buf()
            w=model.tensor(site+'.weight')
            b=model.tensor(site+'.bias')
            require(y.shape[0]==16 and w.shape==(d,y.shape[1]) and b.shape==(d,),'shape')
            lib.linear(d,y.shape[1],y,w,b,out)
            return out
        h=affine('input_projection',np.asarray(x,dtype='<f4')/np.float32(Q))
        norm=buf()
        track=np.empty((16,2,d),'<f4')
        signal=buf()
        for layer in range(n):
            site=f'blocks.{layer}.'
            lib.normal(d,h,norm)
            args=[affine(site+suffix,norm) for suffix in ['drive','time','gate']]
            lib.path(d,*args,track,signal)
            frames[:,layer]=track
            lib.residual(d,n,h,affine(site+'out',signal))
        require(np.max(np.abs(h))<=8 and (frames>=0).all() and (frames<=1).all(),'finite state')
        require(model.modified=={'blocks.0.drive.weight'} and len(model.used)==8*n+2,'all layers')
        return np.rint(h.astype(float)*Q).astype('<i8'),frames


def check_all(mode,models,supplement,result,system=False,capture=None):
    bridge=mode=='BRIDGE'
    size=next((k for k,v in NAMES.items() if v==mode),'0.1B')
    _,ctx,pins=formulate(size,models)
    ev=ctx['evidence']
    if bridge:
        y=ev['y']
    else:
        y=json.loads(read(REPO/'research/hcsn_brier_guard_20261228/reserve/panel.json',
            'd211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771'))[0]['y'][:16]
        if mode=='WIDE':
            pins=[]
            ev=archive(REPO,models,pins)
    x=list(features(y))
    require(raw_digest(np.array(x,dtype='<i8').tobytes()).hex()==ev['inputs']==result['inputs'],'features')
    h,states=trajectory(size,models,supplement,x,system)
    old=physical(models,size)
    head=raw_digest(old)
    coeff=channels(old,ctx['D'])
    binary=bytes.fromhex(result['binary'])
    stamp=identity(bytes.fromhex(ev['weights']),head,binary)
    journal=header(configuration(head))
    last=None
    previous=Z
    prefixes=[]; proofs=[]
    values=[]; lags=[]; frames=[]
    for n,(step,hidden,physical_state) in enumerate(zip(x,h,states,strict=True),1):
        g=2 if bridge and n>8 else 1
        if n==9 and bridge:
            child,_=heads_after(old,sum(y[:4]))
            head=raw_digest(child)
            coeff=channels(child,ctx['D'])
            child_id=raw_digest(b'hcsn-snapshot-v1',bytes.fromhex(ev['second']),configuration(head,2),
                                binary,SCOPE,OBJECTIVE,struct.pack('<Q',2))
            stamp=raw_digest(b'hcsn-bridge-denoland/deno-254549617-v1',stamp,child_id,
                             previous.hex().encode(),raw_digest(journal).hex().encode())
            journal=new_header(configuration(head,2),last['after'])
        scores=project(coeff,hidden.tolist())
        values.append(scores)
        lags.append(last['forecast'] if last else [0]*8)
        last=transition(head,n,step,scores,last,g)
        data=b'HCSNFR01'+stamp+struct.pack('<Q',n)+last['after']+last['prefix']
        data+=struct.pack('<8q',*last['forecast'])+physical_state.tobytes()
        frame=data+raw_digest(data)
        after=journal+last['frame']
        capsule=b''.join((b'PREDWAL1',word(n),previous,raw_digest(journal),raw_digest(after),
                          last['prefix'],last['token'],last['frame'],frame))
        proofs.append(raw_digest(capsule).hex())
        if capture is not None and n in (8,9,10):
            capture[n]=(frame,after,capsule)
        previous=raw_digest(frame)
        frames.append(previous.hex())
        journal=after
        prefixes.append(raw_digest(journal).hex())
    logits=raw_digest(np.asarray(values,'<i8').tobytes()).hex()
    lag=raw_digest(np.asarray(lags,'<i8').tobytes()).hex()
    hidden=raw_digest(h.tobytes()).hex()
    def agreed(a,b):
        return [i for i,(x,y) in enumerate(zip(a,b,strict=True),1) if x==y]
    witnesses=agreed(frames,[z['frame'] for z in result['committed']])
    intents=agreed(proofs,result['intents' if bridge else 'seals'])
    journal_matches=agreed(prefixes,pins)
    passed=(logits==result['logits'] and lag==result['lag'] and
            (not bridge or hidden==result['hidden']) and len(witnesses)==len(intents)==len(journal_matches)==16)
    return dict(mode=mode,size=size,states_shape=list(states.shape),words=states.size,
                state_sha256=raw_digest(states.tobytes()).hex(),hidden_q24=hidden,logits_q24=logits,
                lag_q24=lag,frames_matching=witnesses,intents_matching=intents,prefixes_matching=journal_matches,
                implementation='system' if system else 'owner_hia/reduced',
                physical_states_stored=False,passed=passed)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['WIDE',*NAMES.values()])
    p.add_argument('models',type=Path)
    p.add_argument('supplement',type=Path)
    p.add_argument('--result',type=Path)
    p.add_argument('--system',action='store_true')
    a=p.parse_args()
    default=REPORT/(a.mode+'.json') if a.mode!='WIDE' else REPO/'research/hcsn_owner_wal_20261228/WIDE.json'
    proof=check_all(a.mode,a.models,a.supplement,read_output(a.result or default),a.system)
    print(json.dumps(proof,indent=2))
    require(proof['passed'] or a.system,'no physical equality for this math backend')
