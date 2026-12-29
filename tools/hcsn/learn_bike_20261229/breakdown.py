"""Post hoc telescoping of fixed Bike arms. Does not introduce a new forecast."""
import json
from pathlib import Path
import argparse
from bike import METHODS, FIELDS, LEADS, N, sha, check, np
from assess import unpack


def describe(x):
    return dict(mean=float(x.mean()),early=float(x[:64].mean()),late=float(x[64:].mean()),
                weather=float(x[...,:4].mean()),usage=float(x[...,4:].mean()),
                leads=x.mean(axis=(0,2)).tolist(),columns=x.mean(axis=(0,1)).tolist())


def account(inputs,private,receipt,report):
    meta,z,raw,y,p=unpack(inputs,private,receipt)
    published=json.loads(report.read_bytes())
    check(sha(receipt.read_bytes())==published['issue'],'receipt')
    losses={method:(p[...,i]-y)**2 for i,method in enumerate(METHODS)}
    for method,v in losses.items():
        check(abs(float(v.mean())-published['scores'][method]['mean'])<1e-13,'baseline')
    paths={}
    residuals=[]
    for labels in [('hedge','analytic','native','hidden','physical'),
                   ('fast','analytic','native','hidden','physical'),
                   ('equal','analytic','native','hidden','physical'),
                   ('smooth','analytic','native','hidden','physical'),
                   ('analytic','direct','physical'),
                   ('reset','reset_same','physical')]:
        increments=[losses[b]-losses[a] for a,b in zip(labels,labels[1:])]
        total=losses[labels[-1]]-losses[labels[0]]
        gap=float(np.max(abs(total-np.sum(increments,axis=0))))
        residuals.append(gap)
        paths[labels[0]]=dict(sequence=labels,steps=list(map(describe,increments)),total=describe(total))
    check(max(residuals)<1e-14,'identity')
    best=np.asarray(published['scores']['physical']['rmse'])
    raw_wins={}
    for key,cell in published['scores'].items():
        if key=='physical':continue
        raw_wins[key]=dict(wins=int((np.asarray(cell['rmse'])>best).sum()))
        if 'rmse_unclipped' in cell:
            raw_wins[key]['unclipped']=int((np.asarray(cell['rmse_unclipped'])>best).sum())
    n=z[...,12:24]
    q=np.sum(n*n,axis=-1)
    return dict(receipt=sha(receipt.read_bytes()),report=sha(report.read_bytes()),fields=FIELDS,leads=LEADS,
                sign='positive means greater loss at the later stage of the sequence',
                paths=paths,peak_flow_error=max(residuals),raw_rmse_wins=raw_wins,
                prequantization_support=describe((n>0).sum(axis=-1)),inverse_hhi=describe(1/q),
                rows=N*21,test_only=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt','report'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(account(x.inputs,x.private,x.receipt,x.report),indent=2,sort_keys=True,allow_nan=False))
