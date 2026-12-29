"""Exercise the real supervisor's import routine with exact archived bytes and isolated alterations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile

from emit import REPO,program
from audit import REPORT,validate
from evidence import deno,features,new_header,heads_after
from whole import trajectory
from archive import physical
from oracle import raw_digest,configuration,header,require,Z,word
from lab import canonical,snapshot


def modify(r,models,agent,neuron,supplement):
    ev=validate(r,models,agent,neuron)
    ns={}
    exec(program(models),ns)
    partial=[]
    deno(REPO,models,partial)
    events=list(features(ev['y']))
    ns['external_events']=b''.join(struct.pack('<32q',*x) for x in events)
    hidden,states=trajectory('0.1B',models,supplement,events)
    old=physical(models)
    new,patch=heads_after(old,1)
    require(raw_digest(patch).hex()==r['patch'],'row')
    journal=header(configuration(raw_digest(old)))
    previous=Z
    entries=[]; data={}
    for i,(_,_,scores,step) in enumerate(partial[:9],1):
        if i==9:
            journal=new_header(configuration(raw_digest(new),2),partial[7][3]['after'])
        who=r['identities'][int(i>8)]
        lag=partial[i-2][3]['forecast'] if i>1 else [0]*8
        entries.append([i,who,step['token'].hex(),hidden[i-1].tolist(),scores,lag])
        frame=b''.join((b'HCSNFR01',bytes.fromhex(who),struct.pack('<Q',i),step['after'],step['prefix'],
                        struct.pack('<8q',*step['forecast']),states[i-1].tobytes()))
        frame+=raw_digest(frame)
        target=journal+step['frame']
        capsule=b''.join((b'PREDWAL1',word(i),previous,raw_digest(journal),raw_digest(target),
                          step['prefix'],step['token'],step['frame'],frame))
        journal=target
        previous=raw_digest(frame)
        require(previous.hex()==r['committed'][i-1]['frame'] and raw_digest(capsule).hex()==r['intents'][i-1],
                'unobserved state')
        data[f'durable/{i}.intent']=capsule
        if i<9:
            data[f'actual/{i}.frame']=frame
            data[f'durable/{i}.confirmed']=raw_digest(capsule)
        if i==8:
            data['actual/old.journal']=journal
    record=dict(domain='denoland/deno:254549617',window=[1,2,8,9],code=r['binary'],weights=r['weights'],
                inputs=r['inputs'],identities=r['identities'],old=r['committed'][:8],prepared=r['intents'][:9],
                history=r['observations'])
    data['actual/journal']=journal
    data['durable/history']=canonical(entries)
    data['trusted/pending']=canonical(record)
    require(raw_digest(data['trusted/pending']).hex()==r['pending'] and
            raw_digest(data['durable/history']).hex()==r['observations'],'external record')
    probes=[]
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        for name,raw in data.items():
            target=root/name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(raw)
        def readback():
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                code=bytes.fromhex(r['binary'])
                s=ns['Supervisor'](Path(tmp),code,-1,old)
                s.external=root/'trusted'
                s.work=root/'actual'
                s.reference=root/'durable'
                s.code=code
                s.from_id=s.core[2].hex()
                s.original=s.core[1]
                s.hidden=sha256()
                s.facts=[]
                s.effects=[]
                result=ns['unfreeze'](s,new)
                require(s.pending and s.pending[1]==frame and s.forward_count==9 and s.committed==r['committed'][:8],
                        'wrong recovery')
                return result
        before=snapshot(root)
        require(readback()==r['pending'] and snapshot(root)==before,'positive import')
        def changed(key,new):
            p=root/key
            if new is None:
                p.unlink()
            else:
                p.write_bytes(new)
            attempt=snapshot(root)
            try:
                readback()
            except (ValueError,FileNotFoundError):
                require(snapshot(root)==attempt,'rejected import wrote bytes')
            else:
                raise ValueError('accepted alteration: '+key)
            if key in data:
                p.write_bytes(data[key])
            else:
                p.unlink()
        for key in ('durable/history','durable/1.intent','durable/8.confirmed','durable/9.intent',
                    'actual/old.journal','actual/7.frame','actual/8.frame','actual/journal'):
            changed(key,data[key][:-1])
            probes.append('truncated '+key)
        for key,new_value in (('weights',r['weights'][::-1]),('window',[1,2,7,8]),('domain','other'),
                               ('code','00'*32),('inputs','00'*32),('identities',r['identities'][::-1])):
            changed('trusted/pending',canonical(dict(record,**{key:new_value})))
            probes.append('wrong '+key)
        for key,body in [('trusted/pending',None),('durable/9.intent',None),('actual/9.frame',frame),
                         ('durable/9.confirmed',raw_digest(capsule))]:
            changed(key,body)
            probes.append(('absent ' if body is None else 'already present ')+key)
        require(readback()==r['pending'],'repeat')
    return dict(scope='read-only Python supervisor import of reconstructed owner bytes',
                active_calls=0,valid_reads=2,rejections=probes,working_bytes=sum(map(len,data.values())))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('models','agent','neuron','supplement'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(modify(json.loads((REPORT/'POWER.json').read_bytes()),a.models,a.agent,a.neuron,a.supplement),indent=2))
