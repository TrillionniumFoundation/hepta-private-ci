"""Exercise the service window interface on real local classifier deliveries.

D records reopening a private local store, R is a C++ replay, Q is the joint
decision on all four folds. No finality or independent use is synthesized.
"""
from pathlib import Path
from time import monotonic_ns as now
import hashlib
import importlib.util
import json
import os
import struct
import sys
import numpy as np


def need(q, m):
    if not q:
        raise ValueError(m)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def wire(d):
    return (json.dumps(d, sort_keys=True, separators=(',',':'))+'\n').encode()


def bound(p, pin):
    need(sha(p.read_bytes())==pin, p.name)
    spec=importlib.util.spec_from_file_location(p.stem,p)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def store(p, b):
    with p.open('xb') as stream:
        stream.write(b)
        stream.flush()
        os.fsync(stream.fileno())


def trial(completion,verify,handoff,reader,archive,models,cloud,anchor,d):
    link=bound(completion,'1327d93ce82e3baa46ead479ee06bf7b62c99322bfa177f8562d9b123e3ef4b3')
    qa=bound(verify,'e30662712362d3520448e41aad4fb6929b5102222255584f591e65e05048eff4')
    api=bound(handoff,'3fa1b1b506010e0d6aa17f529981f627cd5db7ecd44b3fcefe050dd2e5151cdb')
    binary=sha(reader.read_bytes())
    need(binary=='ae3e9d5243c51d2942b4a2e014203665ef7f15ce0b64be0352271d21811d9668','consumer')
    need(sha(cloud.read_bytes())=='6c5a1d662759801e9a62a5fb526884afea7c7263eb0edacfdfcd061ce3edc636','pinned cloud')
    need(sha(anchor.read_bytes())=='8ebb41424deb93b4eb9e2cdc8ce9308a18c65bf1c0b83c2a88165c6d05471d0b','anchors')
    evidence=qa.read(cloud)
    with np.load(archive,allow_pickle=False) as a:
        x,y,g,k=[a[n].astype('<f4' if n=='x' else '<i8') for n in ('x','y','g','k')]
    need([sha(v.tobytes())for v in (x,y,g,k)]==evidence['projection'],'projection')
    d.mkdir(mode=0o700)
    docs=d/'statements'
    docs.mkdir()
    contract=[]
    for f,r in enumerate(evidence['locked']):
        contract.append(dict(job_id='local-fold-'+str(f),generation=1,
                             artifact_sha256=r['models'][2],consumer_id=binary,policy_id='P350-v1'))
    fixed=dict(identities=contract,clock='one-linux-boot-monotonic-ns',duration_ns=60*10**9)
    store(d/'roster.json',wire(fixed))
    entries=[]
    documents=[]
    def record(i,kind,verdict,detail):
        key=contract[i]
        prefix=key['job_id']+'-'
        r=dict(identity=key,clock=fixed['clock'],receipt_id=prefix+kind,kind=kind,
               outcome=verdict,event_ns=now())
        if kind in ('R','Q'):
            r['delivery_id']=prefix+'D'
        if kind=='Q':
            r['replay_id']=prefix+'R'
        doc=dict(statement=r,detail=detail)
        path=sha(wire(doc))
        store(docs/(path+'.json'),wire(doc))
        documents.append(doc)
        entries.append(dict(source_sha256=path,statement=r,path=['statement'],seen_ns=now()))

    start=now()
    jobs=[dict(identity=k,submitted_ns=start)for k in contract]
    for i,key in enumerate(contract):
        packed=(models/f'M{i}.bin').read_bytes()
        need(sha(packed)==key['artifact_sha256'] and len(packed)==11164,'source identification')
        file=d/f'packed{i}'
        store(file,packed)
        delivered=file.read_bytes()
        need(delivered==packed,'received')
        record(i,'D','delivered',dict(bytes=len(delivered),packed=sha(delivered),transport='local'))
        raw=x[(g-1)//2==i].astype('<f4')
        dense=delivered[:144]+struct.pack('<2755d',*struct.unpack('<2755f',delivered[144:]))
        model=d/f'dense{i}'
        signals=d/f'windows{i}'
        store(model,dense)
        store(signals,raw.tobytes())
        pred,stats=api.read(reader,model,signals,len(raw))
        expected=evidence['outer'][i]['arms'][2]
        hits=int((pred==y[(g-1)//2==i]).sum())
        need(stats['pred']==expected['pred'] and hits==expected['hits'],'linked replay')
        record(i,'R','replayed',dict(expanded=sha(dense),raw=sha(raw.tobytes()),hits=hits,stats=stats))
    gate=qa.run(cloud,anchor,models)
    need(gate['eligible'] and not gate['primary_pass'],'rejected comparison fixture')
    for i in range(4):
        record(i,'Q','quality_rejected',dict(protocol=gate['protocol'],arm='M',
            panel=gate['receipt'],reference=gate['anchor'],joint_folds=list(range(4)),
            gain={key:gate['vs'][key]['gain']for key in ('F','R')}))
    # This observer has no external completeness watermark and no authority to infer one.
    plan=dict(schema='service-window-v1',clock=fixed['clock'],start_ns=start,
              end_ns=start+fixed['duration_ns'],complete_before_ns=start,
              as_of_ns=now(),roster_complete=True,jobs=jobs)
    report=link.evaluate(plan,entries,docs)
    need(report['exact_count'] is None and report['cohort_jobs_per_second'] is None,'censoring')
    result=dict(roster=fixed,plan=plan,documents=documents,entries=entries,report=report)
    store(d/'result.json',wire(result))
    print(sha(wire(result)),len(wire(result)),report['states'])


if __name__=='__main__':
    os.umask(0o077)
    trial(*(Path(v).resolve()for v in sys.argv[1:]))
