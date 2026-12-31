"""Freeze text views. Inference never calls the answer reader."""
from pathlib import Path
import json,sys,hashlib
from xml.etree import ElementTree as ET
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from feedback import D,T,M,MODES,OPS,Roles,h,pack,normalize,capture,run,score_file,decode,previous
GIT='092be2256db15f64a11b2d95d958027c8e7fa432'
def rows(path):
    raw=path.read_bytes()
    assert len(raw)==947401 and hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==GIT
    assert b'<!ENTITY' not in raw and b'<!DOCTYPE' not in raw
    data=ET.fromstring(raw).findall('.//Problem')
    assert data and all(x.find('Body') is not None and x.find('Question') is not None for x in data)
    return data
def text(p):
    return [[x.findtext('Body',''),x.findtext('Question','')] for x in rows(p)]
def grams(pair):
    a=normalize(' '.join(pair)).split()
    return set(zip(a,a[1:],a[2:]))
def panels(ref,xs):
    old=[grams(y) for y in ref]
    body=set(normalize(z[0]) for z in ref)
    groups=[]
    for pair in xs:
        if normalize(pair[0]) in body:groups.append('same');continue
        g=grams(pair)
        if any(3*len(g&e)>=len(g)+len(e) and (g or e) for e in old if 2*min(len(g),len(e))>=max(len(g),len(e))):
            groups.append('near')
        else:groups.append('far')
    return groups
def extract(raw,original,out):
    xs=text(raw)
    a=panels(capture(original),xs)
    out.mkdir()
    for name,data in [('input',xs),('panel',a)]:
        with (out/name).open('xb') as f:f.write(pack(data))
    print(json.dumps(dict(oid=GIT,n=len(xs),inputs=h(pack(xs)),split=h(pack(a)),counts={k:a.count(k) for k in set(a)}),
        sort_keys=True,indent=1))
def systems(s,stage):
    previous(s)
    assert h((stage/'dense.f32').read_bytes())==json.loads((D/'DENSE.json').read_bytes())['scores']
    build=json.loads((D/'BUILD.json').read_bytes())
    arms={'parent':s,'two':stage/'dense.f32','one':stage/'one.f32','best':stage/'best.f32'}
    for k in ('one','best'):
        assert h(arms[k].read_bytes())==build['variants'][k]['scores']
    return arms
def decide(xs,s,stage):
    roles=Roles()
    cues=[roles.choose(b,q,False,True) for b,q in xs]
    events={};stats={}
    for k,path in systems(s,stage).items():
        ops=decode(score_file(path))
        commands=[];seen=set()
        for c in cues:
            cmd=[]
            if c.pair:
                seen.add((c.row,c.col))
                op=OPS[int(ops[c.row,c.col])]
                if op!='stop':cmd=[op,*c.pair]
            commands.append(cmd)
        reply=run(commands,path)
        events[k]=list(zip(commands,reply.pop('answers'),strict=True))
        stats[k]=dict(hash=h(pack(events[k])),proposals=sum(bool(x) for x in commands),
          unique_roles=len(seen),digits=reply,weights=h(path.read_bytes()))
    return events,dict(arms=stats,inputs=h(pack(xs)),n=len(cues),native=roles.calls,bound=sum(bool(c.pair) for c in cues))
def predict(inputs,s,stage,out):
    xs=json.loads(inputs.read_bytes())
    events,report=decide(xs,s,stage)
    b=pack(dict(events=events,report=report))
    with out.open('xb') as f:f.write(b)
    print(json.dumps(dict(report,sealed=h(b)),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    {'extract':extract,'predict':predict}[sys.argv[1]](*map(Path,sys.argv[2:]))
