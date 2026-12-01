"""Evaluate saved direct-method settings on WikiText test examples with unseen exact windows."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from train_only_calibration import SEEDS, dictionary


def run(source, corpus, calibrated, output):
    sys.path.insert(0, str(source / 'tree/scale'))
    from curve import REFERENCE, RUNGS
    from scale import Port, binary_decode, binary_split, input_bytes, model
    records=json.loads(calibrated.read_bytes())['results']
    output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as folder:
        temp=Path(folder)
        exe=temp/'contexts'
        subprocess.run(['g++','-O3','-std=c++17',str(source/'tree/scale/contexts.cpp'),'-o',str(exe)],check=True)
        trainfile,train=input_bytes(corpus,temp,'train')
        testfile,test=input_bytes(corpus,temp,'test')
        tr=np.lib.stride_tricks.sliding_window_view(train,22)[::21]
        te=np.lib.stride_tricks.sliding_window_view(test,22)[::21]
        n=len(tr)
        # A V22 key is exactly 22 uninterpreted bytes, so zero bytes have no special meaning.
        trkey=np.ascontiguousarray(tr).view('V22').ravel()
        tekey=np.ascontiguousarray(te).view('V22').ravel()
        port=Port(json.loads((source/'prices.json').read_bytes()))
        out={}
        for seed in SEEDS:
            rows=np.random.default_rng(seed).integers(0,n,size=(24966,32),dtype=np.int64)
            for step in RUNGS:
                key=f'{seed}/{step}';ref=records[key];stream=rows[:step];sha=hashlib.sha256(stream.astype('<i8').tobytes()).hexdigest()
                assert sha==ref['stream_sha256']==REFERENCE[str(seed)][str(step)]
                weights=np.bincount(stream.ravel(),minlength=n).astype('<u4')
                seen=np.isin(tekey,trkey[weights>0],kind='sort')
                keys,counts=dictionary(exe,trainfile,weights,temp/'final')
                p=model(counts,keys[:,0],keys[:,2],*ref['selected'])
                del counts
                for j in range(0,len(p),256):
                    s=binary_split(p[j:j+256])
                    walls=port.walls(np.clip(s,port.domain[0],np.nextafter(1.,0.)))
                    p[j:j+256]=binary_decode(port.prob(np.minimum(walls,np.nextafter(1.,0.))))
                ixfile=temp/'test.index'
                subprocess.run([str(exe),'index',str(testfile),str(temp/'final'),str(ixfile)],check=True,stdout=subprocess.DEVNULL)
                ix=np.fromfile(ixfile,dtype='<u4').reshape(-1,21)
                loss=-np.log2(p[ix,te[:,1:]])
                assert abs(float(loss.mean())-ref['scores']['test']['physical_bpb'])<1e-10
                depth=keys[:,0][ix]
                def summarize(a):
                    return dict(bytes=int(a.size),bpb=float(a.mean()) if a.size else None)
                out[key]=dict(stream_sha256=sha,sampled_distinct_window_ids=int(np.count_nonzero(weights)),observed_full_windows=int(seen.sum()),new_full_windows=int((~seen).sum()),full=summarize(loss),seen=summarize(loss[seen]),unseen=summarize(loss[~seen]),by_retained_suffix_depth={int(d):summarize(loss[depth==d]) for d in np.unique(depth)})
                output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
                print(key,out[key]['seen'],out[key]['unseen'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for item in ('source','corpus','calibrated','output'):
        parser.add_argument(item,type=Path)
    run(**vars(parser.parse_args()))
