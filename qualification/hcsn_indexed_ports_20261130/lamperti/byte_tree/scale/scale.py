"""Match the original T4 stream and score the full corpus with exact conditional boundary trees."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import zipfile

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
try:
    from tree import Port,quantize
except ImportError:
    from byte_tree import Port,quantize

SEEDS=(38071,38113,38287)
PANELS={'train':'57f3eb280cfe78d8cebe3aa76d7416607845416e22464dd9709ccb487f8d7b92',
        'validation':'fbf387067edf87fc0f11e8cc1708be8ff6c944f6eeb98c1e34140c8a95629a00',
        'test':'7952b062817620ac99b47296dc945942b55068d0e85baf1f95f300c7ad1480ef'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


def input_bytes(archive,out,split):
    file_name='valid' if split=='validation' else split
    with zipfile.ZipFile(archive) as z:
        names=[entry for entry in z.namelist() if entry.endswith('/wiki.'+file_name+'.raw')]
        if len(names)!=1:raise ValueError(('ambiguous WikiText split',names))
        raw=z.read(names[0])
    data=b''.join(line if line.strip() else b'\n' for line in raw.splitlines(keepends=True))
    assert sha(data)==PANELS[split]
    file=out/(split+'.bin');file.write_bytes(data)
    return file,np.frombuffer(data,dtype='u1')


def call(exe,args):
    started=time.perf_counter()
    subprocess.run([str(exe),*map(str,args)],check=True)
    return time.perf_counter()-started


def coordinates(exe,out,prefix,split,path,raw):
    ids=out/(prefix.name+'.'+split+'.index')
    elapsed=call(exe,['index',path,prefix,ids])
    ix=np.fromfile(ids,dtype='<u4')
    assert len(ix)==((len(raw)-1)//21)*21
    return ix,raw[1:1+len(ix)],elapsed


def model(counts,levels,parents,form,alpha):
    p=np.empty(counts.shape,dtype=np.float64)
    p[0]=(.5+counts[0])/(128+counts[0].sum())
    for level in range(1,8):
        rows=np.flatnonzero(levels==level)
        block=counts[rows]
        weight=np.full((len(rows),1),alpha)
        if form=='distinct':weight=weight*np.count_nonzero(block,axis=1,keepdims=True)
        p[rows]=(block+weight*p[parents[rows]])/(block.sum(1,keepdims=True)+weight)
    return p


def train(out,archive,exe,seed):
    start=time.perf_counter()
    trainpath,raw=input_bytes(archive,out,'train')
    validpath,vr=input_bytes(archive,out,'validation')
    prefix=out/str(seed)
    ids=np.random.default_rng(seed).integers(0,(len(raw)-1)//21,size=(24966,32),dtype=np.int64)
    digest=sha(ids.astype('<i8').tobytes())
    freq=np.bincount(ids.ravel(),minlength=(len(raw)-1)//21).astype('<u4')
    weights=prefix.with_suffix('.weights');freq.tofile(weights)
    prepare=time.perf_counter()-start
    fitsec=call(exe,['fit',trainpath,weights,prefix])
    keys=np.loadtxt(prefix.with_suffix('.tsv'),dtype=np.uint64)
    levels=keys[:,0];parents=keys[:,2]
    counts=np.fromfile(prefix.with_suffix('.counts'),dtype='<u4').reshape(len(keys),256)
    assert counts[0].sum()==24966*32*21
    ix,y,indexsec=coordinates(exe,out,prefix,'validation',validpath,vr)
    rows=[]
    for form,alphas in [('constant',(1,4,16,64)),('distinct',(.5,1,2,4))]:
        for alpha in alphas:
            t=time.perf_counter();p=model(counts,levels,parents,form,alpha)
            loss=float(-np.log2(p[ix,y]).mean())
            rows.append(dict(smoothing=form,strength=alpha,full_validation_bpb=loss,seconds=time.perf_counter()-t))
    best=min(rows,key=lambda r:r['full_validation_bpb'])
    # Sufficient statistics can be serialized/recovered without the physical table.
    nz=np.nonzero(counts)
    np.savez_compressed(prefix.with_suffix('.npz'),levels=keys[:,0].astype('u1'),keys=keys[:,1],
                        parents=parents.astype('<u4'),indices=(nz[0]*256+nz[1]).astype('<u4'),counts=counts[nz])
    report=dict(seed=seed,stream_sha256=digest,exposures=int(counts[0].sum()),unique_train_windows=int(np.count_nonzero(freq)),
                validation_targets=len(ix),context_count=len(keys),wall_count=len(keys)*255,nonzero_counts=len(nz[0]),
                keys_per_level=np.bincount(levels.astype('i8')).tolist(),train_input_and_index_stream_seconds=prepare,
                count_seconds=fitsec,validation_index_seconds=indexsec,all=rows,selected=best,
                elapsed_train_selection_and_serialization_s=time.perf_counter()-start,host=platform.machine(),
                checkpoint_sha256=sha(prefix.with_suffix('.npz').read_bytes()),checkpoint_bytes=prefix.with_suffix('.npz').stat().st_size)
    save(prefix.with_suffix('.dev.json'),report)
    print('DEV',seed,best,flush=True)


def binary_split(p):
    masses=np.empty((len(p),512));masses[:,256:]=p
    for d in range(7,-1,-1):
        a=2**d;masses[:,a:2*a]=masses[:,2*a:4*a:2]+masses[:,2*a+1:4*a:2]
    return masses[:,2:512:2]/masses[:,1:256]


def binary_decode(q):
    mass=np.ones((len(q),512))
    for d in range(8):
        a=2**d;w=mass[:,a:2*a];s=q[:,a-1:2*a-1]
        mass[:,2*a:4*a:2]=w*s;mass[:,2*a+1:4*a:2]=w*(1-s)
    return mass[:,256:]


def test(out,archive,exe,prices,seed):
    t=time.perf_counter()
    testpath,tr=input_bytes(archive,out,'test')
    prefix=out/str(seed)
    devpath=prefix.with_suffix('.dev.json');dev=json.loads(devpath.read_bytes());best=dev['selected']
    cp=prefix.with_suffix('.npz')
    assert sha(cp.read_bytes())==dev['checkpoint_sha256']
    with np.load(cp) as saved:
        n=len(saved['keys']);c=np.zeros(n*256,dtype='<u4');c[saved['indices']]=saved['counts']
        p=model(c.reshape(n,256),saved['levels'],saved['parents'],best['smoothing'],best['strength'])
        with prefix.with_suffix('.tsv').open('w') as w:
            for a,b,d in zip(saved['levels'],saved['keys'],saved['parents']):w.write(f'{a}\t{b}\t{d}\n')
    ix,y,index_seconds=coordinates(exe,out,prefix,'test',testpath,tr)
    ordinary=-np.log2(p[ix,y]).reshape(-1,21).mean(1)
    ttable=time.perf_counter();port=Port(json.loads(prices.read_bytes()))
    port_seconds=time.perf_counter()-ttable
    maximum_leaf={};norm={};out_losses={};forward={};bounds0=0;bounds1=0;zero_survival=0
    individual=out/(str(seed)+'.wall64.bin')
    wall_hash=hashlib.sha256();wmin=1.;wmax=0.;qmin=1.;qmax=0.
    options=[('float64',None),('8',8),('12',12)]
    # Save one working copy for streaming subsequent wall-only scoring and inference.
    sort_start=time.perf_counter()
    ordering=np.argsort(ix,kind='stable');ordered_ix=ix[ordering]
    split_positions=np.searchsorted(ordered_ix,np.arange(0,n+512,512))
    ordered_seconds=time.perf_counter()-sort_start
    pred={k:np.empty(len(ix)) for k,_ in options}
    compile_seconds=0
    with individual.open('wb') as fp:
        for block,start in enumerate(range(0,n,512)):
            ps=p[start:start+512]
            now=time.perf_counter();q=binary_split(ps)
            qmin=min(qmin,float(q.min()));qmax=max(qmax,float(q.max()))
            bounds0+=int(np.sum(q<port.domain[0]));bounds1+=int(np.sum(q>=1.))
            wall=port.walls(np.clip(q,port.domain[0],np.nextafter(1.,0.)))
            if np.any(~np.isfinite(wall)):raise ValueError('unreachable probability')
            wall=np.minimum(wall,np.nextafter(1.,0.))
            raw=wall.astype('<f8',copy=False).tobytes();fp.write(raw);wall_hash.update(raw)
            wmin=min(wmin,float(wall.min()));wmax=max(wmax,float(wall.max()))
            compile_seconds+=time.perf_counter()-now
            pos=ordering[split_positions[block]:split_positions[block+1]]
            context=ix[pos]-start
            for key,bits in options:
                now=time.perf_counter()
                sent=wall if bits is None else quantize(wall,bits)
                qr=port.prob(sent)
                if bits is None:zero_survival+=int(np.sum(qr>=1))
                prob=binary_decode(qr)
                pred[key][pos]=prob[context,y[pos]]
                maximum_leaf[key]=max(maximum_leaf.get(key,0.),float(np.max(abs(prob-ps))))
                norm[key]=max(norm.get(key,0.),float(np.max(abs(prob.sum(1)-1))))
                forward[key]=forward.get(key,0.)+time.perf_counter()-now
    summary={}
    all_windows={'ordinary':ordinary}
    for key,values in pred.items():
        if np.any(values<=0):raise ValueError(('unscorable test target',key,int(np.sum(values<=0))))
        byrow=-np.log2(values).reshape(-1,21).mean(1);all_windows[key]=byrow
        delta=byrow-ordinary
        summary[key]=dict(full_test_bpb=float(byrow.mean()),delta_from_ordinary=float(delta.mean()),
                         max_leaf_error=maximum_leaf[key],normalization_error=norm[key],evaluation_s=forward[key])
    np.savez_compressed(prefix.with_suffix('.window_scores.npz'),**all_windows)
    output=dict(seed=seed,stream_sha256=dev['stream_sha256'],selection_sha256=sha(devpath.read_bytes()),test_targets=len(ix),test_windows=len(ordinary),
                context_count=n,wall_count=n*255,cold_read_index_and_score_all_arms_seconds=time.perf_counter()-t,
                test_context_index_s=index_seconds,grouped_lookup_order_s=ordered_seconds,financial_table_s=port_seconds,
                all_wall_compile_and_write_s=compile_seconds,wall64_bytes=individual.stat().st_size,wall64_sha256=wall_hash.hexdigest(),
                left_split_range=[qmin,qmax],wall_range=[wmin,wmax],split_below_domain=bounds0,splits_rounded_to_one=bounds1,
                transmitted_splits_saturated=zero_survival,ordinary_full_test_bpb=float(ordinary.mean()),models=summary)
    save(prefix.with_suffix('.test.json'),output)
    print('TEST',seed,output['ordinary_full_test_bpb'],summary,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('stage',choices=['fit','test']);ap.add_argument('seed',type=int,choices=SEEDS)
    ap.add_argument('archive',type=Path);ap.add_argument('prices',type=Path);ap.add_argument('out',type=Path);ap.add_argument('exe',type=Path)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    if a.stage=='fit':train(a.out,a.archive,a.exe,a.seed)
    else:test(a.out,a.archive,a.exe,a.prices,a.seed)
