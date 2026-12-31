"""Fixed, unmodified upstream dependency under its original sibling directory layout."""
from reset_check import POINTS,REQUESTS
from reset_edit import NAMES,eval64,Counters,require,SOURCE
from pathlib import Path
import hashlib,importlib.util,json,math
import numpy as np

def run(d,result):
    path=d/'first_passage_refractory_20261230_r2/model.py'
    for p,h in [(path,'5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8'),
              (d/'first_passage_reset_20261230_r2/model.py',SOURCE)]:
        require(hashlib.sha256(p.read_bytes()).hexdigest()==h,'upstream')
    spec=importlib.util.spec_from_file_location('refractory39',path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    upstream=mod.RefractoryOperator()
    counter=Counters()
    raw=result.read_bytes()
    require(hashlib.sha256(raw).hexdigest()=='00a20ae425f2868e21927c6ae911a7ad2e10e9c60887a3f2c4e7f0b55ce3352f','weights')
    weights=json.loads(raw)['inverse']['results']
    trials=[('dev',p) for p in POINTS]
    for item,w in zip(REQUESTS,weights,strict=True):
        x,r=map(float,np.frombuffer(bytes.fromhex(w['hex']),dtype='<f4'))
        for t in item[5:]:trials.append(('edited',(x,r,*item[2:5],t)))
    records=[]
    for kind,p in trials:
        ours,e=eval64(p,counter)
        if float(p[4])>.5:
            try:upstream.evaluate(p)
            except ValueError:
                records.append(dict(role=kind,scope='upstream_rejected_delay'))
                continue
            raise ValueError('domain')
        ref=upstream.evaluate(p)
        require(ref['status']=='accepted','accuracy')
        deltas=[];exact=[]
        for mine,theirs in zip(NAMES,mod.LABELS,strict=True):
            a,b=ours[mine],ref['outputs'][theirs]
            exact.append(float.hex(a)==float.hex(b))
            deltas.append(abs(a-b))
            require(abs(a-b)<=e[mine]+ref['absolute_error_upper'][theirs],'disjoint')
        records.append(dict(role=kind,scope='common',same_bits=sum(exact),max_delta=max(deltas)))
    payload=(json.dumps(dict(records=records,base=SOURCE,execution='CPU'),indent=1)+'\n').encode()
    (d/'reset_cross.json').open('xb').write(payload)
    print('reset_cross.json',hashlib.sha256(payload).hexdigest())
