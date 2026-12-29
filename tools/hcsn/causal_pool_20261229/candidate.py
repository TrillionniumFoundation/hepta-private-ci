"""Apply the frozen seven-row cross-author policy to a new private support file."""
from pathlib import Path
import argparse
import sys
import json
import hashlib
import tempfile
import numpy as np
from scipy.special import softmax

from pool import ROOT,Family,check,digest
sys.path.insert(0,str(ROOT.parent/'causal_session_20261229'))
from session import edit,split,fixture,SIZES,Native


def candidate(size,support,source=None,out=None,op=None):
    folder=ROOT/'results' if size=='0.1B' else ROOT/'results'/size
    policy=np.load(folder/'policy.npy',allow_pickle=False)
    pin=json.loads((folder/'report.json').read_bytes())
    f=Family(op,size)
    check(pin['teacher']==digest(policy) and pin['backbone']==digest(f.h)
          and policy.shape==(7,f.h.shape[1]) and policy.dtype==np.float32
          and np.isfinite(policy).all(),'transfer identity')
    p=f.h@policy.T
    check(np.abs(p[0]).max()<.0002,'silent response')
    alpha=softmax(p[1:].astype('d'),axis=1)
    c=f.support(split(support))
    laws=f.laws('M1',c)
    physical,pred,err=edit(f,c,laws,alpha)
    _,reset,err0=edit(f,c,laws,np.full_like(alpha,1/7))
    result=dict(profile=size,teacher=digest(policy),candidate=digest(physical),max_error=err,
                affected=int((c.sum(1)>0).sum()),external_actions=0)
    if source is not None:
        query=split(source())
        x=f.view(query)
        y=f.observe(query)
        result.update(targets=len(x),shared_nll=float(-pred[x,y].mean()),
                      reset_nll=float(-reset[x,y].mean()))
    if out is not None:
        check(out.suffix=='.npz','private .npz path')
        with out.open('xb') as dst:
            np.savez_compressed(dst,head=physical,editor=policy,parent=digest(f.parents['M1']),
                                size=size,keys=digest(f.h))
        result['export_sha256']=hashlib.sha256(out.read_bytes()).hexdigest()
    return result


def bounded(path):
    check(path.is_file() and not path.is_symlink(),'regular input')
    with path.open('rb') as src:
        raw=src.read(65538)
    check(2<=len(raw)<=65537,'input bytes')
    return raw


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('size',choices=SIZES)
    cli.add_argument('--support',type=Path)
    cli.add_argument('--query',type=Path)
    cli.add_argument('--export',type=Path)
    cli.add_argument('--native',action='store_true')
    args=cli.parse_args()
    if args.support:
        a=bounded(args.support)
        read=(lambda:bounded(args.query)) if args.query else None
    else:
        check(args.query is None,'support input missing')
        a,b=fixture()[0]
        read=lambda:b
    with tempfile.TemporaryDirectory() as tmp:
        report=candidate(args.size,a,read,args.export,Native(tmp) if args.native else None)
        report['synthetic_example']=args.support is None
        print(json.dumps(report,indent=2))
