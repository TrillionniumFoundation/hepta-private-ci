"""Score from the materialized 0.1B edits. No rule weights or answers are read."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from tools.hcsn.device_readout_20261228.emit import basis,dig
from tools.hcsn.intent77_20261228.field import features,fetch,require
from tools.hcsn.renewal_evidence_20261228.runtime import Reader,scan

BUILD='3853076e46be39d809558b51a8c33abc28ef8adccfea8d7267f307480af3481f'
BASE='bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae'
CATEGORY='cdd2a5c77a4079a455f8fb7e751d1ecee0e2a5a4'
TEST='799687a8367359432985b8b13d85a2baf73f92dd'
SIZE='0.1B'


def metadata(folder):
    payload=(folder/'BUILD.json').read_bytes()
    require(sha256(payload).hexdigest()==BUILD,'build identity')
    return json.loads(payload)['manifest']


def replace(w,entry,path):
    width=1024
    n=len(entry['indices'])
    require(w.dtype=='<f4' and w.shape==(width,width) and dig(w)==entry['before'],'parent digest')
    require(path.stat().st_size==4*n*width,'patch size')
    patch=np.fromfile(path,dtype='<f4').reshape(n,width)
    require(dig(patch)==entry['patch'],'patch digest')
    if entry['axis']==0:
        w[entry['indices']]=patch
    else:
        w[:,entry['indices']]=patch.T
    require(dig(w)==entry['after'],'after digest')


def run(args,x):
    info=metadata(args.report)
    unique,idx=np.unique(x,axis=0,return_inverse=True)
    c=basis(1024)
    h=(np.sqrt(1024/75.)*(unique@c[:,773:848].T)).astype('<f4')
    sequence=[]
    consumed=set()
    with Reader(args.models/SIZE) as checkpoint:
        require(checkpoint.identity==BASE,'model manifest')
        def linear(v,layer,key):
            root=f'blocks.{layer}.{key}'
            w,b=checkpoint.pair(root)
            stem=root+'.weight'
            if stem=='blocks.0.drive.weight':
                w=np.load(args.installed/SIZE/'drive_00.npy',allow_pickle=False)
                require(w.dtype=='<f4' and w.shape==(1024,1024) and
                        dig(w)=='90f4ce7cf15a84a7feb99c2c49090ba0fdf50dbcc486c86248890293c942cdf9',
                        '733-term first drive')
            if stem in info['patches']:
                replace(w,info['patches'][stem],args.patch/(stem+'.f32'))
                consumed.add(stem)
            return v@w.T+b
        for layer in range(24):
            z=h/np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1e-6)
            d,t,g=[linear(z,layer,k) for k in ('drive','time','gate')]
            response=scan(d[:,None],t[:,None])[0][:,0]
            hidden=response/(1+np.exp(-g))
            h=h+checkpoint.cfg.effective_residual_scale*linear(hidden,layer,'out')
            sequence.append(dig(h))
        require(len(checkpoint.used)==192 and consumed==set(info['patches']),'consumption')
    p=(h@c[:,922:999])[idx.ravel()]
    require(p.shape==(len(x),77) and np.isfinite(p).all(),'readout')
    return p,sequence


def main(args):
    labels=json.loads(fetch(args.data/'categories.json',CATEGORY))
    if args.text:
        x=features(args.text)
        predictions,_=run(args,x)
        for values in predictions:
            order=np.argsort(-values,kind='stable')
            gap=float(values[order[0]]-values[order[1]])
            print(json.dumps(dict(choices=[labels[k] for k in order[:3]],
                              scores=values[order[:3]].tolist(),gap=gap),allow_nan=False))
        return
    source=csv.reader(io.StringIO(fetch(args.data/'test.csv',TEST).decode('utf-8-sig')))
    require(next(source)[0].lower()=='text','header')
    x=features([row[0] for row in source])
    t=perf_counter_ns()
    scores,chain=run(args,x)
    elapsed=perf_counter_ns()-t
    saved=json.loads((args.report/'TRAJECTORY.json').read_bytes())
    require(dig(x)==saved['inputs'] and chain==saved['details']['full']['trace'] and
            dig(scores)==saved['score_sha256']['full'],'independent physical replay')
    print(json.dumps(dict(layers=len(chain),inputs=dig(x),scores=dig(scores),
                     positions=len(x),distinct=saved['groups'],elapsed_ns=elapsed,
                     program=sha256(Path(__file__).read_bytes()).hexdigest(),
                     max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                     indent=2,allow_nan=False))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('report','models','installed','patch','data'):
        p.add_argument(k,type=Path)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify',action='store_true')
    mode.add_argument('--text',nargs='+')
    main(p.parse_args())
