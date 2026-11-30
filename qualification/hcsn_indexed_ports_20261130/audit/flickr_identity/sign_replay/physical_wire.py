"""Reprice raw boundary packets in an isolated process and measure reference perturbations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time
import numpy as np


HEADER=struct.Struct('>4sBBI32s')
SHIFTS=(-.05,-.01,0.,.01,.05)


def digest(raw):return hashlib.sha256(raw).hexdigest()


def port_for(root):
    sys.path.insert(0,str(root));sys.path.insert(0,str(root/'sign-replay-81306/physical-radial'))
    import paired
    from radial_wall import RadialBoundaryPort
    table=(root/'price_table.json').read_bytes()
    return paired,RadialBoundaryPort(paired.Boundary(json.loads(table)),json.loads(table)),bytes.fromhex(digest(table))


def pack(walls,port,codec):
    if codec==64:return np.asarray(walls,dtype='<f8').tobytes()
    n=2**codec-1
    q=np.rint((walls-port.minimum)*n/(port.maximum-port.minimum)).clip(0,n).astype(np.uint16).ravel()
    if codec==8:return q.astype('u1').tobytes()
    v=q.reshape(-1,2);out=np.empty((len(v),3),dtype=np.uint8)
    out[:,0]=v[:,0]>>4
    out[:,1]=((v[:,0]&15)<<4)|(v[:,1]>>8)
    out[:,2]=v[:,1]&255
    return out.tobytes()


def unpack(raw,port,codec):
    if codec==64:return np.frombuffer(raw,dtype='<f8').reshape(-1,32)
    src=np.frombuffer(raw,dtype=np.uint8)
    if codec==8:code=src
    else:
        v=src.astype(np.uint16).reshape(-1,3)
        code=np.stack([(v[:,0]<<4)|(v[:,1]>>4),((v[:,1]&15)<<8)|v[:,2]],axis=1).ravel()
    return (port.minimum+code.astype(np.float64)*(port.maximum-port.minimum)/(2**codec-1)).reshape(-1,32)


def receiver(root,fd,dest):
    _,port,table_hash=port_for(root);start=time.perf_counter()
    with socket.socket(fileno=fd) as soc:
        with soc.makefile('rb') as stream:
            header=stream.read(HEADER.size);magic,codec,width,n,received_hash=HEADER.unpack(header)
            if magic!=b'HBW1' or received_hash!=table_hash or codec not in (8,12,64) or width not in (1,2,4,8,16,32) or n!=6000:raise ValueError('package configuration')
            expected_bytes=n*32*codec//8
            body=stream.read(expected_bytes)
            if len(body)!=expected_bytes or stream.read(1):raise ValueError('package body')
    received=time.perf_counter()
    w=unpack(body,port,codec);base=port.receiver_asset
    arrays={}
    for shift in SHIFTS:
        margin=(1+shift)*base/w-1
        assert np.all(margin>0) and np.all(margin<2)
        arrays[str(shift)]=(port.hit(margin)-.5)*(4*np.sqrt(width))
    np.savez(dest,**arrays)
    print(json.dumps(dict(codec=codec,bytes=HEADER.size+len(body),body_sha256=digest(body),header_bytes=HEADER.size,
                          receive_s=received-start,decode_and_read_five_references_s=time.perf_counter()-received)))


def parent(root,frames,captions,output):
    original,port,table_hash=port_for(root)
    study=root/'sign-replay-81306/physical-radial'
    expected=json.loads((study/'test.json').read_bytes())
    seal=json.loads((study/'selection.json').read_bytes())
    assert digest((study/'selection.json').read_bytes())==expected['seal']
    width=seal['choices']['finance']['selected_width'];scale=seal['choices']['finance']['selected_scale']
    cc=json.loads((root/'sign-replay-81306/system/coordinates.json').read_bytes())
    image=np.load(frames)['image'].reshape(8000,-1).astype('f8')
    text=original.lexical(root/'names.txt',captions)
    image,text,_=original.cca(image,text);sg=np.array(cc['left_singular']['sign'])
    x=np.concatenate([original.center(image,6000)[7000:],original.center(text,30000)[35000:]])*sg
    then=time.perf_counter();latent=port.activation(x,'finance',scale,width);w=port.transmit(latent,width)
    upstream=time.perf_counter()-then
    phases={};full={}
    with tempfile.TemporaryDirectory() as temp:
        for codec in (64,8,12):
            source,peer=socket.socketpair()
            artifact=Path(temp)/(str(codec)+'.npz')
            proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'recv',str(root),str(peer.fileno()),str(artifact)],
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,pass_fds=(peer.fileno(),))
            peer.close()
            with source:
                start=time.perf_counter();body=pack(w,port,codec);head=HEADER.pack(b'HBW1',codec,width,len(w),table_hash)
                source.sendall(head+body);source.shutdown(socket.SHUT_WR)
            stdout,err=proc.communicate(timeout=90)
            if proc.returncode:raise RuntimeError(err.decode()[-1800:])
            tr=json.loads(stdout);assert tr['body_sha256']==digest(body) and tr['bytes']==len(body)+HEADER.size
            decoded=np.load(artifact);bench=[];p0=port.receive(w if codec==64 else port.quantize(w,codec),width)
            zero=decoded['0.0'];assert np.max(abs(zero-p0))<1e-12
            for shift in SHIFTS:
                a=decoded[str(shift)]
                m,per=original.ranks(a[:1000],a[1000:])
                bench.append(dict(shift=shift,mean_r5=m['5']['mean'],max_probability_offset=float(np.max(abs(a-zero))/(4*np.sqrt(width))),
                                  rms_probability_offset=float(np.sqrt(np.mean((a-zero)**2))/(4*np.sqrt(width)))))
                if shift==0:
                    label='finance_'+('float64' if codec==64 else str(codec));full[codec]=per
                    assert abs(m['5']['mean']-expected['results'][label]['metrics']['5']['mean'])<1e-12
            phases[codec]=dict(transport=tr,body_bytes=len(body),bytes_per_32_walls=32*codec//8,scores=bench,
                                max_coordinate_reconstruction_diff_from_original_fixture=float(np.max(abs(zero-p0))))
    grid=np.linspace(port.minimum,port.maximum,1001)
    minmax=[]
    for eps in (.01,.05):
        lower=port.hit((1+eps)*port.receiver_asset/grid-1);upper=port.hit((1-eps)*port.receiver_asset/grid-1)
        dif=(upper-lower)/2.;i=int(np.argmax(dif))
        minmax.append(dict(fractional_reference_uncertainty=eps,worst_lower_bound_on_abs_hit_probability=float(dif[i]),
                           witness_observed_wall=float(grid[i]),two_possible_probabilities=[float(lower[i]),float(upper[i])]))
    result=dict(frozen_selection=expected['seal'],selected_width=width,selected_scale=scale,upstream_activation_inverse_s=upstream,
                phases=phases,registered_setup='fixed nominal asset and financially calibrated receiver, 32 scalar walls per sample',
                minimax=minmax)
    with output.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({k:v['scores'] for k,v in phases.items()}),flush=True)


if __name__=='__main__':
    if sys.argv[1]=='recv':
        receiver(Path(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]))
    else:parent(*(Path(v) for v in sys.argv[2:]))
