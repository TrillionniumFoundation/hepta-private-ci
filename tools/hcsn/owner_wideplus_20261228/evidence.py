"""External evidence for the two uninterrupted sizes and the generation-2 Deno bridge."""
import base64
import json
from pathlib import Path
import struct
import zlib

from archive import archive, physical, features, read
from lineage import heads_after, identify
from oracle import (raw_digest, configuration, channels, require, project, transition,
                    SCOPE, OBJECTIVE, word, header, Z)

SIZES={'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}


def new_header(cfg,after):
    part=b'HPTNSJ02'+cfg+SCOPE+OBJECTIVE+word(8)+after
    return part+raw_digest(part)


def large(repo,models,size):
    pins=[]
    ev=archive(repo,models,pins,size)
    raw=read(repo/'research/hcsn_owner_tick_20261228/large.jsonl',
             '9b1cc1ea8ecaf2503af0d4a556d978bcf42ab06d37949a6e9b8a5b5bb70d07e5')
    report,=[v for v in map(json.loads,raw.splitlines()) if v['size']==size]
    require(ev==json.loads(read(repo/'research/hcsn_owner_wal_20261228/LARGE.json',
            'e64dfc230135a914c75d71c8ace946965658394476a2763a706c7487aca38a86'))[size],'archived evidence')
    ev.update({k:report[k] for k in ('logit_sha256','prediction_sha256')})
    return ev,pins


def deno(repo,models,details=None):
    folder=repo/'research'
    def get(area,name,pin):
        return read(folder/f'hcsn_owner_{area}_20261228'/name,pin)
    task,=[x for x in json.loads(get('tick','panel.json',
            '949923c50c96d23fbca57347405a540e350f7c66589a70d3e0b6508e3604e67b')) if x['repo']=='denoland/deno']
    owner,=[r for r in map(json.loads,get('tick','successors.jsonl',
            '3140e5bb08bd55c760af1e3e68d69a111d90aec100941929bbaf7f168a14e230').splitlines())
            if r['repo']==task['repo']]
    info=json.loads(get('tick','native.json',
            '8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b'))['results'][0]
    traced=[r for r in map(json.loads,get('hia','TRAJECTORY.jsonl',
            'f00fb4c561149f841af7bb8ab740e085be35860b27184e0ea50ebd2af8a53528').splitlines())
            if r['repo']==task['repo']]
    mirror=json.loads(get('hia','MIRROR.json',
            '93e0d80696d73363773e9e2862f0b76899d0db53792aaa1f0d1734c378e5d2e5'))['references']['reduced']['by_input'][owner['inputs']]
    residual=zlib.decompress(base64.b64decode(mirror['delta_i32le'],validate=True))
    h=[[a+b for a,b in zip(r['h'],delta,strict=True)] for r,delta in
       zip(traced,struct.iter_unpack('<1024i',residual),strict=True)]
    q=list(features(task['y']))
    require(task['workflow']==254549617 and identify(q)==owner['inputs'] and
            len(h)==16 and [r['q'] for r in traced]==q,'Deno input')
    require(identify(h)==mirror['sha256']==owner['hidden'],'archived HIA to Rust exact hidden')
    successes=sum(task['y'][:4])
    row=info['rows'][successes]
    heads=physical(models)
    edited,patch=heads_after(heads,successes)
    require(successes==1 and row['patch']==raw_digest(patch).hex() and owner['take']
            and row['weight_sha256']==owner['candidate']==owner['active'],'selected HIA patch')
    old,new=raw_digest(heads),raw_digest(edited)
    table,child=channels(heads,1024),channels(edited,1024)
    state=None
    values=[]; lags=[]; anchors=[]; pins=[]; effects=[]
    journal=header(configuration(old))
    for n,(x,hidden) in enumerate(zip(q,h,strict=True),1):
        g=1 if n<=8 else 2
        if n==9:
            journal=new_header(configuration(new,2),state['after'])
        baseline=project(table,hidden)
        scores=baseline if g==1 else project(child,hidden)
        if g==2:
            require([i for i in range(28) if scores[i]!=baseline[i]]==[8],'PRED only')
            effects.append([baseline[8],scores[8]])
        lags.append(state['forecast'] if state else [0]*8)
        values.append(scores)
        state=transition(old if g==1 else new,n,x,scores,state,g)
        if details is not None:
            details.append((x,baseline,scores,state))
        anchors.append(state['after'].hex())
        journal+=state['frame']
        pins.append(raw_digest(journal).hex())
    require(identify(values)==owner['logits'],'archived logits')
    ev=dict(inputs=identify(q),y=task['y'],workflow=task['workflow'],patch=row['patch'],
            weights=info['base'],second=owner['active'],head=old.hex(),head2=new.hex(),hidden=owner['hidden'],
            checkpoints=anchors,calculated_journal=pins[-1],first_journal=pins[7],
            logit_sha256=identify(values),prediction_sha256=identify(lags),effects=effects)
    return ev,pins
