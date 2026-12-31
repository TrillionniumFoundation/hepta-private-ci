"""Replay the selected rule on previously known material, kept separate from confirmation."""
from pathlib import Path
import json,sys
import numpy as np
import material as m
import offer
from grade_fresh import counts


def table(held,fit,work):
    dev=m.known(held)
    out={}
    cfg=offer.receiver('native').fields
    for cond,rows in [('clean',dev),('noise',m.record.noise(dev)),('fit',m.corpus.fetch(fit,'trial'))]:
        f=cond=='fit'
        cache=np.load(work/('fitbook.npz' if f else'base.npz'),allow_pickle=False)
        y=m.corpus.labels('trial')[1]if f else np.arange(len(dev))%10
        e=np.stack([offer.R.observe(u,cfg)for u in rows])
        res={}
        for k in ('native','small'):
            prefix=(''if f else cond+'_')+k+'__'
            z,d=[cache[prefix+s]for s in ('z','d')]
            results=offer.predict(z,d,e,cfg,offer.VARIANTS)
            res[k]={a:counts(y,results['prior'],v)for a,v in results.items()}
        out[cond]=res
    return out


if __name__=='__main__':
    print(json.dumps(table(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
