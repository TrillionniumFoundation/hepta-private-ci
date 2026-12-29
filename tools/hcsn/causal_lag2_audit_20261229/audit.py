"""Post-hoc audit. Only aggregate numerical records and public metadata identifiers leave the audit."""
from pathlib import Path
import argparse
import json
import math
from fractions import Fraction
import numpy as np
from scipy.stats import binomtest

from replay import (PIN,FILES,SECOND,METHODS,check_files,make_parent,need,sha,
                    digest,score)
from sample import sample,aliases

PINS={'slots':'25e4ea3f6407416d2b59e12ee8b309ac6c19aedb3b6a053cc87915d989e69df0',
      'authors':'74188898a9893fc0165425fc0b6937c9bfb8ddc6a541ef8fc996bfa29c4d1aa4'}
SIZES=('0.1B','0.5B','1B')
LAGS=('0','32','128','256','all')
PRIMARY=('frozen','wrong','absent','initial_unit')
WHOLE=('frozen','initial_mix','initial_unit')


def read(name):
    base=SECOND/name
    data=(base/'report.json').read_bytes()
    need(sha(data)==PINS[name],'stored report')
    report=json.loads(data)
    rows=128 if name=='authors' else 48
    need(report['third']==(name=='authors') and tuple(report['sizes'])==SIZES and
         tuple(report['methods'])==METHODS and len(report['records'])==21 and
         report['parts']==7 and report['shape']==[21,3,rows,5,10],'protocol cardinality')
    files=sorted(base.glob('loss-*.npz'))
    need(files==[base/f'loss-{i:02}.npz' for i in range(7)],'partition names')
    parts=[]
    for path in files:
        with np.load(path,allow_pickle=False) as pack:
            need(pack.files==['loss'],'loss array')
            part=pack['loss']
            need(part.shape==(3,3,rows,5,10) and part.dtype==np.float64,'partition shape')
            parts.append(part)
    values=np.concatenate(parts)
    need(digest(values)==report['loss'] and np.isfinite(values).all() and (values>0).all(),'raw panel')
    return values,report


def mean(sequence):
    return math.fsum(sequence)/len(sequence)


def paired(left,right):
    # Difference of within-book averages, leaving each book out by explicit enumeration.
    d=[float(b)-float(a) for a,b in zip(left,right,strict=True)]
    w=sum(z>0 for z in d)
    l=sum(z<0 for z in d)
    p=binomtest(w,w+l).pvalue if w+l else 1.
    # Avoid double rounding when all differences tie at the threshold.
    gain=float(sum(map(Fraction,d))/len(d))
    worst=min(mean(d[:i]+d[i+1:]) for i in range(len(d)))
    passed=4*w>=3*len(d) and gain>1e-4 and worst>0
    return dict(mean=mean(right),gain=gain,wins=w,losses=l,p=float(p),lowest_loo=worst,passed=passed)


def metrics(panel):
    per_book=[[mean(a) for a in row.T] for row in panel]
    cols=list(zip(*per_book,strict=True))
    return {method:paired(cols[0],values) for method,values in zip(METHODS,cols,strict=True)}


def compare(full,report):
    peak=0.
    values={}
    for i,size in enumerate(SIZES):
        decisions={}
        for j,lag in enumerate(LAGS):
            fresh=metrics(full[:,i,:,j])
            expected=report['arms'][size][lag]
            for method in METHODS:
                for key,test in fresh[method].items():
                    ref=expected[method][key]
                    if key in ('wins','losses','passed'):
                        need(ref==test,'counts or decision')
                    else:
                        peak=max(peak,abs(ref-test))
            if lag in ('256','all'):
                relevant=PRIMARY if lag=='256' else WHOLE
                decisions[lag]=dict(nll=fresh['edited']['mean'],direct_delta=fresh['direct']['gain'],
                         primary_controls={k:fresh[k] for k in relevant},
                         pass_all=all(fresh[k]['passed'] for k in relevant),
                         conservative=fresh['conservative'])
        values[size]=decisions
    need(peak<1e-12,'aggregate mismatch')
    need(values[SIZES[0]]['256']['pass_all']==report['primary'] and
         values[SIZES[0]]['all']['pass_all']==report['whole'],'primary or whole outcome')
    return peak,values


def split(panel,later):
    # Descriptive only. Each book still receives equal weight within each stratum.
    by={}
    for label,keep in [('earlier',~later),('later',later)]:
        need(keep.any(axis=1).all(),'no offset stratum')
        left=[mean(row[mask,3,0]) for row,mask in zip(panel,keep,strict=True)]
        right=[mean(row[mask,3,1]) for row,mask in zip(panel,keep,strict=True)]
        s=paired(left,right)
        by[label]=dict(n_windows=int(keep.sum()),delta=s['gain'],wins=s['wins'],
                       losses=s['losses'],min_loo=s['lowest_loo'])
    return by


def development():
    dev=json.loads((SECOND/'development.json').read_bytes())
    assign=json.loads((SECOND/'assigned.json').read_bytes())
    out={}
    for source,target in [(dev,'curves'),(assign,'assignments')]:
        labels=[k for k in source['arms'] if target=='assignments' or k.endswith('-correct')]
        scores={k:mean([row[k][1] for row in source['books']]) for k in labels}
        need(len(scores)==(16 if target=='curves' else 26) and len(source['books'])==21 and
             max(abs(v-source['arms'][k][1]) for k,v in scores.items())<1e-12,'development table')
        low=min(scores.values())
        best=[k for k in labels if scores[k]==low]
        need(('2-0-correct' if target=='curves' else 'unit') in best,'selected profile')
        out[target]=dict(arms=len(scores),full_mean=low,best=best)
    return out


def run(folders):
    check_files()
    lex,tables,model=make_parent()
    prior=[]
    records={}
    for name,which in [('slots','reserve'),('authors','newbooks')]:
        a,r=read(name)
        need(r['models'][0]['keys']==model['keys'] and r['models'][0]['head']==model['head'],
             'profile identity')
        samples,later=sample(folders[which],name=='authors',r,prior)
        diff,metrics_all=compare(a,r)
        fresh=score(folders[which],name=='authors',lex,tables)
        gap=abs(fresh-a[:,0])
        need(float(gap.max())<1e-11,'independent scalar discrepancy')
        records[name]=dict(sample=samples,report_sha256=PINS[name],panel_sha256=r['loss'],
               archived_items=a.size,independent_items=fresh.size,
               max_scalar_error=float(gap.max()),max_statistic_error=diff,
               max_by_method=dict(zip(METHODS,gap.max((0,1,2)).tolist(),strict=True)),
               wrong_prefix_strata=split(fresh,later),statistics=metrics_all)
    return dict(scope='post hoc reproduction',authority='DENY_ALL',actions=0,
                aliases=aliases(folders),freeze_sha256=PIN,sources=FILES,
                parent=model,development=development(),records=records)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in FILES:
        ap.add_argument(k,type=Path)
    print(json.dumps(run(vars(ap.parse_args())),indent=2,sort_keys=True,allow_nan=False))
