"""Descriptive decomposition of predeclared score differences by prior observation quality."""
import argparse
import json
from pathlib import Path
from pm import METHODS,WINDOW,STRIDE,N,END,MISSING,LEADS,source,sha,np,check
from pm_score import readback

CONTROLS=('analytic','old','hourly','combined','plain','surrogate','reset','reset_same','shared')
CATEGORIES=('complete_history','older_gap_only','recent_gap_ending_observed','endpoint_missing')


def split(inputs,private,receipt,scores):
    reference=json.loads(scores.read_bytes())
    check(reference['issued']==sha(receipt.read_bytes()),'issued')
    _,_,_,mask,y,p=readback(inputs,private,receipt)
    missing=np.array([r.split(b',')[5].strip().lower().decode('ascii') in MISSING
                      for r in source(inputs)[:END]])
    end=WINDOW+STRIDE*np.arange(N)
    cumulative=np.r_[0,np.cumsum(missing)]
    count=cumulative[end]-cumulative[end-WINDOW]
    recent=cumulative[end]-cumulative[end-STRIDE]
    groups=np.select([missing[end-1],recent>0,count>0],[3,2,1],default=0)
    tables={}
    for case in CONTROLS:
        q=p[...,METHODS.index(case)]
        d=p[...,27]-q
        first=d*d
        second=2*d*(q-y)
        change=(p[...,27]-y)**2-(q-y)**2
        check(np.max(abs(first+second-change)[mask])<1e-14,'identity')
        costs=[]
        for k in range(3):
            n=int(mask[:,k].sum())
            partition={}
            for i,label in enumerate(CATEGORIES):
                selection=(groups==i)&mask[:,k]
                m=int(selection.sum())
                total=float(np.sum(change[selection,k]))
                partition[label]=dict(count=m,contribution=total/n,mean=total/m if m else None)
            check(sum(g['count'] for g in partition.values())==n,'coverage')
            net=sum(g['contribution'] for g in partition.values())
            expected=-reference['physical_vs_control'][case]['leads'][k]
            check(abs(net-expected)<1e-12,'score')
            costs.append(dict(net=net,quadratic=float(first[mask[:,k],k].mean()),
                              interaction=float(second[mask[:,k],k].mean()),partition=partition))
        tables[case]=costs
    return dict(issued=reference['issued'],scores=sha(scores.read_bytes()),leads=LEADS,
                order=CATEGORIES,origin_counts=np.bincount(groups,minlength=4).tolist(),
                comparisons=tables,positive='higher loss for physical',all_valid_targets_retained=True,
                post_hoc=True,selects_method=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('inputs','private','receipt','scores'):cli.add_argument(k,type=Path)
    a=cli.parse_args()
    print(json.dumps(split(a.inputs,a.private,a.receipt,a.scores),sort_keys=True,indent=2,allow_nan=False))
