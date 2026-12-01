"""Run a fixed-smoothing, zero-validation-tuning control for the boundary count tree."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np

def run(source, corpus, output):
    sys.path.insert(0,str(source/'tree/scale'))
    from curve import PANEL, REFERENCE, RUNGS
    from scale import Port,binary_decode,binary_split,coordinates,input_bytes,model
    out=output.parent;out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tmp=Path(tmp);exe=tmp/'contexts';subprocess.run(['g++','-O3','-std=c++17',str(source/'tree/scale/contexts.cpp'),'-o',str(exe)],check=True)
        train,raw=input_bytes(corpus,tmp,'train');valid,vr=input_bytes(corpus,tmp,'validation');test,tr=input_bytes(corpus,tmp,'test')
        port=Port(json.loads((source/'prices.json').read_bytes())); rows={}
        for seed in (38071,38113,38287):
            windows=np.random.default_rng(seed).integers(0,(len(raw)-1)//21,size=(24966,32),dtype=np.int64)
            for step in RUNGS:
                start=time.perf_counter();indices=windows[:step];binding=hashlib.sha256(indices.astype('<i8').tobytes()).hexdigest();assert binding==REFERENCE[str(seed)][str(step)]
                freq=np.bincount(indices.ravel(),minlength=(len(raw)-1)//21).astype('<u4');freq.tofile(tmp/'windows.weights')
                prefix=tmp/'dictionary';subprocess.run([str(exe),'fit',str(train),str(tmp/'windows.weights'),str(prefix)],check=True,stdout=subprocess.DEVNULL)
                keys=np.loadtxt(prefix.with_suffix('.tsv'),dtype=np.uint64);counts=np.fromfile(prefix.with_suffix('.counts'),dtype='<u4').reshape(len(keys),256)
                assert int(counts[0].sum()) == step*32*21
                probs=model(counts,keys[:,0],keys[:,2],'distinct',1.0);del counts
                physical=np.empty_like(probs)
                for j in range(0,len(probs),256):
                    q=binary_split(probs[j:j+256]);walls=port.walls(np.clip(q,port.domain[0],np.nextafter(1.,0.)))
                    physical[j:j+256]=binary_decode(port.prob(np.minimum(walls,np.nextafter(1.,0.))))
                stats={}
                for name,file,arr in [('validation',valid,vr),('test',test,tr)]:
                    ix,y,_=coordinates(exe,tmp,prefix,name,file,arr)
                    if name=='validation':
                        ix=ix.reshape(-1,21)[PANEL].ravel();y=y.reshape(-1,21)[PANEL].ravel()
                    stats[name]={'bytes':len(y),'physical_bpb':float(-np.log2(physical[ix,y]).mean()),'count_bpb':float(-np.log2(probs[ix,y]).mean())}
                rows[f'{seed}/{step}']={'stream_sha256':binding,'compiled_walls':len(keys)*255,'group':stats,'unmatched_elapsed_s':time.perf_counter()-start}
                output.write_text(json.dumps(dict(method='distinct-successor interpolation factor 1 with Jeffreys root; zero validation tuning',results=rows),sort_keys=True,indent=2)+'\n'); print(seed,step,stats,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('corpus',type=Path);p.add_argument('output',type=Path);a=p.parse_args();run(a.source,a.corpus,a.output)
