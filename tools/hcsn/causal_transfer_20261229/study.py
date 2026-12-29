"""Fixed replay of the post-hoc calibration sample and the prospective test."""
from gate import (ROOT,PREVIOUS,NAMES,read,load_model,forecast,extract,Native,check,sha,save,Q)
from tempfile import TemporaryDirectory
import json
import argparse
from time import perf_counter
from pathlib import Path
import numpy as np


def interval(diff):
    run=peak=0.
    for x in diff:
        run=max(0.,run+x)
        peak=max(peak,run)
    return float(peak)


def summary(z,correct,mask,ranges):
    if not mask.any():
        return None
    val=z[mask]
    out={}
    for i,k in enumerate(NAMES):
        d=val[:,i]-val[:,0]
        n=max(1,int(np.ceil(.05*len(d))))
        by={name:z[a:b][mask[a:b],i] for name,(a,b) in ranges.items() if mask[a:b].any()}
        files={key:float(x.mean()) for key,x in by.items()}
        worst=max((interval((z[a:b,i]-z[a:b,0])[mask[a:b]]) for a,b in ranges.values()))
        out[k]=dict(n=len(val),correct=int(correct[mask,i].sum()),nll=float(val[:,i].mean()),
            worst_nll=float(val[:,i].max()),nll_excess=float(d.mean()),worst_excess=float(d.max()),
            top5_excess=float(np.sort(d)[-n:].mean()),peak_interval=worst,by_file=files,
            file_nll=float(np.mean(list(files.values()))))
    return out


def pair(scores,other):
    a=scores['guarded']['by_file']
    b=scores[other]['by_file']
    d=np.array([a[k]-b[k] for k in a])
    return dict(wins=int((d< -1e-9).sum()),losses=int((d>1e-9).sum()),diff=float(d.mean()),
        omit_worst=float(((d.sum()-d)/(len(d)-1)).max()) if len(d)>1 else None,
        largest_harm=float(d.max()),largest_gain=float(-d.min()))


def score(panel,source,network,op,dest,name):
    if not panel:
        return dict(status='empty',files=0)
    groups={}
    data=[]
    ledger={}
    start=perf_counter()
    for key,rows in panel.items():
        a=len(data)
        events,info=forecast(rows,source,network,op)
        data+=events
        ledger[key]=info
        groups[key]=(a,len(data))
    p=np.stack([x[0] for x in data])
    y=np.array([x[2] for x in data])
    rows=[x[1] for x in data]
    count=np.asarray([x['count'] for x in rows])
    supported=count>0
    correct=p.argmax(2)==y[:,None]
    # Account check uses exact ratios of normalized stored vectors.
    q=p/p.sum(2,keepdims=True)
    z=-np.log(q[np.arange(len(p)),:,y])
    scores={k:summary(z,correct,m,groups) for k,m in (
        ('all',np.ones(len(y),bool)),('supported',supported),('unsupported',~supported))}
    pairs={k:pair(scores['all'],k) for k in NAMES[:-1]}
    policy={}
    for k in ('cap_only','guarded'):
        a,b,l,f=np.asarray([x[k] for x in rows]).T
        policy[k]=dict(fallbacks=int(sum(f)),minimum_proposed_balance=int(l.min()),
                  forced_zero=int(np.count_nonzero((a==0)&supported)),
                  rejected=int(np.count_nonzero(a==0)),mean_alpha=float(a.mean()),
                  active=int(np.count_nonzero(a>0)))
    g=scores['all']['guarded']
    check(g['worst_excess']<=np.log(4/3)+1e-12 and g['peak_interval']<=np.log(2)+1e-10,'budget')
    check(scores['unsupported']['guarded']['worst_excess']==0,'unsupported')
    sufficient=bool(len(panel)>=10 and supported.sum()>=100 and (~supported).sum()>=100)
    conclusions=dict(sufficient=sufficient,
        harm_bound=bool(g['peak_interval']<=np.log(2)+1e-10),
        average=bool(sufficient and pairs['suffix']['omit_worst']<0),
        improves_inheritance=bool(sufficient and pairs['inherited']['omit_worst']<0))
    print(name,len(y),len(panel),int(supported.sum()),conclusions)
    for k,v in scores['all'].items():
        print(k,v['file_nll'],v['nll'],v['worst_excess'],v['peak_interval'])
    with (dest/(name+'.npz')).open('xb') as f:
        np.savez_compressed(f,baseline=p[:,0],transfer=p[:,1],guarded=p[:,-1],y=y.astype('u1'),
                           count=count,gate=np.asarray([x['guarded'] for x in rows]))
    return dict(status='posthoc' if name=='previous' else 'new',files=len(panel),positions=len(y),
                ranges=groups,scores=scores,pairs=pairs,policy=policy,elapsed_s=perf_counter()-start,
                conclusions=conclusions,physical=ledger,artifact=sha(dest/(name+'.npz')))


def run(out,old,source_root=None,data=None):
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,p=line.split('  ',1)
        check(sha(ROOT/p)==h,'changed dependency '+p)
    out.mkdir(exist_ok=False)
    data=ROOT/'data' if data is None else data
    if old:
        groups={'previous':read('test')}
    else:
        if source_root is not None:
            data.mkdir(exist_ok=False)
            extract(source_root,data)
        groups={k:json.loads((data/(k+'-events.json')).read_bytes()) for k in ('runtime','small')}
    with TemporaryDirectory() as tmp:
        op=Native(tmp)
        source,network=load_model(op)
        report={k:score(p,source,network,op,out,k) for k,p in groups.items()}
        save(out/'report.json',dict(authority='DENY_ALL',operations=0,freeze=sha(ROOT/'FREEZE.sha256'),
             numpy=np.__version__,kernel=op.report,methods=NAMES,groups=report))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    ap.add_argument('--posthoc',action='store_true')
    ap.add_argument('--sources',type=Path)
    ap.add_argument('--data',type=Path)
    args=ap.parse_args()
    run(args.out,args.posthoc,args.sources,args.data)
