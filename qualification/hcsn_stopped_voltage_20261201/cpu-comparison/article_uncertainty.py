"""Cluster bootstrap for fixed WikiText-2 test predictions using complete articles as units."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
from train_only_calibration import SEEDS,dictionary


def run(source,corpus,calibrated,endpoint,output):
    sys.path.insert(0,str(source/'tree/scale'))
    from curve import REFERENCE
    from scale import Port,binary_decode,binary_split,input_bytes,model
    frozen=json.loads(calibrated.read_bytes())['results']
    checkpoints=json.loads(endpoint.read_bytes())['direct']
    port=Port(json.loads((source/'prices.json').read_bytes()))
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td);exe=tmp/'contexts'
        subprocess.run(['g++','-O3','-std=c++17',str(source/'tree/scale/contexts.cpp'),'-o',str(exe)],check=True)
        trainfile,train=input_bytes(corpus,tmp,'train');testfile,test=input_bytes(corpus,tmp,'test');n=(len(train)-1)//21
        raw=test.tobytes();starts=[];pos=0
        for line in raw.splitlines(keepends=True):
            if re.fullmatch(rb' = [^=\r\n].*? = \r?\n?',line):starts.append(pos)
            pos+=len(line)
        assert pos==len(raw) and starts and len(set(starts))==len(starts)
        assert raw[:starts[0]].strip()==b''
        source_rows=np.lib.stride_tricks.sliding_window_view(test,22)[::21];targets=source_rows[:,1:]
        article=np.maximum(0,np.searchsorted(starts,np.arange(1,targets.size+1,dtype=np.int64),side='right')-1)
        totals=np.bincount(article);assert totals.sum()==targets.size==1289106
        rng=np.random.default_rng(20261201)
        draws=rng.integers(len(starts),size=(40000,len(starts)),dtype=np.int32)
        seed_draw_hash=hashlib.sha256(draws.astype('<i4').tobytes()).hexdigest();denom=totals[draws].sum(axis=1)
        results={}
        for seed in SEEDS:
            rows=np.random.default_rng(seed).integers(0,n,size=(24966,32),dtype=np.int64)
            for step in sorted({checkpoints[str(seed)]['deployment']['rung'],24966}):
                key=f'{seed}/{step}';ref=frozen[key]
                recorded=rows[:step];sha=hashlib.sha256(recorded.astype('<i8').tobytes()).hexdigest()
                assert sha==REFERENCE[str(seed)][str(step)]==ref['stream_sha256']
                weights=np.bincount(recorded.ravel(),minlength=n).astype('<u4')
                keys,counts=dictionary(exe,trainfile,weights,tmp/'final')
                p=model(counts,keys[:,0],keys[:,2],*ref['selected']);del counts
                for j in range(0,len(p),256):
                    split=binary_split(p[j:j+256]);walls=port.walls(np.clip(split,port.domain[0],np.nextafter(1.,0.)))
                    p[j:j+256]=binary_decode(port.prob(np.minimum(walls,np.nextafter(1.,0.))))
                ixfile=tmp/'test.index';subprocess.run([str(exe),'index',str(testfile),str(tmp/'final'),str(ixfile)],check=True,stdout=subprocess.DEVNULL)
                ix=np.fromfile(ixfile,dtype='<u4').reshape(targets.shape);loss=-np.log2(p[ix,targets]).ravel()
                article_nll=np.bincount(article,weights=loss)
                assert abs(loss.mean()-ref['scores']['test']['physical_bpb'])<1e-10
                assert abs(article_nll.sum()/totals.sum()-loss.mean())<1e-10
                bootstrap=article_nll[draws].sum(axis=1)/denom
                jack=(article_nll.sum()-article_nll)/(totals.sum()-totals)
                results[key]=dict(full_test_bpb=float(loss.mean()),bootstrap_bpb_95_percentile=np.quantile(bootstrap,[.025,.975]).tolist(),fraction_bootstrap_at_or_below_235=float((bootstrap<=2.35).mean()),leave_one_article_out_bpb_range=[float(jack.min()),float(jack.max())],article_sum_bits=article_nll.tolist())
        report=dict(test_bytes=int(totals.sum()),articles=len(starts),article_heading_start=starts,article_target_bytes=totals.tolist(),bootstrap_draws=40000,paired_draw_sha256=seed_draw_hash,results=results)
        output.write_text(json.dumps(report,indent=2)+'\n')
        for k,v in results.items():print(k,v['full_test_bpb'],v['bootstrap_bpb_95_percentile'],v['leave_one_article_out_bpb_range'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('source','corpus','calibrated','endpoint','output'):parser.add_argument(arg,type=Path)
    run(**vars(parser.parse_args()))
