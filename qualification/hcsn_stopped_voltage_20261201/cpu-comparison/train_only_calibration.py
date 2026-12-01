"""Calibrate suffix interpolation using only the training presentations seen by BP."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np

SEEDS = (38071, 38113, 38287)
OPTIONS = [('constant', a) for a in (1, 4, 16, 64)] + [('distinct', a) for a in (.5, 1, 2, 4)]


def splitmix64(ids):
    x = ids.astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15)
    x = (x ^ (x >> 30)) * np.uint64(0xBF58476D1CE4E5B9)
    x = (x ^ (x >> 27)) * np.uint64(0x94D049BB133111EB)
    return x ^ (x >> 31)


def dictionary(executable, train, weights, prefix):
    fp = prefix.with_suffix('.weights'); weights.astype('<u4').tofile(fp)
    subprocess.run([str(executable),'fit',str(train),str(fp),str(prefix)], check=True, stdout=subprocess.DEVNULL)
    keys = np.loadtxt(prefix.with_suffix('.tsv'), dtype=np.uint64)
    counts = np.fromfile(prefix.with_suffix('.counts'), dtype='<u4').reshape(len(keys),256)
    assert counts[0].sum() == int(weights.sum())*21
    return keys, counts


def calibrate(exe, trainfile, trainraw, weights, calibration, tmp, model):
    base_weights=weights.copy(); base_weights[calibration]=0
    keys, counts = dictionary(exe, trainfile, base_weights, tmp/'fit',)
    held=np.flatnonzero(calibration & (weights>0)); fit=np.flatnonzero(base_weights)
    assert len(np.intersect1d(held,fit))==0 and len(held)>0
    source=np.lib.stride_tricks.sliding_window_view(trainraw,22)[::21]
    windows=source[held]; pseudo=tmp/'calibration.bin'
    # The indexer reads exactly 21 predictor bytes per window. Targets are stored separately.
    pseudo.write_bytes(windows[:,:21].tobytes()+b'\0')
    ixfile=tmp/'calibration.index'; subprocess.run([str(exe),'index',str(pseudo),str(tmp/'fit'),str(ixfile)],check=True,stdout=subprocess.DEVNULL)
    ix=np.fromfile(ixfile,dtype='<u4').reshape(len(held),21);target=windows[:,1:]
    score=[]
    for form, strength in OPTIONS:
        matrix=model(counts,keys[:,0],keys[:,2],form,strength)
        per_window=-np.log2(matrix[ix,target]).mean(axis=1)
        score.append(float(np.average(per_window,weights=weights[held])))
    best=int(np.argmin(score));del counts
    return OPTIONS[best], dict(training_windows=int(base_weights.sum()), calibration_windows=int(weights[held].sum()), distinct_training=int(len(fit)),distinct_calibration=int(len(held)),calibration_ids_sha256=hashlib.sha256(held.astype('<i8').tobytes()).hexdigest(),weighted_calibration_bpb=score)


def run(source, corpus, dest):
    sys.path.insert(0,str(source/'tree/scale'))
    from curve import PANEL, REFERENCE, RUNGS
    from scale import Port, binary_decode, binary_split, input_bytes, model
    dest.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as name:
        tmp=Path(name);exe=tmp/'contexts'
        subprocess.run(['g++','-O3','-std=c++17',str(source/'tree/scale/contexts.cpp'),'-o',str(exe)],check=True)
        trainfile,raw=input_bytes(corpus,tmp,'train');valfile,va=input_bytes(corpus,tmp,'validation');testfile,te=input_bytes(corpus,tmp,'test')
        valid_targets=np.lib.stride_tricks.sliding_window_view(va,22)[::21][PANEL,1:]
        n=(len(raw)-1)//21;calibration=splitmix64(np.arange(n,dtype=np.uint64))%np.uint64(17)==0
        port=Port(json.loads((source/'prices.json').read_bytes()));results={}
        for seed in SEEDS:
            stream=np.random.default_rng(seed).integers(0,n,size=(24966,32),dtype=np.int64)
            for step in RUNGS:
                begin=time.perf_counter();rows=stream[:step];sha=hashlib.sha256(rows.astype('<i8').tobytes()).hexdigest();assert REFERENCE[str(seed)][str(step)]==sha
                weights=np.bincount(rows.ravel(),minlength=n).astype('<u4')
                option,details=calibrate(exe,trainfile,raw,weights,calibration,tmp,model)
                keys,counts=dictionary(exe,trainfile,weights,tmp/'final');p=model(counts,keys[:,0],keys[:,2],*option);del counts
                q=np.empty_like(p)
                for j in range(0,len(q),256):
                    split=binary_split(p[j:j+256]);walls=port.walls(np.clip(split,port.domain[0],np.nextafter(1.,0.)))
                    q[j:j+256]=binary_decode(port.prob(np.minimum(walls,np.nextafter(1.,0.))))
                stats={}
                for part,fn,ar in [('validation',valfile,va),('test',testfile,te)]:
                    ixfile=tmp/(part+'.index');subprocess.run([str(exe),'index',str(fn),str(tmp/'final'),str(ixfile)],check=True,stdout=subprocess.DEVNULL)
                    ix=np.fromfile(ixfile,dtype='<u4').reshape(-1,21);targets=ar[1:1+ix.size].reshape(-1,21)
                    if part=='validation':ix=ix[PANEL];targets=valid_targets
                    stats[part]=dict(bytes=int(targets.size),physical_bpb=float(-np.log2(q[ix,targets]).mean()),count_bpb=float(-np.log2(p[ix,targets]).mean()))
                results[f'{seed}/{step}']=dict(selected=option,stream_sha256=sha,calibration=details,scores=stats,unmatched_elapsed_s=time.perf_counter()-begin)
                dest.write_text(json.dumps(dict(options=OPTIONS,results=results),sort_keys=True,indent=2)+'\n');print(seed,step,option,stats,flush=True)

if __name__=='__main__':
    arg=argparse.ArgumentParser();arg.add_argument('source',type=Path);arg.add_argument('corpus',type=Path);arg.add_argument('dest',type=Path);a=arg.parse_args();run(a.source,a.corpus,a.dest)
