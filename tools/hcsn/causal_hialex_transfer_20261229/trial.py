"""Frozen two-repository HIA byte diagnostic. Offline, no source execution."""
import argparse
import hashlib
import json
import math
import re
import sys
import numpy as np
from pathlib import Path
from inventory import HERE,LEX,CROSS,WIDTH,WINDOWS,GROUPS,select,load,need,sha
sys.path.insert(0,str(LEX))
from hia import load as model,ARMS,TUNED
from experiment import one
from crosslex import LAGS,sources as development

SHAPE=(16,5,8)
EXPECTED={'HeptaBao':14,'HeptaKernel':32}
ACTIONS=0


def check_ledger(base,path):
    for line in path.read_text().splitlines():
        h,name=line.split('  ')
        need(sha((base/name).read_bytes())==h,'artifact identity '+name)


def frozen():
    check_ledger(HERE,HERE/'FREEZE.sha256')
    for pkg in (LEX,CROSS):
        check_ledger(pkg,pkg/'SHA256SUMS')
    roster=select()
    need(roster==load(HERE/'SOURCES.json'),'assignment')
    need({g:len(m['files']) for g,m in roster['groups'].items()}==EXPECTED,'group sizes')
    need(tuple(TUNED)==(.96,.60,.96,.90) and tuple(LAGS)==('0','32','128','256','all') and
         ARMS==('mix','struct','static','ppm_c','ppm_d','direct_mix','escape','half'),'methods')
    return roster


def verified(folder,entry):
    blob=entry['blob']
    f=folder/(blob+'.hepta')
    need(re.fullmatch('[0-9a-f]{40}',blob) and f.is_file() and not f.is_symlink(),'offline source')
    raw=f.read_bytes()
    need(len(raw)==entry['bytes'] and hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==blob,
         'source identity')
    blocks=[raw[k:k+WIDTH] for k in entry['positions']]
    need(all(len(x)==WIDTH for x in blocks) and len(blocks)==WINDOWS and
         np.diff(sorted(entry['positions'])).min()>=WIDTH,'window span')
    return blocks


def signature(block):
    # No text, lexical keys or local weights are persisted.
    normalized=re.sub(rb'\s+',b' ',re.sub(rb'[0-9]+',b'#',block))
    return sha(block),sha(normalized)


def screening(group,target,other,dev):
    shape=(len(target),WINDOWS)
    keep=np.ones(shape,bool)
    counts={}
    for j,typ in enumerate(('raw','normalized')):
        previous=set()
        elsewhere={p[j] for f in other for p in f}
        earlier={p[j] for p in dev}
        reasons=dict(development=0,cross_repo=0,previous_in_repo=0)
        for i,doc in enumerate(target):
            for k,p in enumerate(doc):
                key=p[j]
                seen=(key in earlier,key in elsewhere,key in previous)
                for label,flag in zip(reasons,seen,strict=True):
                    reasons[label]+=int(flag)
                if any(seen):keep[i,k]=False
                previous.add(key)
        counts[typ]=reasons
    return keep,dict(group=group,counts=counts,kept=int(keep.sum()),minimum_per_file=int(keep.sum(1).min()))


def compare(values):
    need(values.ndim==3 and values.shape[1:]==(5,8) and len(values)>=2 and
         np.isfinite(values).all() and (values>=0).all(),'file panel')
    report={}
    for i,lag in enumerate(LAGS):
        methods={}
        for j,name in enumerate(ARMS):
            diff=values[:,i,j]-values[:,i,0]
            n=len(diff)
            gain=math.fsum(diff)/n
            wins=int((diff>1e-10).sum())
            loo=[math.fsum(np.delete(diff,k))/(n-1) for k in range(n)]
            methods[name]=dict(nats=float(values[:,i,j].mean()),baseline_minus_mix=gain,
                bits_saved=gain/math.log(2),wins=wins,losses=int((diff< -1e-10).sum()),
                min_delete=min(loo),max_delete=max(loo),
                passed=bool(gain>.001 and 4*wins>=3*n and min(loo)>0))
        report[lag]=methods
    return report


def decision(s):
    return all(s['256'][k]['passed'] for k in ('ppm_c','ppm_d'))


def metrics(g,loss,keep):
    need(loss.shape==(EXPECTED[g],*SHAPE) and keep.shape==loss.shape[:2] and keep.dtype==bool,
         'frame cardinality')
    main=compare(loss.mean(axis=1))
    viable=bool((keep.sum(axis=1)>=8).all())
    strict=compare(np.stack([rows[take].mean(axis=0) for rows,take in zip(loss,keep,strict=True)])) if viable else None
    return dict(primary=decision(main),primary_all=main,
                robust_available=viable,robust_pass=bool(viable and decision(strict)),
                robust=strict,beats_direct=main['256']['direct_mix']['passed'])


def run(folder,dev,dest):
    roster=frozen()
    dev_signatures=[signature(x) for _,blocks in development(dev) for x in blocks]
    identities={}
    # All inputs, including the two complete ordered groups, are checked before evaluation.
    for g in GROUPS:
        identities[g]=[[signature(x) for x in verified(folder,r)] for r in roster['groups'][g]['files']]
    m,head=model()
    panels={}
    summary={}
    for g,other in zip(GROUPS,reversed(GROUPS),strict=True):
        keep,info=screening(g,identities[g],identities[other],dev_signatures)
        files=[]
        matrix=[]
        gaps=[]
        for row in roster['groups'][g]['files']:
            blocks=verified(folder,row)
            entries=[]
            for block in blocks:
                grid,err=one(block,m)
                entries.append(grid)
                gaps.append(err)
            batch=np.stack(entries)
            need(batch.shape==SHAPE,'batch')
            matrix.append(batch)
            files.append(dict(blob=row['blob'],tail=dict(zip(ARMS,batch[:,3].mean(0).tolist(),strict=True))))
        loss=np.stack(matrix)
        mass,point,logerr=np.max(gaps,axis=0)
        need(mass<1e-12 and point<1e-11 and logerr<1e-9,'numerical consistency')
        summary[g]=dict(**metrics(g,loss,keep),screen=info,files=files,
                        windows=len(gaps),targets=320*len(gaps),max_mass_error=float(mass),
                        max_probability_gap=float(point),max_log_gap=float(logerr),
                        loss_sha256=sha(loss.tobytes()),keep_sha256=sha(keep.tobytes()))
        panels[g]=loss
        panels[g+'_keep']=keep
    out=dict(model=head,freeze_sha256=sha((HERE/'FREEZE.sha256').read_bytes()),
             primary=all(summary[k]['primary'] for k in GROUPS),
             robust=all(summary[k]['robust_pass'] for k in GROUPS),
             beats_direct=all(summary[k]['beats_direct'] for k in GROUPS),
             groups=summary,methods=ARMS,lags=LAGS,authority='DENY_ALL',actions=ACTIONS)
    dest.mkdir(exist_ok=False)
    with (dest/'panel.npz').open('xb') as f:np.savez_compressed(f,**panels)
    with (dest/'report.json').open('x') as f:json.dump(out,f,sort_keys=True,indent=2,allow_nan=False)
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cached_candidates',type=Path)
    p.add_argument('previous_dev',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    result=run(args.cached_candidates,args.previous_dev,args.output)
    print(result['primary'],result['robust'],result['beats_direct'])
